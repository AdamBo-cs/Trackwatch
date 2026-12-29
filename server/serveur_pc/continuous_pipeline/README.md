# Continuous Pipeline (Post-Session)

Ce dossier regroupe les scripts dédiés à la **version continue** de TrackWatch : capture automatique d'une séance complète sur la montre (`MODE CONTINU` + validation rapide exercice/poids + envoi auto `WorkManager`), puis rognage neuronal et analyse biomécanique ZUPT/ZPUT côté PC.

Il est volontairement séparé de `Data_pipeline/` et `Radar_chart/` pour ne pas impacter les scripts historiques.

---

## Fichiers

- `continuous_config.py` :
  - Paramètres partagés (50 Hz, filtres Butterworth 10 Hz / 0,2 Hz, seuils `score_mouvement`, heuristique de repli, seuils d'hystérésis adaptative `PASSE1_ADAPT_AMP_RATIO = 0.35`, angle gravité d'ancrage `SEUIL_DIFF_ANGLE_ANCRE_DEG = 20°`, règles conservatrices du contrôle qualité, et profils des 15 exercices).
  - Helpers `resoudre_exercice(nom_fichier)` et `extraire_poids_kg(nom_fichier)` (parse `_<POIDS>KG`, ex. `_80KG` ou `_12.5KG`).
- `nn_trimmer.py` & `modele_trimmer.pt` :
  - Inférence CPU du segmenteur temporel **1D CNN (`TrimmerCNN1D`, 26 477 paramètres)** entraîné par `Data_pipeline/train_trimmer.py` sur les fenêtres binaires de 1 s (`Active` vs `Nothing`, pas 0,2 s, split sans fuite par série).
  - Performances mesurées sur 41 séries inédites : **IoU moyen = 0.915 (médiane 0.940)**, **Recall = 0.982 (92.7 % >= 95 %)**, **Précision = 0.933** (vs heuristique `IoU = 0.773`, `Recall = 0.943`).
  - Repli transparent sur `trimming_grossier` si `torch` ou `modele_trimmer.pt` n'est pas disponible.
- `continuous_zupt.py` :
  Moteur biomécanique complet en 2 passes pour séries enregistrées en continu :
  1. **Chargement & prétraitement** : rééchantillonnage linéaire 50 Hz + passe-bas Butterworth ordre 4 (10 Hz) + extraction optionnelle du cardio (`SensorType=21`) et de la charge (`weight_kg`).
  2. **Score de mouvement 3D (`score_mouvement`)** : pondéré selon le capteur principal (`poids_acc`, `poids_gyr`).
  3. **Rognage automatique** : `trimming_nn` (`nn_cnn1d`) par défaut, sinon repli sur `trimming_grossier` adaptatif (`TRIM_SMOOTH_WIN_SEC = 2.0 s`, `TRIM_ADAPTIVE_RATIO = 0.35`, `MAX_PAUSE_INTRA_SERIE_SEC = 5.0 s`, `MARGE_TRIM_SEC = 0.8 s`). Option `skip_trim=True` pour traiter des fichiers déjà rognés manuellement.
  4. **ACP 3D robuste** : `PCA(n_components=3)` sur `Acc` et `Gyr` en excluant les chocs extrêmes (`score > P95`).
  5. **Passe 1 sans ancres + hystérésis adaptative** : intégration + passe-haut 0,2 Hz, puis détection en 2 temps (`seuil_adapt = max(seuil_amp, 0.35 * P65(excursions))`) pour ignorer les micro-blocages proches de l'échec.
  6. **Recalage, choix d'ancre & resserrage** : snapping des extrema sur `argmin(score_mouvement)` dans ±0,2 s, choix de l'ancre (`TOP` ou `BOTTOM`) par orientation du vecteur gravité au départ (repli immobilité si écart <= 20°), puis resserrage des plats de repos (`resserrer_bornes_cycle`).
  7. **Contrôle qualité conservateur** : vérification de la durée réelle (`[0.35x, 2.50x]`), amplitude (`[0.30x, 3.00x]`), inclinaison de gravité (`> 40°` aux bords, `> 60°` interne) et corrélation de forme sur copie temporaire à 50 pts (rejet dur `< 0.0`, rejet doux `< 0.40` uniquement si anomalie secondaire, sinon conservé avec `warnings: ["forme_variable"]`).
  8. **Passe 2 exacte (ZUPT / ZPUT local sans passe-haut)** : vitesse concentrique moy./pic, amplitude (`cm` ou `deg`), tempo excentrique/concentrique, stabilité `PC2`/`PC3`, perte de vitesse (`VL %`), tonnage (`volume_load_kg`), export JSON + graphique 4 panneaux (`sauvegarder_plot_diagnostic`).
- `run_continuous_batch.py` : CLI pour traiter un fichier précis ou tout un dossier de CSV et générer les JSON + graphiques PNG (`--plot`).

---

## Formats CSV acceptés

- **Brut Wear OS** : `Timestamp,SensorType,X,Y,Z` (`1` = Acc, `4` = Gyr, `21` = HeartRate optionnel).
- **Déjà interpolé 50 Hz** : `Temps_s,Acc_X,Acc_Y,Acc_Z,Gyr_X,Gyr_Y,Gyr_Z`.

Les fichiers envoyés automatiquement par la montre en mode continu suivent le format :

```text
CONTINUOUS_<EXERCICE>_<YYYYMMDD_HHMMSS>_<POIDS>KG.csv
```

---

## Dossiers générés

- `01_continuous_raw/` : CSV reçus via `POST /api/upload/continuous` (protégé par `X-API-Key`).
- `02_continuous_processed/` : rapports JSON complets (résumé série, `weight_kg`, `volume_load_kg`, cardio, `trim_window_s.method`, reps valides avec courbes 50 Hz, reps rejetées avec raisons) lus directement par la WebApp (`GET /api/continuous/sessions`).
- `03_continuous_plots/` : graphiques PNG de diagnostic 4 panneaux générés avec `--plot`.

---

## Utilisation rapide

Depuis `server/serveur_pc/continuous_pipeline/` :

```bash
# Traiter tous les CSV présents dans 01_continuous_raw/
python run_continuous_batch.py

# Traiter un fichier précis avec graphique de diagnostic
python run_continuous_batch.py --input ../Data_pipeline/01_donnees_brutes_training/Benchpress_20260801_114610.csv --plot

# Ré-entraîner le trimmer neuronal 1D CNN (depuis Data_pipeline/)
python ../Data_pipeline/data_03_04bis.py
python ../Data_pipeline/train_trimmer.py
```
