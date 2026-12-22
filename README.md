# TrackWatch

<div align="center">
  <img src="assets/logo_long.png" alt="TrackWatch Logo" />
</div>

<p align="center">
  <strong>End-to-End Wearable Sensing, On-Device Deep Learning, and Biomechanical Analytics for Strength Training</strong><br />
  <em>Kotlin (Wear OS 3.0+ / API 30+) &middot; TensorFlow Lite &middot; Python (FastAPI, SciPy, scikit-learn, Keras, SQLAlchemy) &middot; React 19 &middot; Recharts</em>
</p>

> **Technical Documentation:** See [`architecture.md`](architecture.md) for system diagrams, API contracts, and database schema, [`GUIDE_LANCEMENT_ET_TODO.md`](GUIDE_LANCEMENT_ET_TODO.md) for local setup instructions and the engineering backlog, and [`server/serveur_pc/continuous_pipeline/README.md`](server/serveur_pc/continuous_pipeline/README.md) for continuous post-session CLI details.

---

## Project Overview

TrackWatch is a full-stack embedded ML and biomechanics system designed to identify weightlifting exercises automatically, reconstruct bar and limb kinematics from raw smartwatch IMU data, and ultimately optimize training progression through state-space modeling and optimal control.

Every layer—from 50 Hz sensor acquisition and on-wrist neural inference to digital signal processing, anti-drift integration, backend persistence, and interactive kinematic visualization—is built end to end.

### What Is Currently Implemented

- **Wear OS Application & Edge Inference (`android_app/`)**
  - **Smart Mode (Single-Set On-Device AI):** Streams 6-axis IMU data (`Acc` + `Gyr`) in memory, linearly interpolates to a uniform 50 Hz grid, and runs an embedded TensorFlow Lite 1D CNN (`modele_trackwatch.tflite`) across 16 classes (15 exercises + `Nothing`) using window-averaged probability voting, followed by a load/repetition confirmation screen.
  - **Continuous Mode (`continuous/`, Full-Session Capture):** `ContinuousSessionService` runs as a `health` foreground service with a partial `WakeLock` (screen-off capture supported), an 8 s raw pre-roll ring buffer to avoid losing the first repetition, single-threaded buffered CSV writes, and optional heart-rate capture (`TYPE_HEART_RATE`, `SensorType=21`). An energy/variance hysteresis state machine transitions `IDLE -> RECORDING` (`energy >= 1.6` for 1 s), runs TFLite inference at 1 Hz only while `RECORDING`, stops after `energy < 0.6` for 10 s or mean `p(Nothing) >= 0.80` over 10 inferences (or 120 s cap), discards `< 6 s` / `Nothing`-only bursts, and uploads files (`CONTINUOUS_<EXO>_<YYYYMMDD_HHMMSS>.csv`) via `SYNC CONTINU`.
  - **Local Mode (Dataset Collection):** Records labeled raw IMU logs to CSV for offline training and DSP experiments.

- **Continuous Post-Session Biomechanics Engine (`server/serveur_pc/continuous_pipeline/`)**
  - Dedicated pipeline (isolated from `Data_pipeline/` and `Radar_chart/`) accepting both raw Wear OS CSVs (`Timestamp,SensorType,X,Y,Z`, optional `SensorType=21` HR) and pre-interpolated 50 Hz CSVs (`Temps_s,Acc_*,Gyr_*`).
  - Combines 3D exercise-weighted stillness scoring (`score_mouvement`), adaptive smoothed trimming, shock-robust PCA, anchor-free Pass 1 discovery (`0.2 Hz` high-pass Butterworth), rest-anchor snapping and boundary tightening, conservative anti-rack/setup cycle quality control, and exact Pass 2 local ZUPT/ZPUT without high-pass distortion.
  - Outputs structured JSON reports (set summary, heart rate, valid reps, rejected reps with explicit reasons, and per-rep curves) plus 4-panel diagnostic PNG plots.

- **Leak-Free DSP & Machine Learning Pipeline (`server/serveur_pc/Data_pipeline/`)**
  - **Preprocessing & Trimming:** 50 Hz linear resampling, 4th-order zero-phase Butterworth low-pass filtering ($f_c = 10\text{ Hz}$), and Disjoint Template Matching (STAC) paired with a PyQtGraph interactive editor to isolate active sets and automatically export `Nothing` segments.
  - **Leak-Free Evaluation (`data_03_04.py`):** Stratified 80/20 train/validation split strictly at the **recording/series level** so overlapping 4 s sliding windows (80% overlap, 0.8 s stride) never leak between train and validation. Segments sharing a `YYYYMMDD_HHMMSS` timestamp are grouped together.
  - **1D CNN & Per-Series Validation (`training_cnn.ipynb`):** Trains a 16-class 1D CNN on `(200, 6)` windows and evaluates both window-level metrics and series-level predictions (mean softmax probability & majority vote), with per-series sliding-window prediction histograms and an explicit reading legend.

- **Offline Research Biomechanics (`server/serveur_pc/Radar_chart/`)**
  - Legacy offline workflow where PCA is applied at step 3 (`data_ACP_converter.py`, `03_data_STAC/` to `04_data_ACP/`) to feed the 15-exercise presets in `integration.py`.

- **Backend API & Web Analytics Dashboard (`server/serveur_pc/api/` & `frontend/`)**
  - **FastAPI + SQLAlchemy** server (SQLite locally, PostgreSQL via `DATABASE_URL`) supporting single-set uploads (`POST /api/upload/training`, `POST /api/upload/analyze`) and continuous mode endpoints (`POST /api/upload/continuous`, `GET /api/continuous/sessions`, `GET /api/continuous/sessions/{json_filename}`) executed asynchronously via `BackgroundTasks`.
  - **React 19 + Vite + Tailwind CSS + Recharts** web app with an interactive `History` view and Focus State velocity dashboard.

### Research Direction & Next Milestones

1. **Neural Architecture Benchmarking, Automated Trimming & Calibration**
   - Benchmark alternative time-series architectures on the leak-free series-level split—including `BatchNormalization` + `GlobalAveragePooling1D` compact CNNs (~46k params), **1D ResNet / InceptionTime**, **Temporal Convolutional Networks (TCN)**, **CNN-LSTM / BiGRU** hybrids, and lightweight **Time-Series Transformers**—comparing unseen-series generalization (`val_loss`, series-level F1, calibration) against TFLite footprint and latency on Wear OS.
   - **Neural-Network-Based Automatic Set Trimming:** Replace threshold/STAC heuristics with a dedicated segmentation model trained on short 1 s sliding windows (`data_03_04bis.py` / `04bis_donnees_tensor_rognage/`) to detect exact `Active` vs. `Nothing` boundaries across exercises.
   - Add IMU-specific augmentation (3D axis perturbations, amplitude scaling, sensor jitter) and probability calibration (class weights, L2 weight decay, label smoothing, `EarlyStopping` + `ReduceLROnPlateau`).

2. **Performance Forecasting & Training Optimization (Kalman Filter + MPC)**
   - **Latent State Estimation (Kalman Filter / EKF):** Model athlete fitness, acute/chronic fatigue, and readiness as a discrete-time state-space system fusing noisy session-level biomechanical KPIs (concentric velocity, intra-set velocity loss, range of motion, `PC3` stability, volume load) with explicit uncertainty bounds.
   - **Closed-Loop Load Prescription (MPC):** Embed the filtered state-space model inside a receding-horizon **Model Predictive Controller** to prescribe upcoming intensity, volume, and recovery while respecting fatigue ceilings and velocity-loss constraints.

3. **Production Pipeline Unification & Real-Time Edge Counting**
   - Align watch-side preprocessing (`APPLY_BUTTERWORTH_FILTER`) with newly exported filtered TFLite models.
   - Unify `/api/upload/analyze` and `continuous_pipeline/` outputs with `api/services.py` and the SQLAlchemy database, parse exercise/load/rep metadata automatically, and port `findpeaksv1.py` to Kotlin for real-time on-wrist rep counting.

---

## System Architecture

```mermaid
graph LR
    WatchSingle["Wear OS Watch\nLOCAL / SMART Mode\n50 Hz IMU + TFLite"] -->|POST /api/upload/training\nor /analyze| API["FastAPI Backend\nBackgroundTasks + SQLAlchemy"]
    WatchCont["Wear OS Watch\nMODE CONTINU (ForegroundService)\n8 s pre-roll + Energy/NN Hysteresis + HR"] -->|POST /api/upload/continuous| API
    API -->|Single-set KPIs| DB[("SQLite / PostgreSQL")]
    API -->|50 Hz JSON| StoreSingle["Data_pipeline/\n02_donnees_traitees"]
    API -->|Continuous JSON & Reports| StoreCont["continuous_pipeline/\n02_continuous_processed"]
    Web["React / Vite Dashboard\nHistory + Focus State + Recharts"] -->|GET /api/workouts| API
    Offline["Offline Research Pipelines\nData_pipeline (ML) & Radar_chart (ACP)"] -.->|TFLite model & DSP params| WatchSingle
    Offline -.->|Exercise presets & ZUPT/ZPUT| StoreCont
```

---

## Signal Processing, Kinematics & ML Methodology

The raw smartwatch stream is a 6-channel multivariate time series (plus optional heart rate in Continuous Mode):

$$
S(t) = [A_x(t), A_y(t), A_z(t), G_x(t), G_y(t), G_z(t)]
$$

### 1. Resampling and Low-Pass Filtering

Android sensor callbacks are event-driven and irregularly spaced. Recordings are linearly interpolated onto a uniform $f_s = 50\text{ Hz}$ grid and filtered with a 4th-order zero-phase Butterworth low-pass filter ($f_c = 10\text{ Hz}$) to suppress high-frequency mechanical noise while preserving human lifting dynamics.

> **Deployment Alignment Note:** `data_01_02.py` applies the 10 Hz Butterworth filter prior to exporting `03_donnees_trimmed/` (verified at only 0.43% signal energy above 12 Hz on a sample squat). On the watch, `SignalProcessor.kt` has `applyFiltFilt` commented out and `ContinuousClassifier.kt` defaults `APPLY_BUTTERWORTH_FILTER = false` to stay consistent with the older deployed `modele_trackwatch.tflite`. Re-enable watch-side filtering whenever deploying a model trained from the filtered pipeline.

### 2. STAC Endpoint Detection (Offline ML Dataset Preparation)

To isolate active sets from setup/rest periods when building the training dataset (`Data_pipeline/`), Disjoint Template Matching scans non-overlapping candidate windows ($W_{test} \cap W_{ref} = \emptyset$) and computes the maximum local Pearson correlation across accelerometer and gyroscope signals:

$$
r = \frac{\sum (W_{ref} - \mu_{ref})(W_{test} - \mu_{test})}{\sqrt{\sum (W_{ref} - \mu_{ref})^2 \sum (W_{test} - \mu_{test})^2}}, \qquad Score(t) = \max(r_{acc}(t), r_{gyr}(t))
$$

Regions exceeding the correlation threshold (with safety padding) define the active exercise; surrounding segments are automatically labeled `Nothing`.

### 3. Continuous Mode Kinematics Pipeline (`continuous_pipeline/`)

Continuous recordings contain pre-roll stillness, setup movements, pauses, and post-set rack slams. Each recording passes through seven stages:

1. **Exercise-Weighted 3D Stillness Score (`score_mouvement`):** Evaluates a 0.25 s rolling window combining accelerometer variance, deviation from gravity ($g = 9.81\text{ m/s}^2$), and mean gyroscope norm, weighted by the exercise's primary sensor (`poids_acc`, `poids_gyr` in `continuous_config.py`):

   $$
   \text{score}(t) = 2 \left[ w_{acc}\left(\frac{\mathrm{Var}(\|A\|)}{0.2} + \frac{\overline{|\|A\| - g|}}{0.5}\right) + w_{gyr}\frac{\overline{\|G\|}}{0.3} \right]
   $$

   Values near `0` indicate a stationary wrist; `<= 2.5` is treated as stationary.

2. **Adaptive Smoothed Trimming (`trimming_grossier`):** Computes a 1.5 s rolling median of `score_mouvement`, derives an adaptive threshold `max(2.5, 0.45 * P65(score_smooth > 2.5))`, merges intra-set gaps up to 4.0 s, selects the longest contiguous active block (discarding isolated setup/rack bursts), and keeps a 1.5 s safety margin on each side.

3. **Shock-Robust PCA Alignment (`appliquer_acp`):** Fits 3-component PCA separately on `Acc` and `Gyr` while excluding samples above the 95th percentile of `score_mouvement` so violent rack slams cannot rotate `PC1` away from the true movement axis. All samples are then projected onto `PC1`–`PC3`.

4. **Anchor-Free Pass 1 Discovery:** Integrates the median-centered primary signal (`Acc_PC1` or `Gyr_PC1`) and applies a zero-phase `0.2 Hz` high-pass Butterworth filter to eliminate drift without requiring manual rest anchors, yielding candidate `TOP` and `BOTTOM` extrema.

5. **Rest-Anchor Snapping & Boundary Tightening:** Removes artificial boundary extrema (`0`, `len - 1`), snaps each extremum to `argmin(score_mouvement)` within $\pm 0.2\text{ s}$, automatically picks the more stationary extremum type (`TOP` or `BOTTOM`) as the cycle anchor to stay robust against PCA sign flips, and advances/retreats `start` and `end` through flat resting plateaus (`score <= 2.5` and $|v_{P1}| \le 0.12\,v_{peak}$).

6. **Conservative Cycle Quality Control:** Evaluates each candidate repetition using **real** kinematic checks (duration ratio outside `[0.35x, 2.50x]` or amplitude ratio outside `[0.30x, 3.00x]` of the set median, gravity-vector tilt `> 40 deg` on edge cycles / `> 60 deg` on internal cycles) plus shape correlation computed on a **temporary 50-point resample** against the median cycle (hard reject only if `corr < 0.0`; weak shape `corr < 0.40` rejects only when paired with a secondary anomaly, otherwise the rep is kept with `warnings: ["forme_variable"]`). Real tempo and duration differences are preserved for Pass 2.

7. **Exact Pass 2 Integration (ZUPT / ZPUT):** Re-integrates each validated cycle locally on its exact raw timestamps **without high-pass filtering**, applying linear drift correction on both velocity (**ZUPT**) and position (**ZPUT**) to extract range of motion (`cm` or `deg`), concentric mean/peak velocity (`m/s` or `rad/s`), eccentric/concentric tempo, lateral stability (`PC3` variance), and intra-set velocity loss (%).

### 4. Leak-Free 1D CNN & Per-Series Histograms (`Data_pipeline/`)

- **Tensor Format & Split:** 4 s sliding windows at 50 Hz (`(200, 6)`, 0.8 s stride / 80% overlap). `data_03_04.py` performs a stratified 80/20 split per class at the **recording level**, guaranteeing zero shared recordings between training and the **67 unseen validation series** (`1,601` windows across all 16 classes).
- **Current Saved Baseline (`training_cnn.ipynb`):** `Conv1D(64, k=3)` -> `MaxPooling1D(2)` -> `Conv1D(128, k=3)` -> `MaxPooling1D(2)` -> `Flatten` -> `Dense(128)` -> `Dropout(0.5)` -> `Softmax(16)` (25 epochs, Adam).
- **Per-Series Validation Histograms:** For each unseen validation series, plots:
  - **Green band:** ground-truth class.
  - **Blue bar:** percentage (and exact count) of sliding windows predicting that class (`argmax`).
  - **Orange bar:** mean softmax probability assigned to that class across all windows in the series.

---

## Results & Diagnostic Visualizations

### Continuous Pipeline Validation (8 Raw Untrimmed Recordings)

All metrics below were produced by running `continuous_zupt.py` directly on raw, untrimmed recordings from `01_donnees_brutes_training/` using conservative cycle QC (no manual trimming):

| Exercise | Sensor | Raw Dur. (s) | Adaptive Trim (s) | Valid / Total Reps | Avg Amp | Avg Conc. Vel. | Vel. Loss (%) | Rejected Cycles (Reason) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Squat** | `Acc` | 46.90 | 14.84 – 46.90 | **10 / 10** | 149.7 cm | 1.200 m/s | -73.6% | None |
| **Benchpress** | `Acc` | 30.78 | 6.54 – 30.78 | **10 / 11** | 23.9 cm | 0.189 m/s | -7.5% | #11 (`amplitude_atypique`, `angle_gravite_eleve`) |
| **Barbellrow** | `Acc` | 24.92 | 0.00 – 24.92 | **11 / 11** | 81.2 cm | 0.809 m/s | -39.4% | None |
| **Latpulldown** | `Acc` | 34.48 | 0.00 – 28.04 | **7 / 7** | 79.6 cm | 0.517 m/s | +21.7% | None (post-set slam trimmed) |
| **Curlbiceps** | `Gyr` | 41.52 | 0.04 – 41.52 | **10 / 11** | 148.7 deg | 1.569 rad/s | -23.9% | #11 (`amplitude_atypique`, `angle_gravite_eleve`) |
| **Lateralraise** | `Gyr` | 30.42 | 0.00 – 30.42 | **10 / 10** | 122.8 deg | 2.631 rad/s | +18.5% | None |
| **Pecfly** | `Gyr` | 37.28 | 0.00 – 28.98 | **12 / 13** | 63.7 deg | 1.539 rad/s | +46.3% | #13 (`amplitude_atypique`) |
| **Overheadtricepsextension** | `Gyr` | 30.22 | 0.00 – 30.22 | **8 / 11** | 61.1 deg | 1.220 rad/s | -18.5% | #1 & #11 (`angle_gravite_eleve`), #9 (`forme_inversee`) |

> *Note:* Negative velocity-loss values indicate faster final reps compared to early reps; the sign convention follows `(v_first - v_last) / v_first`.

### 4-Panel Diagnostic Plots

Each diagnostic image shows: **(1)** shock-robust `PC1` signal after adaptive trimming, **(2)** 3D weighted `score_mouvement` with stillness threshold (green dashed) and snapped `TOP` anchors (green dots), **(3)** Pass 1 high-pass position (light blue) vs. exact Pass 2 ZPUT position (orange = valid, grey = rejected), and **(4)** temporary 50-point resampled cycle shapes compared against the median cycle (black = median, blue = valid, red dashed = rejected).

| Lat Pulldown — Untrimmed (7/7 valid, slam trimmed) | Bench Press — Untrimmed (10/11 valid, rack slam rejected) |
| :---: | :---: |
| ![Lat Pulldown continuous diagnostic](assets/docs/latpulldown_continuous_diag.png) | ![Bench Press continuous diagnostic](assets/docs/benchpress_continuous_diag.png) |
| **Squat — Untrimmed (10/10 valid, 14.8 s setup trimmed)** | **Bicep Curl — Untrimmed (`Gyr_PC1`, 10/11 valid)** |
| ![Squat continuous diagnostic](assets/docs/squat_continuous_diag.png) | ![Curl Biceps continuous diagnostic](assets/docs/curlbiceps_continuous_diag.png) |

### Leak-Free 1D CNN Validation Summary

From the saved execution of `server/serveur_pc/Data_pipeline/training_cnn.ipynb` on **67 completely unseen validation series** (`1,601` sliding windows, 16 classes):

- **Window-level validation loss:** `0.6465`
- **Window-level validation accuracy:** `94.13%`
- **Series-level accuracy (mean softmax probability):** `64 / 67 (95.52%)`
- **Series-level accuracy (majority vote):** `65 / 67 (97.01%)`

---

## Repository Structure

```text
Trackwatch/
├── run_server.py                     # FastAPI backend entry point
├── README.md                         # Project overview, methodology & results (English)
├── architecture.md                   # Detailed architecture & DB schema (French)
├── GUIDE_LANCEMENT_ET_TODO.md        # Setup, launch guide & backlog (French)
├── android_app/                      # Wear OS application (Kotlin + TensorFlow Lite)
│   └── app/src/main/java/com/example/trackwatch/presentation/
│       ├── MainActivity.kt           # Entry menu (LOCAL, SMART, MODE CONTINU)
│       ├── SignalProcessor.kt        # Single-set 50 Hz resampling & TFLite inference
│       └── continuous/               # ContinuousSessionService, ContinuousClassifier, ContinuousModeActivity
├── frontend/                         # Web application (React 19 + Vite + Tailwind + Recharts)
├── server/
│   ├── requirements.txt              # Python dependencies
│   ├── .env.example                  # Optional PostgreSQL DATABASE_URL template
│   └── serveur_pc/
│       ├── api/                      # FastAPI routes, SQLAlchemy models, ZPUT service
│       ├── Data_pipeline/            # ML training pipeline (NO PCA): STAC, leak-free split, CNN notebook
│       │   ├── 01_donnees_brutes_training/
│       │   ├── 01bis_donnees_brutes_smart/
│       │   ├── 02_donnees_traitees/
│       │   ├── 03_donnees_trimmed/
│       │   ├── 04_donnees_tensor_devinexo/
│       │   └── 04bis_donnees_tensor_rognage/
│       ├── Radar_chart/              # Legacy offline biomechanics (PCA at step 3: 03_data_STAC -> 04_data_ACP)
│       └── continuous_pipeline/      # Post-session continuous engine (adaptive trim, robust PCA, QC, ZUPT/ZPUT)
│           ├── continuous_config.py
│           ├── continuous_zupt.py
│           ├── run_continuous_batch.py
│           ├── 01_continuous_raw/
│           ├── 02_continuous_processed/
│           └── 03_continuous_plots/
├── assets/
│   ├── logo.png, logo_long.png       # Project logos
│   └── docs/                         # Embedded diagnostic figures for README
└── design/                           # WebApp UI mockups
```

---

## Quick Start

### 1. Clone the Repository

```bash
git clone git@github.com:AdamBo-cs/TrackWatch.git
cd TrackWatch
```

### 2. Backend Setup and Launch

```bash
pip install -r server/requirements.txt
python run_server.py
```

The API listens on `http://0.0.0.0:8000` with interactive Swagger documentation at `http://localhost:8000/docs`.

### 3. Run the Continuous Post-Session Pipeline (CLI)

From `server/serveur_pc/continuous_pipeline/`:

```bash
# Process all CSVs uploaded to 01_continuous_raw/
python run_continuous_batch.py

# Process a single raw file and generate a 4-panel diagnostic PNG
python run_continuous_batch.py --input ../Data_pipeline/01_donnees_brutes_training/Benchpress_20260801_114610.csv --plot
```

### 4. Frontend Setup and Launch

```bash
cd frontend
npm install
npm run dev
```

The web app runs at `http://localhost:5173`.

### 5. Wear OS Configuration and Installation (Wireless ADB)

1. Find your PC's local IPv4 address (`ipconfig` on Windows) and update `SERVER_IP` in both:
   - `android_app/app/src/main/java/com/example/trackwatch/presentation/GestionFichiersActivity.kt` (single-set sync)
   - `android_app/app/src/main/java/com/example/trackwatch/presentation/continuous/ContinuousModeActivity.kt` (continuous sync)
2. Build the debug APK locally in Android Studio (`android_app/`).
3. Enable **Developer Options** and **Wireless Debugging** on the watch, then pair and install:

```bash
adb pair 192.168.X.X:PAIRING_PORT
adb connect 192.168.X.X:CONNECT_PORT
adb install android_app/app/build/outputs/apk/debug/app-debug.apk
```

---

## Roadmap

- [x] **Wear OS Sensing & Edge Inference**
  - Dual single-set capture: Local mode (raw CSV) and Smart mode (on-device TFLite 1D CNN + weight/rep picker)
  - 50 Hz IMU recording and Wi-Fi HTTP synchronization
- [x] **Continuous Full-Session Mode (Watch + Post-Session PC Pipeline)**
  - `ForegroundService` (`health` + `WakeLock`), 8 s pre-roll buffer, energy/NN hysteresis (`IDLE <-> RECORDING`), optional heart rate (`SensorType=21`), and `POST /api/upload/continuous`
  - Adaptive smoothed trimming, shock-robust PCA, anchor-free Pass 1 (`0.2 Hz` HP), `score_mouvement` snapping, boundary tightening, conservative cycle QC, exact Pass 2 ZUPT/ZPUT, and 4-panel diagnostic PNG generation
- [x] **DSP & Leak-Free ML Pipeline**
  - 50 Hz resampling, 4th-order Butterworth filtering, and STAC interactive trimming with `Nothing` class generation
  - Series-level stratified 80/20 split (67 unseen validation series) and per-series validation histograms
- [x] **Backend API & WebApp Foundation**
  - FastAPI + SQLAlchemy backend (SQLite / PostgreSQL) with single-set and continuous endpoints
  - React `History` dashboard with Focus State velocity curves
- [ ] **Neural Architecture Benchmarking, Auto-Trimming & Calibration**
  - Compare compact `BatchNormalization` + `GlobalAveragePooling1D` CNN (~46k params), 1D ResNet, TCN, CNN-LSTM/BiGRU, and lightweight Time-Series Transformers on unseen series
  - Train a neural-network-based automatic set trimmer on 1 s windows (`data_03_04bis.py`)
  - Align `APPLY_BUTTERWORTH_FILTER` on Wear OS with re-exported filtered TFLite models and add augmentation/calibration
- [ ] **State-Space Performance Prediction & Optimal Control**
  - Design a Kalman / Extended Kalman Filter estimating latent fitness, fatigue, and readiness from kinematic KPIs
  - Implement a receding-horizon Model Predictive Controller (MPC) for constraint-aware load prescription
- [ ] **System Unification, Wear OS Verification & Real-Time Edge Counting**
  - Compile and field-test the `continuous/` Android module on device across a full 1-hour session (battery, memory, HR)
  - Unify Smart CSV and continuous JSON ingestion in `api/services.py` and the SQLAlchemy DB
  - Port real-time repetition counting (`findpeaksv1.py`) to Kotlin and complete the remaining frontend views
