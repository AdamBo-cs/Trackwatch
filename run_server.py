"""Point d'entrée pour lancer le serveur FastAPI TrackWatch depuis la racine du dépôt."""
import os
import sys
import uvicorn

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_PC_DIR = os.path.join(ROOT_DIR, "server", "serveur_pc")

if SERVER_PC_DIR not in sys.path:
    sys.path.insert(0, SERVER_PC_DIR)

if __name__ == "__main__":
    print("Démarrage du serveur API TrackWatch (FastAPI)")
    print(f"Répertoire backend : {SERVER_PC_DIR}")
    print("Swagger UI : http://localhost:8000/docs")
    print("API        : http://localhost:8000/api/workouts")
    print("Écoute sur : http://0.0.0.0:8000")
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True, app_dir=SERVER_PC_DIR)
