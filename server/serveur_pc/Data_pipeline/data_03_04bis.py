import glob
import json
import os
import numpy as np
import pandas as pd

DOSSIER_SCRIPT = os.path.dirname(os.path.abspath(__file__))
DOSSIER_COMPLET = os.path.join(DOSSIER_SCRIPT, "02_donnees_traitees")
DOSSIER_TRIMMED = os.path.join(DOSSIER_SCRIPT, "03_donnees_trimmed")
DOSSIER_SORTIE = os.path.join(DOSSIER_SCRIPT, "04bis_donnees_tensor_rognage")

os.makedirs(DOSSIER_SORTIE, exist_ok=True)

# Paramètres de segmentation temporelle (fenêtres de 1 s avec pas de 0,2 s)
FREQUENCE = 50.0
TAILLE_FENETRE_SEC = 1.0
PAS_SEC = 0.2
VAL_RATIO = 0.20
SEED = 42

TAILLE_FENETRE_PTS = int(round(TAILLE_FENETRE_SEC * FREQUENCE))  # 50 points
PAS_PTS = int(round(PAS_SEC * FREQUENCE))                        # 10 points
COLONNES_CAPTEURS = ["Acc_X", "Acc_Y", "Acc_Z", "Gyr_X", "Gyr_Y", "Gyr_Z"]


def trouver_bornes_gt(df_complet: pd.DataFrame, df_trim: pd.DataFrame):
    """Retrouve les indices exacts [debut, fin] du fichier trimmé dans l'enregistrement complet."""
    a_full = df_complet["Acc_X"].values
    a_trim = df_trim["Acc_X"].values
    n_t = len(a_trim)
    if n_t < 15 or len(a_full) < n_t:
        return None
    probe = a_trim[:15]
    for i in range(0, len(a_full) - n_t + 1):
        if float(np.max(np.abs(a_full[i : i + 15] - probe))) < 1e-4:
            return i, i + n_t - 1
    return None


def extraire_fenetres_serie(donnees: np.ndarray, gt_debut: int, gt_fin: int):
    """Découpe un enregistrement complet en fenêtres de 1 s étiquetées 1 (Active) ou 0 (Nothing)."""
    xs, ys, centers = [], [], []
    for debut in range(0, len(donnees) - TAILLE_FENETRE_PTS + 1, PAS_PTS):
        fin = debut + TAILLE_FENETRE_PTS
        centre = debut + TAILLE_FENETRE_PTS // 2
        label = 1 if (gt_debut <= centre <= gt_fin) else 0
        xs.append(donnees[debut:fin, :])
        ys.append(label)
        centers.append(centre / FREQUENCE)
    return xs, ys, centers


def main():
    print(f"Fenêtre : {TAILLE_FENETRE_PTS} pts ({TAILLE_FENETRE_SEC} s) | Pas : {PAS_PTS} pts ({PAS_SEC} s)")

    # 1. Appariement des enregistrements complets (02) avec leur vérité terrain manuelle (03)
    paires_par_exo = {}
    for p3 in sorted(glob.glob(os.path.join(DOSSIER_TRIMMED, "*_trimmed.csv"))):
        fn3 = os.path.basename(p3)
        if fn3.startswith("Nothing_"):
            continue
        stem = fn3.replace("_trimmed.csv", "")
        p2 = os.path.join(DOSSIER_COMPLET, f"{stem}_train.csv")
        if not os.path.exists(p2):
            continue

        df2 = pd.read_csv(p2)
        df3 = pd.read_csv(p3)
        bornes = trouver_bornes_gt(df2, df3)
        if bornes is None:
            continue

        exo = stem.split("_")[0]
        paires_par_exo.setdefault(exo, []).append({
            "stem": stem,
            "exo": exo,
            "path_full": p2,
            "gt_start": bornes[0],
            "gt_end": bornes[1],
            "n_pts": len(df2),
        })

    # 2. Split stratifié 80/20 par exercice AU NIVEAU DES SÉRIES (zéro fuite de fenêtres)
    rng = np.random.default_rng(SEED)
    train_items, val_items = [], []

    for exo, items in sorted(paires_par_exo.items()):
        idx = rng.permutation(len(items))
        n_val = max(1, int(round(len(items) * VAL_RATIO))) if len(items) >= 2 else 0
        val_set = set(idx[:n_val].tolist())
        for k, it in enumerate(items):
            if k in val_set:
                val_items.append(it)
            else:
                train_items.append(it)

    print(f"Séries appariées : {len(train_items) + len(val_items)} ({len(train_items)} train / {len(val_items)} val)\n")

    # 3. Extraction des fenêtres train et validation
    X_train, Y_train, train_meta = [], [], []
    for s_id, it in enumerate(train_items):
        df2 = pd.read_csv(it["path_full"])
        donnees = df2[COLONNES_CAPTEURS].values.astype(np.float32)
        xs, ys, _ = extraire_fenetres_serie(donnees, it["gt_start"], it["gt_end"])
        X_train.extend(xs)
        Y_train.extend(ys)
        train_meta.append({
            "series_id": s_id,
            "stem": it["stem"],
            "exercise": it["exo"],
            "duration_s": round(it["n_pts"] / FREQUENCE, 2),
            "gt_start_s": round(it["gt_start"] / FREQUENCE, 2),
            "gt_end_s": round(it["gt_end"] / FREQUENCE, 2),
            "n_windows": len(xs),
        })

    X_val, Y_val, val_series_ids, val_centers_s, val_meta = [], [], [], [], []
    for s_id, it in enumerate(val_items):
        df2 = pd.read_csv(it["path_full"])
        donnees = df2[COLONNES_CAPTEURS].values.astype(np.float32)
        xs, ys, centers = extraire_fenetres_serie(donnees, it["gt_start"], it["gt_end"])
        X_val.extend(xs)
        Y_val.extend(ys)
        val_series_ids.extend([s_id] * len(xs))
        val_centers_s.extend(centers)
        val_meta.append({
            "series_id": s_id,
            "stem": it["stem"],
            "exercise": it["exo"],
            "duration_s": round(it["n_pts"] / FREQUENCE, 2),
            "gt_start_s": round(it["gt_start"] / FREQUENCE, 2),
            "gt_end_s": round(it["gt_end"] / FREQUENCE, 2),
            "n_windows": len(xs),
        })

    X_train_arr = np.asarray(X_train, dtype=np.float32)
    Y_train_arr = np.asarray(Y_train, dtype=np.int32)
    X_val_arr = np.asarray(X_val, dtype=np.float32)
    Y_val_arr = np.asarray(Y_val, dtype=np.int32)
    val_ids_arr = np.asarray(val_series_ids, dtype=np.int32)
    val_centers_arr = np.asarray(val_centers_s, dtype=np.float32)

    np.save(os.path.join(DOSSIER_SORTIE, "X_train.npy"), X_train_arr)
    np.save(os.path.join(DOSSIER_SORTIE, "Y_train.npy"), Y_train_arr)
    np.save(os.path.join(DOSSIER_SORTIE, "X_val.npy"), X_val_arr)
    np.save(os.path.join(DOSSIER_SORTIE, "Y_val.npy"), Y_val_arr)
    np.save(os.path.join(DOSSIER_SORTIE, "val_series_ids.npy"), val_ids_arr)
    np.save(os.path.join(DOSSIER_SORTIE, "val_centers_s.npy"), val_centers_arr)

    classes_map = {"Nothing": 0, "Active": 1}
    with open(os.path.join(DOSSIER_SORTIE, "classes_map.json"), "w", encoding="utf-8") as f:
        json.dump(classes_map, f, indent=2)
    with open(os.path.join(DOSSIER_SORTIE, "train_series_meta.json"), "w", encoding="utf-8") as f:
        json.dump(train_meta, f, indent=2, ensure_ascii=False)
    with open(os.path.join(DOSSIER_SORTIE, "val_series_meta.json"), "w", encoding="utf-8") as f:
        json.dump(val_meta, f, indent=2, ensure_ascii=False)

    print(f"X_train : {X_train_arr.shape} | Active={Y_train_arr.mean()*100:.1f}%")
    print(f"X_val   : {X_val_arr.shape} | Active={Y_val_arr.mean()*100:.1f}% ({len(val_meta)} séries inédites)")
    print(f"Sauvegardé dans : {DOSSIER_SORTIE}")


if __name__ == "__main__":
    main()
