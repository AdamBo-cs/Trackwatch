# TrackWatch

<div align="center">
  <img src="assets/logo_long.png" alt="TrackWatch Logo" />
</div>

<p align="center">
  <strong>End-to-End Wearable Sensing, On-Device Deep Learning, and Biomechanical Analytics for Strength Training</strong><br />
  <em>Kotlin (Wear OS 3.0+ / API 30+) &middot; TensorFlow Lite &middot; Python (FastAPI, SciPy, Keras, SQLAlchemy) &middot; React 19 &middot; Recharts</em>
</p>

> **Technical Documentation:** See [`architecture.md`](architecture.md) for detailed system diagrams, API contracts, and database schema, and [`GUIDE_LANCEMENT_ET_TODO.md`](GUIDE_LANCEMENT_ET_TODO.md) for local setup instructions and the detailed engineering backlog.

---

## Project Overview

TrackWatch is a full-stack embedded ML and biomechanics system designed to automatically identify weightlifting exercises, reconstruct bar/limb kinematics from raw smartwatch IMU data, and ultimately optimize training progression through state-space modeling and optimal control.

Every layer of the system—from 50 Hz sensor acquisition and on-wrist neural inference to digital signal processing, backend persistence, and interactive kinematic visualization—is built end to end.

### What Is Currently Implemented

- **Wear OS Application & Edge Inference (`android_app/`)**
  - **Smart Mode (On-Device AI):** Streams 6-axis IMU data (`Acc` + `Gyr`) in memory, linearly interpolates to a uniform 50 Hz grid, and runs an embedded TensorFlow Lite 1D CNN (`modele_trackwatch.tflite`) across 16 classes (15 weightlifting exercises + a `Nothing` rest class) using window-averaged probability voting, followed by a load/repetition confirmation screen.
  - **Local Mode (Dataset Collection):** Captures labeled raw sensor logs to CSV for offline training and signal-processing experiments.
  - **Wi-Fi Synchronization:** Pushes recorded sets to the local backend over HTTP (`POST /api/upload/training` and `POST /api/upload/analyze`).

- **Leak-Free DSP & Machine Learning Pipeline (`server/serveur_pc/Data_pipeline/`)**
  - **Preprocessing & Trimming:** 50 Hz linear resampling, 4th-order zero-phase Butterworth low-pass filtering ($f_c = 10\text{ Hz}$), and Disjoint Template Matching (STAC) endpoint detection paired with a PyQtGraph interactive editor to cleanly isolate active sets and automatically generate `Nothing` segments.
  - **Leak-Free Evaluation:** Stratified 80/20 train/validation split strictly at the **recording/series level** (`data_03_04.py`) so that overlapping 4 s sliding windows (80% overlap, 0.8 s stride) never leak between training and validation.
  - **Compact 1D CNN (`training_cnn.ipynb`):** ~46k-parameter architecture with in-model input `BatchNormalization` (directly deployable to TFLite without extra preprocessing on the watch), three `Conv1D` blocks, `GlobalAveragePooling1D` for phase invariance, balanced class weights, `ReduceLROnPlateau`, `EarlyStopping`, and per-series sliding-window validation histograms.

- **Biomechanical Kinematics Engine (`server/serveur_pc/Radar_chart/` & `server/serveur_pc/api/services.py`)**
  - Principal Component Analysis (`data_ACP_converter.py`) to extract orientation-independent movement axes (`PC1`–`PC3`).
  - Two-pass anti-drift integration (**ZUPT / ZPUT**, `integration.py`) across 15+ exercise profiles to reconstruct concentric mean/peak velocity, range of motion (cm / degrees), active eccentric/concentric tempo, and lateral stability (`PC3` variance).

- **Backend API & Web Analytics Dashboard (`server/serveur_pc/api/` & `frontend/`)**
  - **FastAPI + SQLAlchemy** server (SQLite locally, PostgreSQL via `DATABASE_URL`) executing asynchronous ZPUT processing (`BackgroundTasks`), persisting workout/exercise/set KPIs, and exporting 50 Hz time-series JSON files.
  - **React 19 + Vite + Tailwind CSS + Recharts** web application featuring an interactive `History` view with a Focus State dashboard for inspecting set metrics and velocity profiles.

### Research Direction & Next Milestones

1. **Neural Architecture Benchmarking, Automated Trimming & Calibration**
   - Benchmark alternative time-series architectures on the leak-free series-level split—including **1D ResNet / InceptionTime**, **Temporal Convolutional Networks (TCN)**, **CNN-LSTM / BiGRU** hybrids, and lightweight **Time-Series Transformers**—comparing unseen-series generalization (`val_loss`, series-level F1, probability calibration) against TFLite memory footprint and inference latency on Wear OS.
   - **Neural-Network-Based Automatic Set Trimming (Temporal Segmentation):** Replace manual/STAC threshold-based trimming with a dedicated neural segmentation model trained on short 1 s sliding windows (`data_03_04bis.py` / `04bis_donnees_tensor_rognage/`) to automatically detect exact active-set boundaries (`Active` vs. `Nothing`) across diverse exercises without per-exercise heuristic tuning.
   - Introduce IMU-specific data augmentation (3D axis perturbations, amplitude scaling, sensor jitter) and calibration techniques (L2 weight decay, label smoothing) to mitigate overconfidence on unseen sessions.

2. **Performance Forecasting & Training Optimization (Kalman Filter + MPC)**
   - **Latent State Estimation via Kalman Filtering:** Model athlete performance, acute/chronic fatigue, and neuromuscular readiness as a discrete-time state-space system (building on fitness-fatigue / impulse-response dynamics). Fuse noisy session-level biomechanical measurements—concentric velocity, intra-set velocity loss, range of motion, `PC3` stability, and volume load—using a **Kalman Filter** (extending to an Extended/Unscented Kalman Filter for nonlinear load-velocity curves) to track latent physiological states with explicit uncertainty estimates.
   - **Closed-Loop Load Prescription via Model Predictive Control (MPC):** Leverage the filtered state-space model inside a receding-horizon **Model Predictive Controller** to compute optimal upcoming session loads (intensity, volume, and recovery spacing), maximizing strength/power progression while enforcing hard physiological constraints (fatigue ceilings, velocity-loss thresholds, and recovery bounds).

3. **Production Pipeline Unification & Real-Time Edge Counting**
   - Unify `/api/upload/analyze` (Smart CSV format) with `api/services.py`, parse exercise/load/rep metadata from filenames, and port the full PCA + 15-exercise presets from `Radar_chart/integration.py` into the live API service.
   - Port the $O(N)$ hysteresis peak detector (`findpeaksv1.py`) to Kotlin for real-time on-wrist repetition counting and complete the remaining frontend views (`Training`, `AI Coach`, `Le Labo`, `Profile`).

---

## System Architecture

```mermaid
graph LR
    Watch["Wear OS Watch (Kotlin)\n50 Hz IMU + TFLite 1D CNN"] -->|HTTP POST CSV| API["FastAPI Backend\nBackground ZPUT + SQLAlchemy"]
    API -->|KPIs| DB[("SQLite / PostgreSQL")]
    API -->|50 Hz JSON| Store["Processed Time Series"]
    Web["React / Vite Dashboard\nFocus State + Recharts"] -->|HTTP GET| API
    Offline["Offline Research Pipelines\nSTAC, PCA, ZPUT, CNN Training"] -.->|TFLite model & DSP params| Watch
    Offline -.->|Kinematics algorithms| API
```

---

## Signal Processing, Kinematics & ML Methodology

The raw smartwatch stream is a 6-channel multivariate time series combining 3-axis linear acceleration and 3-axis angular velocity:

$$
S(t) = [A_x(t), A_y(t), A_z(t), G_x(t), G_y(t), G_z(t)]
$$

### 1. Resampling and Filtering

Android sensor callbacks are event-driven and irregularly spaced. Raw recordings are linearly interpolated to a constant sampling rate of $f_s = 50\text{ Hz}$ and filtered with a 4th-order zero-phase low-pass Butterworth filter ($f_c = 10\text{ Hz}$) to suppress high-frequency mechanical noise while preserving human movement dynamics.

### 2. Endpoint Detection (Disjoint Template Matching / STAC)

To isolate active repetitions from setup and rest periods, the pipeline computes either sensor L2 magnitudes:

$$
M(t) = \sqrt{X(t)^2 + Y(t)^2 + Z(t)^2}
$$

or axis-wise scores within a bounded temporal horizon. For each reference window $W_{ref}$, the algorithm scans non-overlapping candidate windows ($W_{test} \cap W_{ref} = \emptyset$) and computes the maximum local Pearson correlation coefficient:

$$
r = \frac{\sum (W_{ref} - \mu_{ref})(W_{test} - \mu_{test})}{\sqrt{\sum (W_{ref} - \mu_{ref})^2 \sum (W_{test} - \mu_{test})^2}}
$$

Using sensor fusion across accelerometer and gyroscope channels:

$$
Score(t) = \max(r_{acc}(t), r_{gyr}(t))
$$

Continuous regions where $Score(t) > \text{Threshold}$ (with safety padding) define the active set; surrounding segments are exported under the `Nothing` (Null) class.

### 3. Two-Pass Anti-Drift Kinematics (PCA + ZUPT / ZPUT)

Direct double integration of MEMS accelerometer signals suffers from quadratic drift. To obtain stable kinematic metrics:
- **PCA Alignment:** Each 3-axis sensor stream is locally centered and projected onto its principal axes (`PC1`–`PC3`) for orientation invariance.
- **Pass 1 (Discovery):** Hysteresis peak detection and low-variance rest anchors bound piecewise-linear velocity drift removal to segment each repetition into `TOP` and `BOTTOM` extrema.
- **Pass 2 (Top-to-Top Refinement):** Each repetition is re-integrated locally from start to end with linear drift correction on both velocity (**ZUPT**) and position (**ZPUT**), yielding amplitude, peak/mean concentric velocity, active eccentric/concentric tempo, and `PC2`/`PC3` stability variance.

### 4. Deep Learning Classification (On-Device TFLite)

- **Input & Split:** 4 s sliding windows at 50 Hz (80% overlap, stride 0.8 s, tensor shape `(200, 6)`), split 80/20 per class strictly at the series/recording level to guarantee zero overlap between training and validation windows.
- **Architecture:** In-model `BatchNormalization` on the 6 raw channels (ensuring identical normalization at inference time on Wear OS) → 3 `Conv1D` + `BatchNormalization` + `ReLU` blocks (`32`, `64`, `128` filters with `MaxPooling1D` and `Dropout`) → `GlobalAveragePooling1D` (phase-invariant aggregation, ~46k total parameters) → `Dense(64)` → `Dropout(0.4)` → `Softmax(16)`.
- **Edge Inference:** Deployed as `modele_trackwatch.tflite` on Wear OS using window-averaged probability voting (excluding the `Nothing` class, with a 20% confidence floor).

---

## Repository Structure

```text
Trackwatch/
├── run_server.py                 # FastAPI backend entry point
├── README.md                     # Project overview & research roadmap (English)
├── architecture.md               # Detailed architecture & DB schema (French)
├── GUIDE_LANCEMENT_ET_TODO.md    # Setup, launch guide & backlog (French)
├── android_app/                  # Wear OS application (Kotlin + TensorFlow Lite)
├── frontend/                     # Web application (React 19 + Vite + Tailwind + Recharts)
├── server/
│   ├── requirements.txt          # Python dependencies
│   ├── .env.example              # Optional PostgreSQL DATABASE_URL template
│   └── serveur_pc/
│       ├── api/                  # FastAPI routes, SQLAlchemy models, ZPUT service
│       ├── Data_pipeline/        # DSP preprocessing, STAC trimming, leak-free split, CNN notebook
│       └── Radar_chart/          # Offline PCA & 2-pass ZUPT/ZPUT biomechanical scripts
├── assets/                       # Project logos
└── design/                       # WebApp UI mockups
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

### 3. Frontend Setup and Launch

```bash
cd frontend
npm install
npm run dev
```

The web app runs at `http://localhost:5173`.

### 4. Wear OS Configuration and Installation (Wireless ADB)

1. Find your PC's local IPv4 address (`ipconfig` on Windows) and update `SERVER_IP` in `android_app/app/src/main/java/com/example/trackwatch/presentation/GestionFichiersActivity.kt`.
2. Build the debug APK from Android Studio (`android_app/`).
3. Enable **Developer Options** and **Wireless Debugging** on the watch, then pair and install:

```bash
adb pair 192.168.X.X:PAIRING_PORT
adb connect 192.168.X.X:CONNECT_PORT
adb install android_app/app/build/outputs/apk/debug/app-debug.apk
```

---

## Roadmap

- [x] **Wear OS Sensing & Edge Inference**
  - Dual capture flow: Local mode (raw CSV) and Smart mode (on-device TFLite 1D CNN + weight/rep picker)
  - 50 Hz IMU recording and Wi-Fi HTTP synchronization
- [x] **DSP, Leak-Free ML Pipeline & Biomechanics**
  - 50 Hz resampling, 4th-order Butterworth filtering, and STAC interactive trimming with `Nothing` class generation
  - Series-level stratified 80/20 split, ~46k-param 1D CNN with in-model `BatchNormalization` & `GlobalAveragePooling1D`, and per-series validation histograms
  - PCA projection and 2-pass ZUPT/ZPUT kinematic integration
- [x] **Backend API & WebApp Foundation**
  - FastAPI + SQLAlchemy backend (SQLite / PostgreSQL) with background ZPUT processing and JSON time-series export
  - React `History` dashboard with Focus State velocity curves
- [ ] **Neural Architecture Benchmarking, Auto-Trimming & Calibration**
  - Compare 1D ResNet, TCN, CNN-LSTM/BiGRU, and lightweight Time-Series Transformers on unseen series
  - Train a neural-network-based automatic set trimmer / temporal segmenter on 1 s windows (`data_03_04bis.py`) to detect active exercise boundaries without heuristic thresholds
  - Add IMU data augmentation and probability calibration (L2 / label smoothing)
- [ ] **State-Space Performance Prediction & Optimal Control**
  - Design a Kalman / Extended Kalman Filter estimating latent fitness, fatigue, and readiness from kinematic KPIs
  - Implement a receding-horizon Model Predictive Controller (MPC) for constraint-aware training load prescription
- [ ] **System Unification & Real-Time Edge Counting**
  - Unify Smart CSV ingestion, metadata parsing, and full PCA/ZPUT presets in `api/services.py`
  - Port real-time repetition counting (`findpeaksv1.py`) to Kotlin and complete the remaining frontend views
