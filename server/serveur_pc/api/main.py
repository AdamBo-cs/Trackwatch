import os
import json
import uvicorn
from fastapi import FastAPI, UploadFile, File, BackgroundTasks, HTTPException, Depends, Request
from fastapi.responses import JSONResponse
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
else:
    from .database import engine, get_db
    from .models import Base, Workout, Exercise, Set
    from .services import process_workout

Base.metadata.create_all(bind=engine)

app = FastAPI(title="TrackWatch API")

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

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(DOSSIER_ANALYZE, exist_ok=True)
os.makedirs(JSON_DIR, exist_ok=True)

@app.post("/api/upload/training")
async def upload_training(background_tasks: BackgroundTasks, request: Request, file: UploadFile = File(None)):
    """Reçoit un CSV (multipart ou body brut) et déclenche le pipeline ZPUT en arrière-plan."""
    nom_fichier = request.headers.get("File-Name", "upload_inconnu.csv")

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

@app.post("/api/upload/analyze")
async def upload_analyze(request: Request):
    """Reçoit un CSV issu du mode Smart de la montre."""
    nom_fichier = request.headers.get("File-Name", "upload_inconnu.csv")
    donnees = await request.body()

    chemin = os.path.join(DOSSIER_ANALYZE, nom_fichier)
    with open(chemin, "wb") as f:
        f.write(donnees)

    print(f"Fichier Smart reçu : {nom_fichier}")
    return {"status": "success", "message": "Fichier reçu pour analyse."}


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


if __name__ == "__main__":
    print("Lancement du serveur API TrackWatch sur le port 8000")
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)
