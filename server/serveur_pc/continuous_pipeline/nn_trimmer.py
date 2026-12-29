"""Inférence du réseau 1D CNN de rognage automatique (Active vs Nothing) pour le pipeline continu."""
import os
import numpy as np
import pandas as pd

_MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "modele_trimmer.pt")
_CACHE = {"loaded": False, "model": None, "cfg": None}
COLONNES_CAPTEURS = ["Acc_X", "Acc_Y", "Acc_Z", "Gyr_X", "Gyr_Y", "Gyr_Z"]


def _build_model():
    import torch.nn as nn

    class TrimmerCNN1D(nn.Module):
        def __init__(self):
            super().__init__()
            self.input_bn = nn.BatchNorm1d(6)
            self.features = nn.Sequential(
                nn.Conv1d(6, 32, kernel_size=7, padding=3),
                nn.BatchNorm1d(32),
                nn.ReLU(),
                nn.MaxPool1d(2),
                nn.Dropout(0.15),

                nn.Conv1d(32, 64, kernel_size=5, padding=2),
                nn.BatchNorm1d(64),
                nn.ReLU(),
                nn.MaxPool1d(2),
                nn.Dropout(0.20),

                nn.Conv1d(64, 64, kernel_size=3, padding=1),
                nn.BatchNorm1d(64),
                nn.ReLU(),
                nn.AdaptiveAvgPool1d(1),
            )
            self.head = nn.Sequential(
                nn.Flatten(),
                nn.Linear(64, 32),
                nn.ReLU(),
                nn.Dropout(0.30),
                nn.Linear(32, 1),
            )

        def forward(self, x):
            x = self.input_bn(x)
            x = self.features(x)
            return self.head(x).squeeze(-1)

    return TrimmerCNN1D()


def _load_cached():
    if _CACHE["loaded"]:
        return _CACHE["model"], _CACHE["cfg"]
    _CACHE["loaded"] = True
    if not os.path.exists(_MODEL_PATH):
        return None, None
    try:
        import torch
        ckpt = torch.load(_MODEL_PATH, map_location="cpu", weights_only=True)
        model = _build_model()
        model.load_state_dict(ckpt["state_dict"])
        model.eval()
        _CACHE["model"] = model
        _CACHE["cfg"] = ckpt
        return model, ckpt
    except Exception as e:
        print(f"[NN_TRIMMER] Impossible de charger {_MODEL_PATH} : {e}")
        return None, None


def trimming_nn(df: pd.DataFrame, score: np.ndarray):
    """Rogne automatiquement une série 50 Hz via TrimmerCNN1D. Retourne None si indisponible."""
    model, cfg = _load_cached()
    if model is None or cfg is None:
        return None

    win_pts = int(cfg.get("window_pts", 50))
    step_pts = int(cfg.get("step_pts", 10))
    fs = float(cfg.get("fs", 50.0))
    smooth_win = int(cfg.get("smooth_win", 9))
    thr = float(cfg.get("threshold", 0.45))
    max_gap_s = float(cfg.get("max_gap_s", 4.5))
    marge_s = float(cfg.get("marge_s", 0.6))

    donnees = df[COLONNES_CAPTEURS].values.astype(np.float32)
    n = len(donnees)
    if n < win_pts:
        return None

    fenetres = []
    centres_idx = []
    for d in range(0, n - win_pts + 1, step_pts):
        fenetres.append(donnees[d : d + win_pts, :])
        centres_idx.append(d + win_pts // 2)

    import torch
    X = np.transpose(np.asarray(fenetres, dtype=np.float32), (0, 2, 1))
    with torch.no_grad():
        probs = torch.sigmoid(model(torch.from_numpy(X))).numpy()

    p_smooth = pd.Series(probs).rolling(smooth_win, center=True, min_periods=1).median().values
    actifs = np.where(p_smooth >= thr)[0]
    if len(actifs) == 0:
        return df.copy().reset_index(drop=True), score.copy(), 0, n - 1, thr

    step_s = step_pts / fs
    max_gap_idx = max(1, int(round(max_gap_s / step_s)))
    blocs = []
    b0 = b1 = int(actifs[0])
    for idx in actifs[1:]:
        ii = int(idx)
        if ii - b1 <= max_gap_idx:
            b1 = ii
        else:
            blocs.append((b0, b1))
            b0 = b1 = ii
    blocs.append((b0, b1))

    best_b0, best_b1 = max(blocs, key=lambda b: float(np.sum(p_smooth[b[0] : b[1] + 1])))
    marge_pts = int(round(marge_s * fs))
    debut = max(0, centres_idx[best_b0] - marge_pts)
    fin = min(n - 1, centres_idx[best_b1] + marge_pts)
    return df.iloc[debut : fin + 1].copy().reset_index(drop=True), score[debut : fin + 1].copy(), debut, fin, thr
