import hmac
import os
import json
import uvicorn
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException, Depends, Request, Header
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

# Compatibilité entre exécution directe et import en tant que module
if __package__ is None or __package__ == "":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from api.database import engine, get_db
    from api.models import Base, Workout, Exercise, Set
    from api.services import process_workout
    from continuous_pipeline.continuous_zupt import process_continuous_file
else:
    from .database import engine, get_db
    from .models import Base, Workout, Exercise, Set
    from .services import process_workout
    from continuous_pipeline.continuous_zupt import process_continuous_file

Base.metadata.create_all(bind=engine)

app = FastAPI(title="TrackWatch API")

# Protection optionnelle par clé API (obligatoire si exposé sur Internet via ngrok / Cloudflare)
API_KEY = os.getenv("TRACKWATCH_API_KEY", "").strip()
if not API_KEY:
    print("[SECURITE] TRACKWATCH_API_KEY non définie : uploads ouverts (usage local uniquement).")


def verify_api_key(x_api_key: str = Header(default="")):
    """Vérifie le header X-API-Key si TRACKWATCH_API_KEY est configurée."""
    if API_KEY and not hmac.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="Clé API invalide")


@app.get("/api/health")
def health_check():
    """Endpoint léger pour vérifier que le tunnel (ngrok / Cloudflare) atteint bien le PC."""
    return {"status": "ok"}

# Autorise les requêtes cross-origin depuis le frontend (à restreindre en production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Répertoires de stockage des CSV reçus et des JSON générés
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PIPELINE_DIR = os.path.join(BASE_DIR, "Data_pipeline")

UPLOAD_DIR = os.path.join(DATA_PIPELINE_DIR, "01_donnees_brutes_training")
DOSSIER_ANALYZE = os.path.join(DATA_PIPELINE_DIR, "01bis_donnees_brutes_smart")
JSON_DIR = os.path.join(DATA_PIPELINE_DIR, "02_donnees_traitees")

CONTINUOUS_DIR = os.path.join(BASE_DIR, "continuous_pipeline")
CONTINUOUS_RAW_DIR = os.path.join(CONTINUOUS_DIR, "01_continuous_raw")
CONTINUOUS_OUT_DIR = os.path.join(CONTINUOUS_DIR, "02_continuous_processed")

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DOSSIER_ANALYZE, exist_ok=True)
os.makedirs(JSON_DIR, exist_ok=True)
os.makedirs(CONTINUOUS_RAW_DIR, exist_ok=True)
os.makedirs(CONTINUOUS_OUT_DIR, exist_ok=True)


def _run_continuous_background(file_path: str):
    try:
        rapport = process_continuous_file(file_path, output_json_dir=CONTINUOUS_OUT_DIR)
        s = rapport["summary"]
        print(
            f"[CONTINU] Analyse terminée ({rapport['filename']}) : "
            f"{s['reps_valid']} reps valides / {s['reps_rejected']} rejetées"
        )
    except Exception as e:
        print(f"[CONTINU] Erreur lors du traitement de {file_path} : {e}")

@app.post("/api/upload/training", dependencies=[Depends(verify_api_key)])
async def upload_training(background_tasks: BackgroundTasks, request: Request, file: UploadFile = File(None)):
    """Reçoit un CSV (multipart ou body brut) et déclenche le pipeline ZPUT en arrière-plan."""
    nom_fichier = os.path.basename(request.headers.get("File-Name", "upload_inconnu.csv"))

    file_path = os.path.join(UPLOAD_DIR, nom_fichier)

    if file:
        donnees = await file.read()
    else:
        donnees = await request.body()

    with open(file_path, "wb") as f:
        f.write(donnees)

    print(f"Fichier brut reçu et stocké : {nom_fichier}")

    background_tasks.add_task(process_workout, file_path, nom_fichier)

    return {"status": "success", "message": "Fichier d'entraînement sauvegardé. ZPUT lancé."}

@app.post("/api/upload/analyze", dependencies=[Depends(verify_api_key)])
async def upload_analyze(request: Request):
    """Reçoit un CSV issu du mode Smart de la montre."""
    nom_fichier = os.path.basename(request.headers.get("File-Name", "upload_inconnu.csv"))
    donnees = await request.body()

    chemin = os.path.join(DOSSIER_ANALYZE, nom_fichier)
    with open(chemin, "wb") as f:
        f.write(donnees)

    print(f"Fichier Smart reçu : {nom_fichier}")
    return {"status": "success", "message": "Fichier reçu pour analyse."}


@app.post("/api/upload/continuous", dependencies=[Depends(verify_api_key)])
async def upload_continuous(background_tasks: BackgroundTasks, request: Request, file: UploadFile = File(None)):
    """Reçoit un CSV issu du mode continu (Acc/Gyr/HR) et lance continuous_zupt en arrière-plan."""
    nom_fichier = os.path.basename(request.headers.get("File-Name", "continuous_inconnu.csv"))
    file_path = os.path.join(CONTINUOUS_RAW_DIR, nom_fichier)

    donnees = await file.read() if file else await request.body()
    with open(file_path, "wb") as f:
        f.write(donnees)

    print(f"[CONTINU] Fichier reçu et stocké : {nom_fichier}")
    background_tasks.add_task(_run_continuous_background, file_path)
    return {"status": "success", "message": "Fichier continu sauvegardé. Traitement post-séance lancé."}


@app.get("/api/continuous/sessions")
def list_continuous_sessions():
    """Liste les rapports JSON générés par le pipeline continu."""
    sessions = []
    for fn in sorted(os.listdir(CONTINUOUS_OUT_DIR), reverse=True):
        if not fn.endswith(".json"):
            continue
        p = os.path.join(CONTINUOUS_OUT_DIR, fn)
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        sessions.append({
            "jsonFile": fn,
            "filename": data.get("filename"),
            "processedAt": data.get("processed_at"),
            "exercise": data.get("exercise"),
            "weightKg": data.get("weight_kg"),
            "primarySensor": data.get("primary_sensor"),
            "summary": data.get("summary"),
            "heartRate": data.get("heart_rate"),
        })
    return sessions


@app.get("/api/continuous/sessions/{json_filename}")
def get_continuous_session(json_filename: str):
    """Retourne le détail complet (reps valides, rejetées, séries temporelles) d'une série continue."""
    safe_name = os.path.basename(json_filename)
    json_path = os.path.join(CONTINUOUS_OUT_DIR, safe_name)
    if not os.path.exists(json_path):
        raise HTTPException(status_code=404, detail="Rapport continu introuvable")
    with open(json_path, "r", encoding="utf-8") as f:
        return json.load(f)


@app.get("/api/workouts")
def get_workouts(db: Session = Depends(get_db)):
    """Renvoie l'historique des séances formaté pour le frontend."""
    workouts = db.query(Workout).order_by(Workout.date.desc()).all()

    result = []
    for w in workouts:
        ex = w.exercises[0] if w.exercises else None

        if ex:
            sets_data = []
            for s in ex.sets:
                sets_data.append({
                    "id": s.id,
                    "setNumber": s.set_number,
                    "weight": s.weight,
                    "reps": s.reps,
                    "avgVelocityConcentric": s.avg_velocity_concentric,
                    "peakVelocity": s.peak_velocity,
                    "avgAmplitude": s.avg_amplitude,
                    "stabilityVariancePc3": s.stability_variance_pc3,
                    "jsonDataPath": s.json_data_path
                })

            result.append({
                "id": w.id,
                "date": w.date.isoformat(),
                "workoutName": w.name,
                "exercise": ex.name,
                "muscleGroup": ex.muscle_group,
                "sets": sets_data
            })
    return result

@app.get("/api/workouts/chart/{json_filename}")
def get_chart_data(json_filename: str):
    """Renvoie la série temporelle JSON d'une série pour Recharts."""
    json_path = os.path.join(JSON_DIR, json_filename)
    if not os.path.exists(json_path):
        raise HTTPException(status_code=404, detail="JSON Data not found")

    with open(json_path, "r") as f:
        data = json.load(f)
    return data


# --- Service de la WebApp React buildée (frontend/dist) sur le même domaine ---
REPO_ROOT = os.path.dirname(os.path.dirname(BASE_DIR))
FRONTEND_DIST_DIR = os.path.join(REPO_ROOT, "frontend", "dist")
FRONTEND_ASSETS_DIR = os.path.join(FRONTEND_DIST_DIR, "assets")

if os.path.isdir(FRONTEND_ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=FRONTEND_ASSETS_DIR), name="frontend-assets")


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa(full_path: str):
    """Sert la WebApp React (5 rubriques) sur / et toutes les routes SPA hors /api."""
    if full_path.startswith("api/") or full_path == "api":
        raise HTTPException(status_code=404, detail="Endpoint API introuvable")

    index_path = os.path.join(FRONTEND_DIST_DIR, "index.html")
    if not os.path.exists(index_path):
        raise HTTPException(
            status_code=503,
            detail="Frontend non buildé. Lancez 'npm run build' dans frontend/.",
        )

    candidate = os.path.join(FRONTEND_DIST_DIR, full_path)
    if full_path and os.path.isfile(candidate):
        return FileResponse(candidate)
    return FileResponse(index_path)


if __name__ == "__main__":
    print("Lancement du serveur API TrackWatch sur le port 8000")
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
