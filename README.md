# TrackWatch

<div align="center">
  <img src="assets/logo_long.png" alt="TrackWatch Logo" />
</div>

<p align="center">
  <strong>End-to-End Wearable Sensing, On-Device Deep Learning, and Biomechanical Analytics for Strength Training</strong><br />
  <em>Kotlin (Wear OS 3.0+ / API 30+) &middot; TensorFlow Lite &middot; Python (FastAPI, SciPy, scikit-learn, Keras, SQLAlchemy) &middot; React 19 &middot; Recharts</em>
</p>

> **Additional Documentation:**
> - [`architecture.md`](architecture.md) — detailed system diagrams, API contracts, and database schema (French)
> - [`GUIDE_LANCEMENT_ET_TODO.md`](GUIDE_LANCEMENT_ET_TODO.md) — local setup instructions and engineering backlog (French)
> - [`server/serveur_pc/continuous_pipeline/README.md`](server/serveur_pc/continuous_pipeline/README.md) — continuous post-session CLI reference (French)

---

## Table of Contents

1. [Project Overview](#project-overview)
2. [System Architecture](#system-architecture)
3. [Mathematical & Algorithmic Methodology](#mathematical--algorithmic-methodology)
4. [Worked Example: Untrimmed Bench Press](#worked-example-untrimmed-bench-press)
5. [Results & Diagnostic Visualizations](#results--diagnostic-visualizations)
6. [Repository Structure](#repository-structure)
7. [Quick Start](#quick-start)
8. [Research Direction & Roadmap](#research-direction--roadmap)

---

## Project Overview

TrackWatch is a full-stack embedded ML and biomechanics system that automatically identifies weightlifting exercises, reconstructs bar and limb kinematics from raw smartwatch IMU data, and lays the foundation for closed-loop training optimization via state-space modeling and optimal control.

Every layer of the stack is built end to end: 50 Hz wearable acquisition, on-wrist TFLite inference, digital signal processing, anti-drift double integration, FastAPI persistence, and interactive kinematic visualization.

### What Is Implemented Today

| Layer | Module | Key Capabilities |
| :--- | :--- | :--- |
| **Wear OS App** | `android_app/` | Three capture modes: **Local** (raw CSV), **Smart** (on-device 16-class TFLite 1D CNN + load/rep picker), and **Continuous** (`ForegroundService` + `WakeLock`, 8 s pre-roll buffer, energy/NN hysteresis, optional heart rate `SensorType=21`, beep/vibration + quick exercise/weight confirmation screen with remembered weights, automatic `WorkManager` HTTPS sync). |
| **Continuous Biomechanics** | `server/serveur_pc/continuous_pipeline/` | Post-session kinematics engine for raw untrimmed sets: 1D CNN automatic trimmer (`TrimmerCNN1D`, IoU `0.915` / Recall `0.982` on unseen sets) with tuned heuristic fallback, shock-robust PCA, anchor-free Pass 1 + adaptive hysteresis, gravity-orientation anchor selection, conservative cycle QC, exact Pass 2 ZUPT/ZPUT, weight/tonnage parsing, JSON + 4-panel PNG reports. |
| **ML & DSP Pipeline** | `server/serveur_pc/Data_pipeline/` | 50 Hz resampling, 4th-order Butterworth low-pass filtering ($f_c = 10\text{ Hz}$), STAC endpoint detection + PyQtGraph editor, stratified 80/20 **series-level** split (`data_03_04.py`), and 1D CNN training with per-series validation histograms (`training_cnn.ipynb`). |
| **Offline Kinematics** | `server/serveur_pc/Radar_chart/` | Legacy offline research workflow applying PCA at step 3 (`data_ACP_converter.py`) to feed the 15-exercise presets in `integration.py`. |
| **Backend & WebApp** | `server/serveur_pc/api/` & `frontend/` | FastAPI + SQLAlchemy API (`X-API-Key` upload auth, `/api/health`, ngrok HTTPS tunnel ready) serving the built 5-tab React 19 + Recharts WebApp directly (Training with 3-view interactive muscle fatigue map, session-grouped History with multi-set ZPUT overlays, AI Coach, Le Labo, Profile). |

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

### Continuous Capture State Machine (On-Watch)

To record a full 1-hour workout without draining battery or losing the start of a set, `ContinuousSessionService` decouples lightweight motion detection from neural inference:

- **Pre-Roll Ring Buffer:** Continuously holds the last `8 s` of raw IMU samples in memory.
- **`IDLE -> RECORDING` Trigger:** Fires when rolling `1 s` motion energy stays `>= 1.6` for `1 s` (2 consecutive `500 ms` ticks), flushing the 8 s pre-roll into a new CSV file.
- **On-Demand Inference:** Runs TFLite at `1 Hz` **only** while `RECORDING`.
- **`RECORDING -> IDLE` Stop Hysteresis:** Ends the set when `energy < 0.6` for `10 s`, or mean `p(Nothing) >= 0.80` over the last 10 inferences, or the `120 s` safety cap is reached. Segments `< 6 s` or classified strictly as `Nothing` are discarded.

---

## Mathematical & Algorithmic Methodology

The raw smartwatch stream is a 6-channel multivariate time series (plus optional heart rate in Continuous Mode):

$$
S(t) = \bigl[A_x(t),\, A_y(t),\, A_z(t),\, G_x(t),\, G_y(t),\, G_z(t)\bigr]
$$

where $\mathbf{A}(t) \in \mathbb{R}^3$ is linear acceleration ($\text{m/s}^2$) and $\mathbf{G}(t) \in \mathbb{R}^3$ is angular velocity ($\text{rad/s}$).

---

### 1. Resampling and Low-Pass Filtering

Android sensor callbacks are event-driven and irregularly spaced. Each channel is linearly interpolated onto a uniform grid with sampling frequency $f_s = 50\text{ Hz}$ ($\Delta t = 0.02\text{ s}$) and passed through a 4th-order zero-phase Butterworth low-pass filter ($f_c = 10\text{ Hz}$) to remove high-frequency mechanical vibrations while preserving human lifting dynamics.

> **Deployment Alignment Note:** `data_01_02.py` applies the 10 Hz Butterworth filter before exporting `03_donnees_trimmed/` (verified at 0.43% signal energy above 12 Hz on a sample squat). On Wear OS, `SignalProcessor.kt` has `applyFiltFilt` commented out and `ContinuousClassifier.kt` defaults `APPLY_BUTTERWORTH_FILTER = false` to match the older deployed `modele_trackwatch.tflite`. Re-enable watch-side filtering whenever exporting a new TFLite model from the filtered dataset.

---

### 2. STAC Endpoint Detection (Offline ML Dataset Preparation)

To isolate active sets when building the ML dataset (`Data_pipeline/`), Disjoint Template Matching compares each reference window $W_{\text{ref}}$ against non-overlapping candidate windows ($W_{\text{test}} \cap W_{\text{ref}} = \emptyset$) via Pearson correlation:

$$
r = \frac{\sum (W_{\text{ref}} - \mu_{\text{ref}})(W_{\text{test}} - \mu_{\text{test}})}{\sqrt{\sum (W_{\text{ref}} - \mu_{\text{ref}})^2 \sum (W_{\text{test}} - \mu_{\text{test}})^2}}, \qquad \mathrm{Score}_{\text{STAC}}(t) = \max\!\bigl(r_{\text{acc}}(t),\, r_{\text{gyr}}(t)\bigr)
$$

Contiguous regions where $\mathrm{Score}_{\text{STAC}}(t)$ exceeds the threshold define the active set; surrounding setup and rest segments are exported under the `Nothing` class.

---

### 3. Continuous Mode Kinematics Engine (`continuous_pipeline/`)

Direct double integration of MEMS IMU signals suffers from quadratic drift ($O(t^2)$). Moreover, untrimmed recordings contain setup movements, intra-set pauses, near-failure sticking points, and post-set rack slams. The engine resolves this in seven structured stages:

#### Stage A — Exercise-Weighted 3D Stillness Score

Over a centered $0.25\text{ s}$ rolling window, the pipeline computes a non-negative motion score using accelerometer norm variance, deviation from gravity ($g = 9.81\text{ m/s}^2$), and mean angular speed, weighted by the exercise profile (`poids_acc`, `poids_gyr` in `continuous_config.py`):

$$
\mathrm{score}(t) = 2 \left[ w_{\text{acc}} \left( \frac{\mathrm{Var}(\|\mathbf{A}\|)}{0.2} + \frac{\overline{\bigl|\|\mathbf{A}\| - g\bigr|}}{0.5} \right) + w_{\text{gyr}} \frac{\overline{\|\mathbf{G}\|}}{0.3} \right]
$$

Values near $0$ indicate a stationary wrist; $\mathrm{score}(t) \le 2.5$ is treated as stationary.

#### Stage B — Automatic Trimming (1D CNN Primary + Adaptive Heuristic Fallback)

By default, `nn_trimmer.py` runs a compact PyTorch 1D CNN (**`TrimmerCNN1D`**, 26,477 parameters, trained via `Data_pipeline/data_03_04bis.py` + `train_trimmer.py` on 1 s sliding windows at 0.2 s stride, strictly split at the series level) to predict $p(\text{Active} \mid t)$ across the recording, smooths with a rolling median, merges pauses $\le 4.5\text{ s}$, and keeps the highest-probability-mass block with a $0.6\text{ s}$ margin. On 41 unseen validation series, it achieves **IoU = 0.915 (median 0.940)**, **Recall = 0.982**, and **Precision = 0.933** (vs. **IoU = 0.773** for the tuned energy heuristic).

If `modele_trimmer.pt` is unavailable, the pipeline falls back transparently to `trimming_grossier`, which computes a $2.0\text{ s}$ rolling median $\tilde{s}(t)$ of $\mathrm{score}(t)$ and applies:

$$
\tau_{\text{trim}} = \max\!\Bigl(2.5,\; 0.35 \cdot P_{65}\bigl(\{\tilde{s}(t) \mid \tilde{s}(t) > 2.5\}\bigr)\Bigr)
$$

merging intra-set pauses $\le 5.0\text{ s}$ and keeping the longest block with a $0.8\text{ s}$ margin on each side.

#### Stage C — Shock-Robust PCA Alignment

To achieve watch-orientation invariance without letting violent rack impacts rotate the principal axis, 3-component PCA is fitted separately on $\mathbf{A}$ and $\mathbf{G}$ using only samples below the 95th percentile of motion score:

$$
\mathcal{M} = \bigl\{t \mid \mathrm{score}(t) \le P_{95}(\mathrm{score})\bigr\}
$$

All trimmed samples are then centered by the mean over $\mathcal{M}$ and projected onto `PC1`–`PC3`. Translation lifts (e.g. Squat, Bench Press) use `Acc_PC1`; rotational lifts (e.g. Bicep Curl, Lateral Raise, Pec Fly) use `Gyr_PC1`.

#### Stage D — Anchor-Free Pass 1 Discovery & Adaptive Hysteresis

Let $x(t)$ be the median-centered primary `PC1` signal. Pass 1 integrates $x(t)$ and applies a zero-phase $0.2\text{ Hz}$ high-pass Butterworth filter $\mathcal{H}_{0.2}$ to suppress drift without needing prior rest anchors:

$$
v_{P1}(t) = \begin{cases}
\mathcal{H}_{0.2}\!\left(\int_0^t x(\tau)\,d\tau\right) & \text{if sensor} = \text{Acc} \\
\mathcal{H}_{0.2}\bigl(x(t)\bigr) & \text{if sensor} = \text{Gyr}
\end{cases},
\qquad
p_{P1}(t) = \mathcal{H}_{0.2}\!\left(\int_0^t v_{P1}(\tau)\,d\tau\right)
$$

Candidate `TOP` and `BOTTOM` extrema are extracted in two hysteresis passes:

1. An initial pass with exercise floor $\Delta_{\min}$ (`seuil_amp`) estimates typical peak-to-peak excursions $\Delta p_k = |p_{P1}(e_{k+1}) - p_{P1}(e_k)|$.
2. A second pass uses an **adaptive hysteresis threshold**:

$$
\Delta_{\text{adapt}} = \max\!\bigl(\Delta_{\min},\; 0.35 \cdot P_{65}(\Delta p)\bigr)
$$

This prevents micro-hesitations or near-failure sticking points from creating spurious mid-rep extrema while preserving full slow repetitions.

#### Stage E — Rest-Anchor Snapping, Gravity-Orientation Selection & Boundary Tightening

1. **Snapping:** Each extremum index $e_k$ is snapped to the calmest instant within $\pm 0.2\text{ s}$: $e_k^* = \arg\min_{|t - e_k| \le 0.2\text{ s}} \mathrm{score}(t)$.
2. **Anchor Type Selection (`TOP` vs. `BOTTOM`):** Because PCA eigenvectors have arbitrary sign, the pipeline compares the mean gravity vector at the start of the set $\bar{\mathbf{g}}_{\text{start}}$ (first $0.3\text{ s}$) against the gravity vector at `TOP` and `BOTTOM` extrema:

   $$
   \theta(\mathbf{u}, \mathbf{v}) = \arccos\!\left(\frac{\mathbf{u} \cdot \mathbf{v}}{\|\mathbf{u}\|\,\|\mathbf{v}\|}\right)
   $$

   If $|\theta_{\text{TOP}} - \theta_{\text{BOTTOM}}| > 20^\circ$ (rotational lifts), the extremum matching the starting wrist orientation is selected as the rep boundary. Otherwise (translation lifts where wrist angle barely changes), the extremum type with the lower median $\mathrm{score}(t)$ is chosen.
3. **Plateau Tightening:** For each alternating triplet $(t_{\text{start}}, t_{\text{mid}}, t_{\text{end}})$, `start` advances and `end` retreats through flat rest plateaus where both $\mathrm{score}(t) \le 2.5$ and $|v_{P1}(t)| \le 0.12\,v_{\text{peak}}$, ensuring pauses do not dilute rep tempo or velocity.

#### Stage F — Exact Pass 2 Integration (ZUPT / ZPUT)

For each candidate cycle $[t_0, t_1]$, integration is performed **locally without any high-pass filter**, enforcing zero velocity (**ZUPT**) and zero net displacement (**ZPUT**) at both stationary endpoints via linear drift removal:

$$
v_{\text{clean}}(t) = v_{\text{raw}}(t) - \left[ v_{\text{raw}}(t_0) + \frac{t - t_0}{t_1 - t_0}\bigl(v_{\text{raw}}(t_1) - v_{\text{raw}}(t_0)\bigr) \right]
$$

$$
p_{\text{clean}}(t) = p_{\text{raw}}(t) - \left[ p_{\text{raw}}(t_0) + \frac{t - t_0}{t_1 - t_0}\bigl(p_{\text{raw}}(t_1) - p_{\text{raw}}(t_0)\bigr) \right]
$$

From $(v_{\text{clean}}, p_{\text{clean}})$ on the exact raw timestamps, the engine extracts range of motion (`cm` or `deg`), mean and peak concentric velocity (`m/s` or `rad/s`), eccentric/concentric tempo (`s`), lateral stability ($\mathrm{Var}(\text{PC3})$), and intra-set velocity loss:

$$
\mathrm{VL} = \frac{v_{\text{first}} - v_{\text{last}}}{v_{\text{first}}} \times 100\%
$$

#### Stage G — Conservative Cycle Quality Control

Each candidate cycle is checked against the set median to filter out unrack/rack artifacts without discarding slow or fatigued repetitions:

| Criterion | Rejection Condition | Purpose |
| :--- | :--- | :--- |
| **Duration ratio** | $T_k < 0.35\,\tilde{T}$ or $T_k > 2.50\,\tilde{T}$ | Rejects micro-twitches or multi-rep stalls |
| **Amplitude ratio** | $A_k < 0.30\,\tilde{A}$ or $A_k > 3.00\,\tilde{A}$ | Rejects tiny bumps or violent rack slams |
| **Gravity tilt** | $\theta(\bar{\mathbf{g}}_{t_0}, \bar{\mathbf{g}}_{t_1}) > 40^\circ$ (edge) or $> 60^\circ$ (internal) | Rejects wrist rotation when racking/unracking |
| **Shape correlation** | $\rho_k < 0.0$ (hard) or $\rho_k < 0.40$ + secondary anomaly (soft) | Computed on a **temporary 50-pt resample** vs. the median cycle; real rep duration is untouched |

Cycles with $0.0 \le \rho_k < 0.40$ and no secondary anomaly are **kept** and flagged with `warnings: ["forme_variable"]`.

---

### 4. Leak-Free 1D CNN Classification (`Data_pipeline/`)

- **Windowing & Split:** 4 s sliding windows at 50 Hz (`(200, 6)`, 0.8 s stride / 80% overlap). `data_03_04.py` applies a stratified 80/20 split **strictly at the recording/series level** (grouping timestamped segments so `Nothing_*_1`/`*_2` never split), guaranteeing zero overlap between training and the **67 unseen validation series** (`1,601` windows across 16 classes).
- **Saved Baseline (`training_cnn.ipynb`):** `Conv1D(64, k=3)` -> `MaxPooling1D(2)` -> `Conv1D(128, k=3)` -> `MaxPooling1D(2)` -> `Flatten` -> `Dense(128)` -> `Dropout(0.5)` -> `Softmax(16)` (25 epochs, Adam).
- **Per-Series Validation Histograms:** Each unseen validation series is plotted with a **green band** (ground-truth class), **blue bars** (% and count of windows predicting each class via `argmax`), and **orange bars** (mean softmax probability across all windows).

---

## Worked Example: Untrimmed Bench Press

To illustrate how all seven stages operate together, consider the raw untrimmed recording `Benchpress_20260801_114610.csv` (`30.78 s`, 10 real reps followed by bar racking):

1. **Resampling & Filtering:** Raw irregular Wear OS timestamps are interpolated to 50 Hz (`1,540` samples) and low-pass filtered at 10 Hz.
2. **Stillness Scoring (`w_acc = 0.85, w_gyr = 0.15`):** Produces `score(t)`—low during setup (`0–6.5 s`), periodic peaks during the 10 reps, and a massive spike (`> 160`) at `28–29 s` when slamming the bar back onto the rack.
3. **Adaptive Trimming:** The rolling median derives $\tau_{\text{trim}} = 7.31$, cutting out the initial `6.54 s` of setup and retaining `[6.54 s, 30.78 s]`.
4. **Shock-Robust PCA:** Samples with `score > P95` (the rack slam) are excluded from the PCA fit so `Acc_PC1` stays locked onto the vertical press axis.
5. **Pass 1, Snapping & Tightening:** High-pass integration + adaptive hysteresis + $\pm 0.2\text{ s}$ snapping detects **11 candidate cycles** anchored at `TOP` (arms extended):
   - Cycle `#1` starts cleanly at `7.68 s` and ends at `9.58 s` (`1.90 s`, gravity tilt `19.6°`).
   - Cycle `#11` spans `27.56 s – 30.18 s` (the bar-racking motion).
6. **Pass 2 ZUPT/ZPUT & Quality Control:**
   - **Cycles `#1` to `#10` (Valid):** Reconstructed without high-pass distortion -> mean ROM `23.9 cm`, mean concentric velocity `0.189 m/s`, peak velocity `0.503 m/s`.
   - **Cycle `#11` (Rejected):** Amplitude jumps to `80.1 cm` ($> 3.0 \times \tilde{A}$) and wrist gravity vector tilts by `65.0°` ($> 40^\circ$ edge limit) -> automatically rejected with `["amplitude_atypique", "angle_gravite_eleve"]`.

<div align="center">
  <img src="assets/docs/benchpress_continuous_diag.png" alt="Bench Press 4-panel continuous diagnostic" width="90%" />
</div>

*Reading the 4 panels: **(1)** Shock-robust `PC1` after adaptive trimming; **(2)** Weighted 3D `score_mouvement`, stillness threshold (green dashed), `v=0` anchors (green dots), and mid-rep extrema (grey crosses); **(3)** Pass 1 high-pass position (light blue) vs. exact Pass 2 ZPUT position (orange = valid, grey = rejected rack slam); **(4)** Temporary 50-point cycle shapes vs. median cycle (black = median, blue = valid, red dashed = rejected).*

---

## Results & Diagnostic Visualizations

### Continuous Pipeline Validation (8 Raw Untrimmed Recordings)

All metrics below were generated directly from raw, untrimmed recordings in `01_donnees_brutes_training/` with zero manual intervention:

| Exercise | Sensor | Raw Dur. (s) | Adaptive Trim (s) | Valid / Total | Avg ROM | Avg Conc. Vel. | Vel. Loss | Rejected Cycles (Reasons) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Squat** | `Acc` | 46.90 | 14.84 – 46.90 | **10 / 10** | 149.7 cm | 1.200 m/s | -73.6% | None |
| **Benchpress** | `Acc` | 30.78 | 6.54 – 30.78 | **10 / 11** | 23.9 cm | 0.189 m/s | -7.5% | #11 (`amplitude_atypique`, `angle_gravite_eleve`) |
| **Barbellrow** | `Acc` | 24.92 | 0.00 – 24.92 | **10 / 10** | 86.6 cm | 0.845 m/s | +39.0% | None |
| **Latpulldown** | `Acc` | 34.48 | 0.00 – 28.04 | **7 / 7** | 79.6 cm | 0.517 m/s | +21.7% | None (post-set slam trimmed) |
| **Curlbiceps** | `Gyr` | 41.52 | 0.04 – 41.52 | **10 / 10** | 148.7 deg | 1.569 rad/s | -23.9% | None |
| **Lateralraise** | `Gyr` | 30.42 | 0.00 – 30.42 | **10 / 10** | 122.8 deg | 2.631 rad/s | +18.5% | None |
| **Pecfly** | `Gyr` | 37.28 | 0.00 – 28.98 | **9 / 9** | 92.3 deg | 1.714 rad/s | +30.5% | None |
| **Overheadtriceps** | `Gyr` | 30.22 | 0.00 – 30.22 | **8 / 11** | 61.1 deg | 1.220 rad/s | -18.5% | #1 & #11 (`angle_gravite_eleve`), #9 (`forme_inversee`) |

> *Note:* Negative velocity-loss values indicate faster final reps than the opening rep ($\mathrm{VL} = (v_{\text{first}} - v_{\text{last}}) / v_{\text{first}}$). On an additional fatigued bicep-curl test (`Curlbiceps_20260729_132928_trimmed.csv`) containing near-failure sticking points, adaptive Pass 1 hysteresis + gravity-orientation anchoring recovered **`10 / 10`** complete reps (`159.4 deg`, `1.511 rad/s`, `VL = +14.0%`).

### Additional Diagnostic Plots

| Lat Pulldown — Untrimmed (7/7 valid, post-set slam trimmed) | Squat — Untrimmed (10/10 valid, 14.8 s setup trimmed) |
| :---: | :---: |
| ![Lat Pulldown continuous diagnostic](assets/docs/latpulldown_continuous_diag.png) | ![Squat continuous diagnostic](assets/docs/squat_continuous_diag.png) |

<div align="center">
  <strong>Bicep Curl — Untrimmed (<code>Gyr_PC1</code>, 10/10 valid)</strong><br /><br />
  <img src="assets/docs/curlbiceps_continuous_diag.png" alt="Curl Biceps continuous diagnostic" width="85%" />
</div>

### Leak-Free 1D CNN Validation Summary

From the saved execution of [`training_cnn.ipynb`](server/serveur_pc/Data_pipeline/training_cnn.ipynb) on **67 completely unseen validation series** (`1,601` sliding windows, 16 classes):

| Metric | Value |
| :--- | :---: |
| **Window-level validation loss** | `0.6465` |
| **Window-level validation accuracy** | `94.13%` |
| **Series-level accuracy (mean softmax probability)** | `64 / 67 (95.52%)` |
| **Series-level accuracy (majority vote)** | `65 / 67 (97.01%)` |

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
│       ├── Data_pipeline/            # ML training pipeline (no PCA): STAC, leak-free split, CNN notebook
│       │   ├── 01_donnees_brutes_training/
│       │   ├── 01bis_donnees_brutes_smart/
│       │   ├── 02_donnees_traitees/
│       │   ├── 03_donnees_trimmed/
│       │   ├── 04_donnees_tensor_devinexo/
│       │   └── 04bis_donnees_tensor_rognage/
│       ├── Radar_chart/              # Legacy offline biomechanics (PCA at step 3)
│       └── continuous_pipeline/      # Post-session continuous engine (trim, robust PCA, QC, ZUPT/ZPUT)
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

### 2. Launch the Backend API

```bash
pip install -r server/requirements.txt
python run_server.py
```

The API runs on `http://0.0.0.0:8000` with interactive Swagger docs at `http://localhost:8000/docs`.

### 3. Run the Continuous Post-Session Pipeline (CLI)

From `server/serveur_pc/continuous_pipeline/`:

```bash
# Process all uploaded CSVs in 01_continuous_raw/
python run_continuous_batch.py

# Process a single raw file and generate its 4-panel diagnostic PNG
python run_continuous_batch.py --input ../Data_pipeline/01_donnees_brutes_training/Benchpress_20260801_114610.csv --plot
```

### 4. Launch the Frontend Dashboard

```bash
cd frontend
npm install
npm run dev
```

The web app runs at `http://localhost:5173`.

### 5. Configure & Install on Wear OS (Wireless ADB)

1. Find your PC's local IPv4 address (`ipconfig` on Windows) and update `SERVER_IP` in:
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

## Research Direction & Roadmap

### Completed Milestones

- [x] **Wear OS Sensing & Edge Inference:** Local CSV capture, Smart mode (16-class TFLite 1D CNN + load/rep picker), and Wi-Fi sync.
- [x] **Continuous Full-Session Mode & Neural Auto-Trimming:** `ForegroundService` (`health` + `WakeLock`), 8 s pre-roll buffer, energy/NN hysteresis, optional heart rate (`SensorType=21`), beep/vibration + quick exercise/weight confirmation screen, `WorkManager` HTTPS sync (`X-API-Key`), `TrimmerCNN1D` (IoU `0.915` / Recall `0.982` on 41 unseen series), and the 7-stage ZUPT/ZPUT engine.
- [x] **Leak-Free ML Pipeline:** 50 Hz resampling, Butterworth filtering, STAC interactive trimming, series-level stratified 80/20 splits (67 unseen classification series, 41 unseen trimming series), and per-series validation histograms.
- [x] **Backend API & Full 5-Tab WebApp:** FastAPI + SQLAlchemy backend (SQLite / PostgreSQL, `/api/health`, `X-API-Key`, ngrok HTTPS tunnel) serving the built React 19 + Recharts WebApp directly (`Training` with 3-view muscle fatigue map, session-grouped `History` with multi-set ZPUT overlays, `AI Coach`, `Le Labo`, `Profile`).

### Upcoming Research & Engineering Goals

- [ ] **Neural Architecture Benchmarking & Calibration**
  - Benchmark compact `BatchNormalization` + `GlobalAveragePooling1D` CNNs (~46k params), **1D ResNet / InceptionTime**, **TCN**, **CNN-LSTM / BiGRU**, and lightweight **Time-Series Transformers** on the leak-free series split (comparing `val_loss`, series F1, calibration, and TFLite latency).
  - Add IMU data augmentation, probability calibration (class weights, L2 decay, label smoothing), and re-align `APPLY_BUTTERWORTH_FILTER` on Wear OS with newly exported filtered TFLite models.
- [ ] **State-Space Performance Forecasting & Optimal Control (Kalman Filter + MPC)**
  - **Kalman / Extended Kalman Filter:** Track latent athlete fitness, acute/chronic fatigue, and neuromuscular readiness with uncertainty estimates by fusing session KPIs (concentric velocity, velocity loss, ROM, `PC3` stability, volume load).
  - **Model Predictive Control (MPC):** Use the filtered state-space dynamics inside a receding-horizon controller to prescribe optimal intensity, volume, and recovery while enforcing hard fatigue and velocity-loss constraints.
- [ ] **System Unification, On-Device Verification & Real-Time Edge Counting**
  - Compile and field-test the `continuous/` and `sync/` Android modules across a full 1-hour workout (battery, memory, heart rate, weight confirmation, auto-sync).
  - Unify Smart CSV and continuous JSON ingestion in `api/services.py` and the SQLAlchemy database.
  - Port real-time repetition counting (`findpeaksv1.py`) to Kotlin.
