# Guide de Lancement et Feuille de Route (TODO) — TrackWatch

Ce document regroupe les instructions de démarrage de chaque brique du projet (Backend, Frontend, Montre Wear OS, Pipelines hors-ligne), les méthodes de test sans montre, le dépannage et la liste des tâches restantes.

---

## Table des matières

1. [Prérequis](#1-prérequis)
2. [Lancement rapide (TL;DR)](#2-lancement-rapide-tldr)
3. [Démarrage détaillé par composant](#3-démarrage-détaillé-par-composant)
   - [A. Backend FastAPI (port 8000)](#a-backend-fastapi-port-8000)
   - [B. Frontend React + Vite (port 5173)](#b-frontend-react--vite-port-5173)
   - [C. Montre Wear OS (Android Studio / Wireless ADB)](#c-montre-wear-os-android-studio--wireless-adb)
   - [D. Pipelines hors-ligne (Data_pipeline et Radar_chart)](#d-pipelines-hors-ligne-data_pipeline-et-radar_chart)
4. [Tester sans la montre (Simulation d'upload)](#4-tester-sans-la-montre-simulation-dupload)
5. [Feuille de route (TODO)](#5-feuille-de-route-todo)
6. [Résolution des pannes courantes](#6-résolution-des-pannes-courantes)

---

## 1. Prérequis

- **Python 3.10+** (recommandé : environnement virtuel `venv`).
- **Node.js 18+** et `npm` pour le frontend React.
- **Android Studio** et **ADB** (Android Platform Tools) pour compiler et déployer l'application sur la montre Wear OS (API 30+).
- Montre et PC connectés sur le **même réseau Wi-Fi** pour la synchronisation locale.

---

## 2. Lancement rapide (TL;DR)

Ouvrez deux terminaux :

**Terminal 1 — Backend FastAPI** (depuis la racine `Trackwatch`) :
```bash
python run_server.py
```
- API disponible sur `http://0.0.0.0:8000`
- Documentation Swagger : `http://localhost:8000/docs`

**Terminal 2 — Frontend React** :
```bash
cd frontend
npm run dev
```
- Interface web disponible sur `http://localhost:5173`

---

## 3. Démarrage détaillé par composant

### A. Backend FastAPI (port 8000)

#### 1. Installer les dépendances Python
Depuis la racine du dépôt :
```bash
pip install -r server/requirements.txt
```
*(Pour les scripts interactifs PyQtGraph dans `Data_pipeline/` et `Radar_chart/`, installez également `pyqtgraph` et `PyQt6` si nécessaire.)*

#### 2. Base de données (SQLite par défaut ou PostgreSQL)
- **Local (par défaut)** : aucune configuration requise, la base `server/serveur_pc/trackwatch.db` est créée automatiquement au démarrage.
- **Cloud / PostgreSQL** : copiez `server/.env.example` vers `.env` et renseignez `DATABASE_URL`.

#### 3. Lancer le serveur
- Depuis la racine `Trackwatch` (recommandé) :
  ```bash
  python run_server.py
  ```
- Ou directement depuis `server/serveur_pc` :
  ```bash
  cd server/serveur_pc
  python -m uvicorn api.main:app --reload --host 0.0.0.0 --port 8000
  ```

#### 4. URLs utiles
- Swagger UI : `http://localhost:8000/docs`
- ReDoc : `http://localhost:8000/redoc`
- Liste des séances : `http://localhost:8000/api/workouts`

---

### B. Frontend React + Vite (port 5173)

```bash
cd frontend
npm install
npm run dev
```

Commandes complémentaires :
- Build de production : `npm run build`
- Lint (oxlint) : `npm run lint`
- Prévisualisation du build : `npm run preview`

---

### C. Montre Wear OS (Android Studio / Wireless ADB)

#### 1. Récupérer l'IP locale du PC
Dans PowerShell ou CMD :
```powershell
ipconfig
```
Notez l'adresse **IPv4** de votre interface Wi-Fi (ex. `192.168.1.56`).

#### 2. Configurer l'IP dans l'application Android
Modifiez la constante `SERVER_IP` dans `android_app/app/src/main/java/com/example/trackwatch/presentation/GestionFichiersActivity.kt` :
```kotlin
private val SERVER_IP = "192.168.X.X"
private val SERVER_PORT = "8000"
```
Puis compilez l'application depuis Android Studio (dossier `android_app/`).

#### 3. Installer sur la montre en Wi-Fi (Wireless ADB)
1. Activez les **Options pour les développeurs** et le **Débogage sans fil** sur la montre.
2. Appairez la montre :
   ```bash
   adb pair 192.168.X.X:PORT_PAIRING
   ```
3. Connectez et installez l'APK :
   ```bash
   adb connect 192.168.X.X:PORT_CONNEXION
   adb install android_app/app/build/outputs/apk/debug/app-debug.apk
   ```

#### 4. Utilisation et synchronisation
- **MODE SMART (IA)** : enregistre la série en RAM, prédit l'exercice localement via TFLite (`modele_trackwatch.tflite`), puis ouvre la sélection du poids (et des reps pour les exercices manuels) avant sauvegarde CSV.
- **MODE BRUT (LOCAL)** : permet de choisir l'exercice manuellement et d'enregistrer les données brutes pour l'entraînement.
- **Synchronisation** : depuis `MODE BRUT (LOCAL)` -> `GÉRER` -> `SYNCHRONISER`, tous les fichiers `.csv` stockés sur la montre sont envoyés par HTTP POST au backend puis supprimés de la montre en cas de succès.

---

### D. Pipelines hors-ligne (`Data_pipeline` et `Radar_chart`)

#### Pipeline d'entraînement ML (`server/serveur_pc/Data_pipeline/`)
Exécutez les scripts depuis `server/serveur_pc/Data_pipeline/` dans cet ordre :
1. `python data_01_02.py` — Interpolation 50 Hz + filtre Butterworth (`01_donnees_brutes_training/` -> `02_donnees_traitees/`).
2. `python data_02_03_interactive.py` — Éditeur interactif STAC découpant chaque fichier en exercice + `Nothing` (`02_donnees_traitees/` -> `03_donnees_trimmed/`).
3. `python data_03_04.py` — Génération des tenseurs 4 s (`04_donnees_tensor_devinexo/`).
4. `python data_03_04bis.py` — Génération des tenseurs 1 s (`04bis_donnees_tensor_rognage/`).
5. `training_cnn.ipynb` — Entraînement du modèle CNN 1D (Colab ou Jupyter) et export.

#### Pipeline biomécanique (`server/serveur_pc/Radar_chart/`)
Exécutez depuis `server/serveur_pc/Radar_chart/` :
1. `python data_preprocessing.py` — Pré-traitement 50 Hz + filtrage (`01_data_brutes/` -> `02_data_pretraitees/`).
2. `python data_STAC.py` — Vérification visuelle du rognage STAC.
3. `python data_ACP_converter.py` — Projection PCA (`03_data_STAC/` -> `04_data_ACP/`).
4. `python integration.py` — Intégration ZUPT/ZPUT 2 passes et affichage des métriques par répétition.

---

## 4. Tester sans la montre (Simulation d'upload)

### Option 1 : PowerShell
```powershell
$filePath = "server/serveur_pc/Data_pipeline/01_donnees_brutes_training/Benchpress_test.csv"
Invoke-RestMethod -Uri "http://localhost:8000/api/upload/training" -Method Post -InFile $filePath -Headers @{"File-Name"="Benchpress_2026_test.csv"; "Content-Type"="application/octet-stream"}
```

### Option 2 : Swagger UI
1. Ouvrez `http://localhost:8000/docs`.
2. Dépliez `POST /api/upload/training`, cliquez sur **Try it out**, sélectionnez un `.csv` brut issu de `01_donnees_brutes_training/` et cliquez sur **Execute**.
3. Vérifiez les logs du backend (`process_workout`) puis rafraîchissez `http://localhost:5173/history`.

---

## 5. Feuille de route (TODO)

### 1. Backend & Moteur biomécanique (`server/serveur_pc/api/`)
- [ ] **Brancher le flux SMART (`/api/upload/analyze`) sur `process_workout`** : adapter `services.py` pour accepter à la fois les CSV bruts (`Timestamp,SensorType,X,Y,Z`) et les CSV pré-interpolés du mode SMART (`Temps_s,Acc_X,...`).
- [ ] **Parser les métadonnées depuis le nom de fichier** : extraire automatiquement le poids (`XXKG`), les répétitions manuelles (`YYREPS`) et la date (actuellement `weight = 100.0`, `reps = 1` et `readiness_score = 85.0` sont codés en dur dans `services.py`).
- [ ] **Intégrer la vraie ACP et les 15 exercices de `Radar_chart/integration.py`** dans `services.py` (aujourd'hui seuls `Squat`, `Benchpress` et `Defaut` y figurent, avec `PC1 = X` en approximation et `stability_variance_pc3 = 0.1` en dur).
- [ ] **Calculer et stocker le `tempo_eccentric`** (colonne déjà présente dans `models.py`) ainsi que le `volume_load` de la séance.
- [ ] **Ajouter les endpoints CRUD manquants** : `DELETE /api/workouts/{id}`, mise à jour d'une série, et restriction de `allow_origins` en production.

### 2. Frontend React (`frontend/`)
- [ ] **Externaliser l'URL de l'API** : créer un `.env` avec `VITE_API_URL=http://localhost:8000` et remplacer les URLs codées en dur dans `HistoryList.jsx` et `FocusDashboard.jsx`.
- [ ] **Développer les pages placeholders** :
  - `Training.jsx` : tableau de bord du jour et score de readiness.
  - `AiCoach.jsx` : diagnostic biomécanique, suivi de la perte de vitesse (Velocity Loss) et recommandations.
  - `Labo.jsx` : exploration libre des signaux et croisement de métriques.
  - `Profile.jsx` : profil utilisateur, records personnels et évolution à long terme.
- [ ] **Améliorer la vue `History`** : filtres par exercice/groupe musculaire/date, suppression de séance, et gestion visible des erreurs réseau.
- [ ] **Optimiser le bundle** : chargement paresseux (`React.lazy`) des composants lourds comme Recharts.

### 3. Application Wear OS (`android_app/`)
- [ ] **Écran de configuration de l'IP serveur** sur la montre (via `SharedPreferences`) pour ne plus devoir modifier `GestionFichiersActivity.kt` et recompiler.
- [ ] **Supprimer l'ancien envoi TCP (port 5005)** dans `MenuLocalActivity.kt` et unifier l'ensemble de la synchronisation via HTTP (port 8000).
- [ ] **Ajouter un accès direct à la synchronisation** depuis l'écran d'accueil (`MainActivity`) sans passer par `MODE BRUT (LOCAL)`.
- [ ] **Retour haptique (vibreur)** au démarrage/arrêt de série et en fin de synchronisation.
- [ ] **Aligner le filtrage Butterworth** entre `SignalProcessor.kt` (`applyFiltFilt` actuellement désactivé) et le pré-traitement utilisé à l'entraînement du modèle TFLite.
- [ ] **Comptage de répétitions temps réel embarqué** : porter `findpeaksv1.py` en Kotlin dans l'application.

### 4. IA & Deep Learning (`server/serveur_pc/Data_pipeline/`)
- [ ] **Enrichir et ré-entraîner le classifieur** : consolider la classe `Nothing`, comparer CNN 1D vs CNN + LSTM et optimiser les hyperparamètres sur le split par série sans fuite.
- [ ] **Exploiter le dataset de rognage (`04bis_donnees_tensor_rognage`)** pour entraîner un modèle de détection début/fin de série sur fenêtres de 1 s.

---

## 6. Résolution des pannes courantes

### `ImportError: attempted relative import with no known parent package`
- **Cause** : lancement direct de `python api/main.py` sans contexte de package.
- **Solution** : lancez `python run_server.py` depuis la racine du dépôt, ou `python -m uvicorn api.main:app --reload --port 8000` depuis `server/serveur_pc`.

### La montre n'arrive pas à se connecter au serveur (timeout / erreur réseau)
1. Vérifiez que la montre et le PC sont sur le **même réseau Wi-Fi** (sans isolation client/réseau invité).
2. Autorisez Python ou le **port 8000 entrant** dans le pare-feu Windows.
3. Vérifiez que `SERVER_IP` dans `GestionFichiersActivity.kt` correspond à l'IPv4 actuelle du PC (`ipconfig`).

### Aucune courbe ne s'affiche dans `History`
1. Vérifiez que le backend tourne bien sur `http://localhost:8000` et répond sur `/api/workouts`.
2. Vérifiez que les fichiers JSON correspondants existent dans `server/serveur_pc/Data_pipeline/02_donnees_traitees/`.
3. Consultez les logs du terminal backend pour vérifier si `process_workout` a rencontré une erreur (par exemple si le CSV uploadé provient du mode SMART sans colonne `SensorType`).
