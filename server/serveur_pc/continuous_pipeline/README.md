# Continuous Pipeline (Post-Session)

Ce dossier regroupe les scripts dédiés à la **version continue** de TrackWatch (séance complète avec détection automatique des séries sur la montre puis nettoyage fin côté PC).

Il est volontairement séparé de `Data_pipeline/` et `Radar_chart/` pour ne pas modifier l'existant.

## Fichiers

- `continuous_config.py` : paramètres partagés (fréquences, seuils `score_mouvement`, filtres anti-dérackage/rackage, 15 exercices).
- `continuous_zupt.py` : moteur biomécanique complet en 2 passes pour séries enregistrées en continu :
  1. Rééchantillonnage 50 Hz + filtre passe-bas Butterworth 10 Hz (+ extraction optionnelle du cardio `SensorType=21`).
  2. Calcul du `score_mouvement` 3D pondéré selon le capteur principal de l'exercice et trimming grossier avec marge immobile.
  3. ACP 3D réelle (`Acc` et `Gyr`).
  4. Passe 1 sans ancres de pics (intégration + filtre passe-haut 0,2 Hz) → détection `TOP`/`BOTTOM`.
  5. Recalage fin (`snapping`) des bornes sur `argmin(score_mouvement)` dans ±0,2 s.
  6. Contrôle qualité anti-dérackage / rackage (copie temporaire 50 pts pour comparer la forme au cycle médian, vérification durée réelle, amplitude et angle du vecteur gravité).
  7. Passe 2 (ZUPT / ZPUT local exact **sans** passe-haut) sur chaque répétition validée, export JSON.
- `run_continuous_batch.py` : CLI pour traiter un fichier ou tout le dossier `01_continuous_raw/` et générer les JSON + graphiques de diagnostic (`--plot`).

## Format CSV attendu

Compatible avec deux formats :
- Brut Wear OS : `Timestamp,SensorType,X,Y,Z` (`1` = Acc, `4` = Gyr, `21` = HeartRate optionnel).
- Déjà interpolé : `Temps_s,Acc_X,Acc_Y,Acc_Z,Gyr_X,Gyr_Y,Gyr_Z`.

Les fichiers envoyés automatiquement par la montre ont le format `CONTINUOUS_<EXERCICE>_YYYYMMDD_HHMMSS.csv`.

## Dossiers générés

- `01_continuous_raw/` : CSV reçus via `POST /api/upload/continuous` (ou déposés manuellement).
- `02_continuous_processed/` : rapports JSON complets (résumé série, cardio, reps valides, reps rejetées avec raisons).
- `03_continuous_plots/` : graphiques PNG de diagnostic générés avec `--plot`.

## Utilisation rapide

Depuis `server/serveur_pc/continuous_pipeline/` :

```bash
python run_continuous_batch.py
python run_continuous_batch.py --input ../Data_pipeline/03_donnees_trimmed/Squat_20260720_122808_trimmed.csv --plot
```
