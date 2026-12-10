# TrackWatch: AI-Powered Weightlifting Tracker

<div align="center">
  <img src="assets/logo_long.png" alt="TrackWatch Logo" />
</div>

<p align="center">
  <em>Compatibility Note: The wearable application targets Android Wear OS smartwatches (Wear OS 3.0 / API Level 30 and above).</em>
</p>

> **Documentation:** See [`GUIDE_LANCEMENT_ET_TODO.md`](GUIDE_LANCEMENT_ET_TODO.md) for setup, run instructions, and the development roadmap, and [`architecture.md`](architecture.md) for system architecture and data flows.

TrackWatch is an end-to-end weightlifting tracking and biomechanical analysis system powered by the inertial measurement unit (IMU) sensors of an Android Wear OS smartwatch. It combines on-device Deep Learning exercise classification, digital signal processing (DSP), biomechanical kinematics (ZPUT), a FastAPI backend, and a React analytics web application.

## Ecosystem Overview

1. **Wear OS App (`android_app/`)**
   - **Smart Mode (On-device AI):** Captures 6-axis IMU streams into memory, interpolates to 50 Hz, runs a TensorFlow Lite 1D CNN (`modele_trackwatch.tflite`) across 16 exercise classes (including a `Nothing` rest class), and lets the user confirm the exercise, load (kg), and manual reps before saving locally.
   - **Local Mode (Raw Collection):** Manually selects an exercise and logs raw timestamped accelerometer and gyroscope events to CSV for training dataset creation.
   - **Wi-Fi Sync:** Uploads stored CSV files to the local FastAPI backend over HTTP (`POST /api/upload/training` and `POST /api/upload/analyze`).

2. **Python Backend & DSP/ML Pipelines (`server/`)**
   - **REST API (`server/serveur_pc/api/`):** FastAPI + SQLAlchemy server (SQLite by default, PostgreSQL via `DATABASE_URL`). Receives CSV uploads, runs the asynchronous ZPUT biomechanical pipeline (`BackgroundTasks`), stores set KPIs in the database, and exports 50 Hz time-series JSON files for the frontend.
   - **Offline ML Data Pipeline (`server/serveur_pc/Data_pipeline/`):** Resampling and Butterworth filtering (`data_01_02.py`), Disjoint Template Matching / STAC endpoint detection and interactive trimming (`data_02_03.py`, `data_02_03_interactive.py`), sliding-window 3D tensor generation (`data_03_04.py`, `data_03_04bis.py`), peak-detection prototyping (`findpeaksv1.py`), and 1D CNN training (`training_cnn.ipynb`).
   - **Biomechanical Analysis (`server/serveur_pc/Radar_chart/`):** Principal Component Analysis (`data_ACP_converter.py`) and 2-pass anti-drift ZUPT/ZPUT integration (`integration.py`) computing concentric velocity, amplitude, eccentric/concentric tempo, and PC3 stability across 15+ exercises.

3. **Web Application (`frontend/`)**
   - React 19, Vite, Tailwind CSS, and Recharts dashboard with 5 views (`Training`, `History`, `AI Coach`, `Le Labo`, `Profile`).
   - Interactive `History` view with a Focus State dashboard displaying set KPIs and concentric velocity curves fetched from the API.

## Signal Processing and ML Methodology

The raw smartwatch signal is a 6-channel multivariate time series containing 3-axis acceleration and 3-axis angular velocity:

$$
S(t) = [A_x(t), A_y(t), A_z(t), G_x(t), G_y(t), G_z(t)]
$$

### 1. Resampling and Filtering

Android sensor events are event-driven and irregularly spaced. Raw recordings are linearly interpolated to a constant sampling rate of $f_s = 50\text{ Hz}$ and filtered with a 4th-order zero-phase low-pass Butterworth filter ($f_c = 10\text{ Hz}$) to remove high-frequency mechanical noise while preserving human motion.

### 2. Endpoint Detection (Disjoint Template Matching / STAC)

To isolate active repetitions from setup and rest periods, the pipeline computes either sensor L2 magnitudes:

$$
M(t) = \sqrt{X(t)^2 + Y(t)^2 + Z(t)^2}
$$

or axis-wise scores within a local horizon. For each reference window $W_{ref}$, the algorithm scans non-overlapping candidate windows ($W_{test} \cap W_{ref} = \emptyset$) and computes the maximum local Pearson correlation coefficient:

$$
r = \frac{\sum (W_{ref} - \mu_{ref})(W_{test} - \mu_{test})}{\sqrt{\sum (W_{ref} - \mu_{ref})^2 \sum (W_{test} - \mu_{test})^2}}
$$

Using sensor fusion across accelerometer and gyroscope channels:

$$
Score(t) = \max(r_{acc}(t), r_{gyr}(t))
$$

Segments where $Score(t) > \text{Threshold}$ (with safety padding) are retained as the active set, while surrounding segments are exported under the `Nothing` (Null) class.

### 3. Two-Pass Anti-Drift Kinematics (ZUPT / ZPUT)

After projecting IMU axes onto principal components (PCA), kinematics are reconstructed in two passes:
- **Pass 1 (Discovery):** Hysteresis peak detection and low-variance rest anchors bound linear drift correction during integration to identify `TOP` and `BOTTOM` extrema for each repetition.
- **Pass 2 (Top-to-Top Refinement):** Each repetition is locally re-integrated from start to end with linear drift removal on both velocity (ZUPT) and position (ZPUT), yielding amplitude (cm or degrees), peak/mean concentric velocity, active tempo, and PC2/PC3 stability variance.

### 4. Deep Learning Classification

Sliding windows (4 s at 50 Hz, 80% overlap, shape `(200, 6)`) feed a 1D Convolutional Neural Network (2 Conv1D + MaxPooling1D blocks, Dense(128), Dropout(0.5), Softmax output) trained with a `Nothing` class for rest/noise rejection. The trained model is exported to TensorFlow Lite (`modele_trackwatch.tflite`) and executed directly on the smartwatch using window-averaged probability voting with a 20% confidence threshold.

## Repository Structure

```text
Trackwatch/
├── run_server.py                 # FastAPI backend entry point
├── README.md                     # Project overview (English)
├── architecture.md               # Detailed architecture & DB schema (French)
├── GUIDE_LANCEMENT_ET_TODO.md    # Setup, launch guide & roadmap (French)
├── android_app/                  # Wear OS application (Kotlin + TFLite)
├── frontend/                     # Web application (React 19 + Vite + Tailwind + Recharts)
├── server/
│   ├── requirements.txt          # Python dependencies
│   ├── .env.example              # Optional PostgreSQL DATABASE_URL template
│   └── serveur_pc/
│       ├── api/                  # FastAPI routes, SQLAlchemy models, ZPUT service
│       ├── Data_pipeline/        # Offline DSP preprocessing, STAC trimming, tensor builder, CNN notebook
│       └── Radar_chart/          # Offline PCA & 2-pass ZPUT biomechanical scripts
├── assets/                       # Project logos
└── design/                       # WebApp UI mockups
```

## Quick Start

### 1. Clone the Repository

```bash
git clone git@github.com:AdamBo-cs/TrackWatch.git
cd TrackWatch
```

### 2. Backend Setup and Launch

Install Python dependencies and start the FastAPI server from the repository root:

```bash
pip install -r server/requirements.txt
python run_server.py
```

The API listens on `http://0.0.0.0:8000` with Swagger documentation at `http://localhost:8000/docs`.

### 3. Frontend Setup and Launch

```bash
cd frontend
npm install
npm run dev
```

The web app runs at `http://localhost:5173`.

### 4. Wear OS Configuration and Installation (Wireless ADB)

1. Find your PC's local IPv4 address (`ipconfig` on Windows) and set `SERVER_IP` in `android_app/app/src/main/java/com/example/trackwatch/presentation/GestionFichiersActivity.kt`.
2. Build the APK in Android Studio (`android_app/`).
3. Enable **Developer Options** and **Wireless Debugging** on the watch, then pair and install:

```bash
adb pair 192.168.X.X:PAIRING_PORT
adb connect 192.168.X.X:CONNECT_PORT
adb install android_app/app/build/outputs/apk/debug/app-debug.apk
```

## Roadmap

- [x] **Wear OS Data Collection & On-Device Inference**
  - Dual capture flow: Local mode (raw CSV) and Smart mode (TFLite 1D CNN classification + weight/rep picker)
  - 50 Hz IMU recording and Wi-Fi HTTP synchronization to FastAPI
- [x] **Offline DSP, STAC & Biomechanical Pipeline**
  - 50 Hz linear interpolation and 4th-order Butterworth low-pass filtering
  - Disjoint Template Matching (STAC) and interactive PyQtGraph trimming tool with `Nothing` class generation
  - Sliding-window 3D tensor generation and 1D CNN training
  - PCA projection and 2-pass ZUPT/ZPUT kinematic integration
- [x] **Backend API & Initial WebApp**
  - FastAPI upload and query endpoints backed by SQLAlchemy (SQLite / PostgreSQL)
  - Background ZPUT processing and JSON time-series export
  - React History view with interactive Focus State velocity charts
- [ ] **Pipeline Unification & Metadata Parsing**
  - Route `/api/upload/analyze` (Smart CSV format) through the ZPUT service and parse exercise, weight, and reps from filenames
  - Port full PCA and all exercise presets from `Radar_chart/integration.py` into `api/services.py`
- [ ] **WebApp & Watch Polishing**
  - Complete `Training`, `AI Coach`, `Le Labo`, and `Profile` views and configure `VITE_API_URL`
  - Add on-watch server IP configuration UI, haptic feedback, and remove legacy TCP upload code
  - Port real-time repetition counting (`findpeaksv1.py`) to Kotlin
