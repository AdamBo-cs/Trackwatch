"""Entraînement et évaluation du réseau 1D CNN de rognage automatique (Active vs Nothing).

Entrée : tenseurs générés par data_03_04bis.py dans 04bis_donnees_tensor_rognage/.
Sortie : poids PyTorch sauvegardés dans continuous_pipeline/modele_trimmer.pt
         + comparaison directe (IoU, Recall, Clipping) face à trimming_grossier sur les 41 séries inédites.
"""
import json
import os
import sys
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_PC_DIR = os.path.dirname(SCRIPT_DIR)
DATA_DIR = os.path.join(SCRIPT_DIR, "04bis_donnees_tensor_rognage")
DIR_02 = os.path.join(SCRIPT_DIR, "02_donnees_traitees")
OUT_MODEL = os.path.join(SERVER_PC_DIR, "continuous_pipeline", "modele_trimmer.pt")

sys.path.insert(0, SERVER_PC_DIR)
from continuous_pipeline.continuous_config import PARAMETRES_CONTINU, resoudre_exercice, FREQUENCE_CIBLE
from continuous_pipeline.continuous_zupt import calculer_score_mouvement, trimming_grossier


class TrimmerCNN1D(nn.Module):
    """CNN 1D compact (~27k paramètres) avec BatchNorm d'entrée intégrée pour (B, 6, 50)."""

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
        # x : (B, 6, 50)
        x = self.input_bn(x)
        x = self.features(x)
        return self.head(x).squeeze(-1)


def probs_to_bounds(probs: np.ndarray, centers_s: np.ndarray, duration_s: float,
                    smooth_win: int = 9, thr: float = 0.50, max_gap_s: float = 4.5, marge_s: float = 0.6):
    """Convertit la courbe de probabilités p(Active | t) en bornes [t_start, t_end] propres."""
    p_smooth = pd.Series(probs).rolling(smooth_win, center=True, min_periods=1).median().values
    actifs = np.where(p_smooth >= thr)[0]
    if len(actifs) == 0:
        return 0.0, duration_s

    step_s = float(np.median(np.diff(centers_s))) if len(centers_s) > 1 else 0.2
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

    # Sélection du bloc portant la plus forte masse de probabilité Active
    best_b0, best_b1 = max(blocs, key=lambda b: float(np.sum(p_smooth[b[0] : b[1] + 1])))
    t_start = max(0.0, float(centers_s[best_b0]) - marge_s)
    t_end = min(duration_s, float(centers_s[best_b1]) + marge_s)
    return t_start, t_end


def compute_metrics(gt_s, gt_e, pr_s, pr_e):
    inter = max(0.0, min(gt_e, pr_e) - max(gt_s, pr_s))
    union = max(1e-6, max(gt_e, pr_e) - min(gt_s, pr_s))
    iou = inter / union
    recall = inter / max(1e-6, gt_e - gt_s)
    prec = inter / max(1e-6, pr_e - pr_s)
    clip_s = max(0.0, pr_s - gt_s)
    clip_e = max(0.0, gt_e - pr_e)
    exc_s = max(0.0, gt_s - pr_s)
    exc_e = max(0.0, pr_e - gt_e)
    return iou, recall, prec, clip_s, clip_e, exc_s, exc_e


def main():
    torch.manual_seed(42)
    np.random.seed(42)

    X_train = np.load(os.path.join(DATA_DIR, "X_train.npy"))
    Y_train = np.load(os.path.join(DATA_DIR, "Y_train.npy"))
    X_val = np.load(os.path.join(DATA_DIR, "X_val.npy"))
    Y_val = np.load(os.path.join(DATA_DIR, "Y_val.npy"))
    val_ids = np.load(os.path.join(DATA_DIR, "val_series_ids.npy"))
    val_centers = np.load(os.path.join(DATA_DIR, "val_centers_s.npy"))
    with open(os.path.join(DATA_DIR, "val_series_meta.json"), "r", encoding="utf-8") as f:
        val_meta = json.load(f)

    # PyTorch Conv1d attend (N, C, L) = (N, 6, 50)
    X_tr_t = torch.from_numpy(np.transpose(X_train, (0, 2, 1))).float()
    Y_tr_t = torch.from_numpy(Y_train).float()
    X_va_t = torch.from_numpy(np.transpose(X_val, (0, 2, 1))).float()
    Y_va_t = torch.from_numpy(Y_val).float()

    train_loader = DataLoader(TensorDataset(X_tr_t, Y_tr_t), batch_size=128, shuffle=True)

    model = TrimmerCNN1D()
    n_params = sum(p.numel() for p in model.parameters())
    print(f"Modèle TrimmerCNN1D : {n_params:,} paramètres")

    # Pondération pour équilibrer Active (~76%) vs Nothing (~24%)
    n_pos = float(Y_train.sum())
    n_neg = float(len(Y_train) - n_pos)
    pos_weight = torch.tensor([n_neg / max(1.0, n_pos)], dtype=torch.float32)

    criterion = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    optimizer = torch.optim.AdamW(model.parameters(), lr=1.5e-3, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode="min", factor=0.5, patience=3)

    best_val_loss = float("inf")
    best_state = None
    epochs = 22
    patience_es = 6
    no_improve = 0

    for ep in range(1, epochs + 1):
        model.train()
        tr_loss = 0.0
        for xb, yb in train_loader:
            optimizer.zero_grad()
            logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()
            tr_loss += loss.item() * len(xb)
        tr_loss /= len(X_tr_t)

        model.eval()
        with torch.no_grad():
            val_logits = model(X_va_t)
            val_loss = float(criterion(val_logits, Y_va_t).item())
            val_probs = torch.sigmoid(val_logits).numpy()
            val_acc = float(((val_probs >= 0.5) == Y_val).mean())

        scheduler.step(val_loss)
        if val_loss < best_val_loss - 1e-4:
            best_val_loss = val_loss
            best_state = {k: v.cpu().clone() for k, v in model.state_dict().items()}
            no_improve = 0
            mark = "*"
        else:
            no_improve += 1
            mark = ""

        print(f"Epoch {ep:02d}/{epochs} | train_loss={tr_loss:.4f} | val_loss={val_loss:.4f} | val_acc={val_acc*100:.2f}% {mark}")
        if no_improve >= patience_es:
            print(f"EarlyStopping à l'epoch {ep}.")
            break

    model.load_state_dict(best_state)
    model.eval()
    with torch.no_grad():
        val_probs = torch.sigmoid(model(X_va_t)).numpy()

    # Sauvegarde du modèle + hyperparamètres de post-traitement
    torch.save({
        "state_dict": best_state,
        "window_pts": 50,
        "step_pts": 10,
        "fs": 50.0,
        "smooth_win": 9,
        "threshold": 0.45,
        "max_gap_s": 4.5,
        "marge_s": 0.6,
    }, OUT_MODEL)
    print(f"\nModèle sauvegardé dans : {OUT_MODEL}")

    # Comparaison directe sur les 41 séries inédites : NN Trimmer vs Heuristique (trimming_grossier)
    nn_stats, heu_stats = [], []
    for meta in val_meta:
        s_id = meta["series_id"]
        mask = val_ids == s_id
        probs_s = val_probs[mask]
        cent_s = val_centers[mask]
        gt_s, gt_e, dur_s = meta["gt_start_s"], meta["gt_end_s"], meta["duration_s"]

        pr_s, pr_e = probs_to_bounds(probs_s, cent_s, dur_s, smooth_win=9, thr=0.45, max_gap_s=4.5, marge_s=0.6)
        nn_stats.append(compute_metrics(gt_s, gt_e, pr_s, pr_e))

        p2 = os.path.join(DIR_02, f"{meta['stem']}_train.csv")
        df2 = pd.read_csv(p2)
        exo = resoudre_exercice(meta["stem"])
        params = PARAMETRES_CONTINU.get(exo, PARAMETRES_CONTINU["Defaut"])
        sc = calculer_score_mouvement(df2, params["poids_acc"], params["poids_gyr"])
        _, _, h_s, h_e, _ = trimming_grossier(df2, sc)
        heu_stats.append(compute_metrics(gt_s, gt_e, h_s / FREQUENCE_CIBLE, h_e / FREQUENCE_CIBLE))

    for label, arr in [("Heuristique (Tuned-2)", np.array(heu_stats)), ("NN Trimmer 1D CNN    ", np.array(nn_stats))]:
        print(
            f"{label} | IoU={arr[:,0].mean():.3f} (med {np.median(arr[:,0]):.3f}) | "
            f"Rec={arr[:,1].mean():.3f} (>=95%: {(arr[:,1]>=0.95).mean()*100:4.1f}%) | "
            f"Prec={arr[:,2].mean():.3f} | clipS>1s={(arr[:,3]>1).mean()*100:4.1f}% | "
            f"clipE>1s={(arr[:,4]>1).mean()*100:4.1f}% | excS>3s={(arr[:,5]>3).mean()*100:4.1f}% | excE>3s={(arr[:,6]>3).mean()*100:4.1f}%"
        )


if __name__ == "__main__":
    main()
