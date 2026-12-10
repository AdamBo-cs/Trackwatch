# Architecture TrackWatch

Ce document décrit l'architecture technique de TrackWatch : les flux de données entre la montre Wear OS, le backend Python (FastAPI + pipeline DSP/ZPUT), les scripts hors-ligne (ML et biomécanique) et la WebApp React.

## 1. Vue d'ensemble du système

TrackWatch repose sur quatre blocs :
1. **Application Wear OS (`android_app/`)** : acquisition IMU 50 Hz, inférence TFLite embarquée en mode SMART, sauvegarde CSV locale et synchronisation Wi-Fi HTTP.
2. **Backend API (`server/serveur_pc/api/`)** : réception HTTP des fichiers CSV, traitement biomécanique asynchrone (ZPUT), persistance SQLAlchemy (SQLite ou PostgreSQL) et exposition des données pour le frontend.
3. **Pipelines hors-ligne (`server/serveur_pc/Data_pipeline/` et `Radar_chart/`)** : préparation des datasets d'entraînement, rognage STAC interactif, entraînement du modèle CNN 1D et prototypage biomécanique complet (ACP + ZPUT 2 passes).
4. **WebApp React (`frontend/`)** : tableau de bord d'historique et d'analyse cinématique (Focus State).

```mermaid
graph TD
    subgraph WearOS ["Montre Wear OS (Kotlin)"]
        IMU["Capteurs IMU (Acc + Gyr)"]
        LocalMode["Mode LOCAL\nEnregistrementActivity -> CSV brut"]
        SmartMode["Mode SMART\nSessionManager -> SignalProcessor\n(Interpolation 50Hz + CNN TFLite)"]
        Picker["WeightPickerActivity\nValidation exo / poids / reps -> CSV"]
        Sync["GestionFichiersActivity\nSync HTTP Wi-Fi"]

        IMU --> LocalMode
        IMU --> SmartMode
        SmartMode --> Picker
        LocalMode --> Sync
        Picker --> Sync
    end

    subgraph Backend ["Backend FastAPI (port 8000)"]
        API_Upload["POST /api/upload/training\nPOST /api/upload/analyze"]
        Dir_Train["01_donnees_brutes_training/"]
        Dir_Smart["01bis_donnees_brutes_smart/"]
        BG["BackgroundTasks\nservices.process_workout()"]
        DB[("SQLAlchemy\nSQLite local ou PostgreSQL")]
        Dir_JSON["02_donnees_traitees/\nSéries temporelles JSON"]
        API_Read["GET /api/workouts\nGET /api/workouts/chart/{file}"]

        API_Upload -->|training| Dir_Train
        API_Upload -->|analyze| Dir_Smart
        API_Upload -->|déclenche| BG
        BG -->|KPIs séances et séries| DB
        BG -->|courbes vitesse/force| Dir_JSON
        DB --> API_Read
        Dir_JSON --> API_Read
    end

    subgraph Frontend ["WebApp React / Vite (port 5173)"]
        Layout["MainLayout (5 vues)"]
        Context["WorkoutContext (Focus State)"]
        HistList["HistoryList"]
        FocusDash["FocusDashboard + VelocityChart"]

        Layout --> HistList
        Layout --> FocusDash
        HistList <--> Context
        FocusDash <--> Context
    end

    Sync -->|HTTP POST + Header File-Name| API_Upload
    HistList -->|GET /api/workouts| API_Read
    FocusDash -->|GET /api/workouts/chart/file| API_Read
```

## 2. Détail par composant

### 2.1 Application Wear OS (`android_app/`)

L'application cible Wear OS 3.0+ (API 30) et fonctionne selon deux parcours distincts depuis `MainActivity.kt` :

- **Mode SMART (Inférence embarquée)** :
  1. `DecompteActivity` : compte à rebours de 3 secondes (écran maintenu allumé).
  2. `EnregistrementActivity` : capture accéléromètre et gyroscope (`SENSOR_DELAY_GAME`) en mémoire vive dans le singleton `SessionManager`.
  3. `ProcessingActivity` -> `SignalProcessor` :
     - Interpolation linéaire à 50 Hz (`interpolateData`).
     - Inférence sur fenêtres glissantes de 4 s (200 points, pas de 0,8 s) via TensorFlow Lite (`assets/modele_trackwatch.tflite`) sur 16 classes alignées sur `classes_map.json`.
     - Vote par moyenne des probabilités hors classe `Nothing`, avec seuil minimal de 20 % (sinon `Defaut`).
  4. `WeightPickerActivity` : pré-sélectionne l'exercice prédit, permet d'ajuster l'exercice, la charge (kg) et les répétitions (pour les exercices manuels), puis écrit un CSV au format `EXERCICE_YYYYMMDD_HHMMSS_XXKG_YYREPS.csv` contenant les colonnes `Temps_s,Acc_X,Acc_Y,Acc_Z,Gyr_X,Gyr_Y,Gyr_Z`.
- **Mode LOCAL (Collecte brute)** :
  1. `MenuLocalActivity` -> `SelecteurActivity` -> `DecompteActivity` -> `EnregistrementActivity`.
  2. Écrit directement les événements bruts (`Timestamp,SensorType,X,Y,Z`) dans `filesDir`.
- **Synchronisation (`GestionFichiersActivity.kt`)** :
  - Parcourt les `.csv` locaux et route chaque fichier vers `/api/upload/analyze` (si le nom contient `KG` et `REPS`) ou `/api/upload/training` (sinon), en passant le nom dans l'en-tête HTTP `File-Name`. Supprime le fichier local après un code HTTP 2xx.
  - *Note* : `MenuLocalActivity.kt` contient encore un ancien bouton d'envoi par socket TCP (port 5005) conservé de la première version.

### 2.2 Backend API (`server/serveur_pc/api/`)

Le serveur est lancé via `run_server.py` (ou `uvicorn api.main:app` depuis `server/serveur_pc`).

| Module | Rôle |
| --- | --- |
| `main.py` | Instance FastAPI, middleware CORS, routes d'upload et de lecture, création des répertoires de stockage. |
| `database.py` | Configuration SQLAlchemy : utilise `DATABASE_URL` (PostgreSQL, avec réécriture `postgres://` -> `postgresql://`) si présent dans `.env`, sinon `server/serveur_pc/trackwatch.db` (SQLite). |
| `models.py` | Modèles ORM `Workout`, `Exercise`, `Set`. |
| `services.py` | Pipeline asynchrone `process_workout` : interpolation 50 Hz + filtre Butterworth 4e ordre (10 Hz), trimming par variance glissante, intégration ZPUT en 2 passes, export JSON par répétition et insertion en base. |

#### Endpoints exposés

| Méthode | Route | Description |
| --- | --- | --- |
| `POST` | `/api/upload/training` | Reçoit un CSV brut (multipart ou body brut + header `File-Name`), le stocke dans `01_donnees_brutes_training/` et lance `process_workout` en `BackgroundTasks`. |
| `POST` | `/api/upload/analyze` | Reçoit un CSV issu du mode SMART (body brut + header `File-Name`) et le stocke dans `01bis_donnees_brutes_smart/`. |
| `GET` | `/api/workouts` | Retourne l'historique des séances triées par date décroissante avec leur exercice et la liste des séries/KPIs. |
| `GET` | `/api/workouts/chart/{json_filename}` | Retourne la série temporelle JSON (`time`, `velocity`, `force`) d'une série stockée dans `02_donnees_traitees/`. |

### 2.3 Pipelines hors-ligne (`Data_pipeline/` et `Radar_chart/`)

#### `server/serveur_pc/Data_pipeline/` (Préparation & ML)
- `data_01_02.py` : rééchantillonnage 50 Hz et filtrage passe-bas (`01_donnees_brutes_training/` -> `02_donnees_traitees/`).
- `data_02_03.py` : rognage automatique d'un fichier par Template Matching disjoint (STAC) sur les magnitudes Acc/Gyr.
- `data_02_03_interactive.py` : éditeur PyQtGraph interactif calculant le STAC sur les 3 axes et exportant dans `03_donnees_trimmed/` trois fichiers : `Nothing` avant, exercice pur, `Nothing` après.
- `data_03_04.py` : split stratifié 80/20 par série (sans fuite entre fenêtres glissantes) et découpage en fenêtres de 4 s (80 % overlap) -> `04_donnees_tensor_devinexo/` (`X_train.npy`, `Y_train.npy`, `X_val.npy`, `Y_val.npy`, `val_series_ids.npy`, `val_series_meta.json`, `train_series_meta.json`, `classes_map.json`).
- `data_03_04bis.py` : découpage en fenêtres de 1 s (80 % overlap) -> `04bis_donnees_tensor_rognage/` (dataset de détection/rognage).
- `training_cnn.ipynb` : entraînement du CNN 1D (Keras/TensorFlow) et sauvegarde du modèle.
- `findpeaksv1.py` : prototype O(N) de comptage de répétitions par hystérésis (destiné au portage Kotlin).
- `visualizer_data.py` : visualisation Matplotlib des 6 axes et des 2 magnitudes.

#### `server/serveur_pc/Radar_chart/` (Biomécanique & ZPUT)
- `data_preprocessing.py` : rééchantillonnage 50 Hz + filtre Butterworth (`01_data_brutes/` -> `02_data_pretraitees/`).
- `data_STAC.py` : visualisation PyQtGraph du score STAC sur les 3 axes bruts.
- `data_ACP_converter.py` : centrage local et projection PCA 3 composantes sur Acc et Gyr (`03_data_STAC/` -> `04_data_ACP/`).
- `integration.py` : algorithme complet en 2 passes (ZUPT + ZPUT Top-to-Top) avec 15 configurations d'exercices, calcul d'amplitude, vitesse max concentrique, accélération motrice, tempos actifs/pauses et variance PC2/PC3.
- `visualizer_data.py` : visualisation des composantes PCA et magnitudes.

### 2.4 Frontend WebApp (`frontend/`)

Application SPA React 19 + Vite + Tailwind CSS v4 + Recharts :
- **Routing (`App.jsx`, `MainLayout.jsx`)** : barre latérale persistante et 5 routes (`/`, `/history`, `/coach`, `/labo`, `/profile`).
- **Gestion d'état (`WorkoutContext.jsx`)** : contexte `selectedSet` pilotant le Focus State entre la liste et le panneau d'analyse.
- **Page `History.jsx`** :
  - `HistoryList.jsx` : appelle `GET /api/workouts` et affiche les séances/séries cliquables.
  - `FocusDashboard.jsx` & `VelocityChart.jsx` : affiche les KPIs de la série sélectionnée et récupère sa courbe via `GET /api/workouts/chart/{jsonDataPath}`.
- **Pages en construction** : `Training.jsx`, `AiCoach.jsx`, `Labo.jsx`, `Profile.jsx`.

## 3. Modèle de données (SQLAlchemy)

```mermaid
erDiagram
    WORKOUTS ||--o{ EXERCISES : "contient"
    EXERCISES ||--o{ SETS : "contient"

    WORKOUTS {
        int id PK
        datetime date
        string name
        float readiness_score
        float volume_load
        float effort_score
    }

    EXERCISES {
        int id PK
        int workout_id FK
        string name
        string muscle_group
    }

    SETS {
        int id PK
        int exercise_id FK
        int set_number
        float weight
        int reps
        float avg_velocity_concentric
        float peak_velocity
        float avg_amplitude
        float stability_variance_pc3
        float tempo_eccentric
        string json_data_path
    }
```

## 4. Arborescence du dépôt

```text
Trackwatch/
├── run_server.py
├── README.md
├── architecture.md
├── GUIDE_LANCEMENT_ET_TODO.md
├── android_app/
│   └── app/src/main/
│       ├── AndroidManifest.xml
│       ├── assets/modele_trackwatch.tflite
│       └── java/com/example/trackwatch/presentation/
│           ├── MainActivity.kt
│           ├── MenuLocalActivity.kt
│           ├── SelecteurActivity.kt
│           ├── DecompteActivity.kt
│           ├── EnregistrementActivity.kt
│           ├── ProcessingActivity.kt
│           ├── WeightPickerActivity.kt
│           ├── GestionFichiersActivity.kt
│           ├── SignalProcessor.kt
│           ├── SessionManager.kt
│           └── CompteurPrefs.kt
├── server/
│   ├── requirements.txt
│   ├── .env.example
│   └── serveur_pc/
│       ├── trackwatch.db
│       ├── api/ (main.py, database.py, models.py, services.py)
│       ├── Data_pipeline/ (data_01_02.py, data_02_03*.py, data_03_04*.py, findpeaksv1.py, visualizer_data.py, training_cnn.ipynb)
│       └── Radar_chart/ (data_preprocessing.py, data_STAC.py, data_ACP_converter.py, integration.py, visualizer_data.py)
└── frontend/
    └── src/
        ├── App.jsx, main.jsx
        ├── context/WorkoutContext.jsx
        ├── components/ (layout/MainLayout.jsx, history/HistoryList.jsx, history/FocusDashboard.jsx, charts/VelocityChart.jsx)
        └── pages/ (Training.jsx, History.jsx, AiCoach.jsx, Labo.jsx, Profile.jsx)
```

## 5. Évolutions architecturales à finaliser

1. **Unification du flux SMART côté backend** : aujourd'hui, `/api/upload/analyze` stocke uniquement le CSV (format déjà interpolé `Temps_s,Acc_X,...`) sans déclencher `process_workout`, tandis que `process_workout` attend le format brut (`Timestamp,SensorType,X,Y,Z`). Il faudra supporter les deux formats dans `services.py` et extraire le poids/les répétitions depuis le nom de fichier.
2. **Portage complet de `Radar_chart/integration.py` dans `api/services.py`** : remplacer l'approximation PC1=X par la vraie ACP (`PCA(n_components=3)`), importer les 15 configurations d'exercices et calculer la variance PC3 et le tempo excentrique réels.
3. **Configuration réseau** : externaliser l'URL de l'API dans `frontend/.env` (`VITE_API_URL`) et rendre l'IP serveur configurable dans l'UI Wear OS, tout en retirant l'ancien transfert TCP (port 5005).
