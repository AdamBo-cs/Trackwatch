"""Pipeline biomécanique ZUPT / ZPUT adapté aux séries enregistrées en continu.

Étapes :
1. Lecture du CSV continu (brut Timestamp/SensorType ou déjà interpolé Temps_s) + HR optionnel (SensorType=21).
2. Rééchantillonnage à 50 Hz et filtre passe-bas Butterworth ordre 4 (10 Hz).
3. Calcul du score de mouvement 3D pondéré selon le capteur principal de l'exercice.
4. Trimming grossier autour du bloc actif avec marge immobile.
5. ACP 3D réelle sur Acc et Gyr (centrée sur le bloc actif).
6. Passe 1 sans ancres de pics : intégration + passe-haut (0,2 Hz) -> détection TOP / BOTTOM.
7. Recalage fin (snapping) des bornes TOP sur argmin(score_mouvement) dans ±0,2 s.
8. Contrôle qualité anti-dérackage / rackage :
   - rééchantillonnage temporaire sur 50 pts pour comparer la forme au cycle médian,
   - vérifications de durée réelle, d'amplitude et d'angle du vecteur gravité g.
9. Passe 2 (ZUPT / ZPUT exact, sans passe-haut) sur le signal original pour chaque rep validée.
"""
import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.integrate import cumulative_trapezoid
from scipy.interpolate import interp1d
from scipy.signal import butter, filtfilt
from sklearn.decomposition import PCA

from .continuous_config import (
    AMP_RATIO_MAX,
    AMP_RATIO_MIN,
    DUREE_RATIO_MAX,
    DUREE_RATIO_MIN,
    FREQUENCE_CIBLE,
    FREQUENCE_COUPURE_PASSE_BAS,
    FREQUENCE_COUPURE_PASSE_HAUT_PASSE1,
    FRAC_VIT_DEMARRAGE_CYCLE,
    GRAVITE,
    MARGE_TRIM_SEC,
    MAX_PAUSE_INTRA_SERIE_SEC,
    PARAMETRES_CONTINU,
    PCA_SCORE_QUANTILE_MAX,
    RESAMPLE_POINTS_FORME,
    SCORE_WIN_SEC,
    SEUIL_ANGLE_GRAVITE_BORD_DEG,
    SEUIL_ANGLE_GRAVITE_INTERNE_DEG,
    SEUIL_ANGLE_GRAVITE_SOFT_DEG,
    SEUIL_CORR_FAIBLE,
    SEUIL_CORR_INVERSEE,
    SEUIL_DEV_GRAVITE,
    SEUIL_MOY_GYR,
    SEUIL_SCORE_IMMOBILE,
    SEUIL_VAR_ACC,
    SNAPPING_WINDOW_SEC,
    SEUIL_DIFF_ANGLE_ANCRE_DEG,
    PASSE1_ADAPT_AMP_RATIO,
    TRIM_ADAPTIVE_RATIO,
    TRIM_SMOOTH_WIN_SEC,
    extraire_poids_kg,
    resoudre_exercice,
)
from .nn_trimmer import trimming_nn


def _butter_lowpass(signal: np.ndarray, fc: float, fs: float, order: int = 4) -> np.ndarray:
    if len(signal) < 15:
        return signal.copy()
    b, a = butter(order, fc / (0.5 * fs), btype="low", analog=False)
    return filtfilt(b, a, signal)


def _butter_highpass(signal: np.ndarray, fc: float, fs: float, order: int = 2) -> np.ndarray:
    if len(signal) < 20:
        return signal - np.mean(signal)
    b, a = butter(order, fc / (0.5 * fs), btype="high", analog=False)
    return filtfilt(b, a, signal)


def charger_et_pretraiter(file_path: str):
    """Charge un CSV brut ou interpolé, renvoie (df_50hz, stats_hr)."""
    df_raw = pd.read_csv(file_path)
    stats_hr = {"samples": 0, "mean_bpm": None, "max_bpm": None, "min_bpm": None}

    if "SensorType" in df_raw.columns:
        df_hr = df_raw[df_raw["SensorType"] == 21]
        if not df_hr.empty:
            bpm_vals = df_hr["X"].dropna().values
            bpm_vals = bpm_vals[bpm_vals > 0]
            if len(bpm_vals) > 0:
                stats_hr = {
                    "samples": int(len(bpm_vals)),
                    "mean_bpm": round(float(np.mean(bpm_vals)), 1),
                    "max_bpm": round(float(np.max(bpm_vals)), 1),
                    "min_bpm": round(float(np.min(bpm_vals)), 1),
                }

        df_acc = df_raw[df_raw["SensorType"] == 1].groupby("Timestamp", as_index=False).mean()
        df_gyro = df_raw[df_raw["SensorType"] == 4].groupby("Timestamp", as_index=False).mean()
        if len(df_acc) < 10 or len(df_gyro) < 10:
            raise ValueError("Données Acc ou Gyr insuffisantes dans le CSV.")

        t0 = max(df_acc["Timestamp"].min(), df_gyro["Timestamp"].min())
        df_acc["Time_s"] = (df_acc["Timestamp"] - t0) / 1000.0
        df_gyro["Time_s"] = (df_gyro["Timestamp"] - t0) / 1000.0
        t_max = min(df_acc["Time_s"].max(), df_gyro["Time_s"].max())
        if t_max <= 1.0:
            raise ValueError("Enregistrement trop court (< 1 s).")

        temps_50 = np.arange(0.0, t_max, 1.0 / FREQUENCE_CIBLE)

        def interp(df_cap):
            return (
                interp1d(df_cap["Time_s"], df_cap["X"], kind="linear", fill_value="extrapolate")(temps_50),
                interp1d(df_cap["Time_s"], df_cap["Y"], kind="linear", fill_value="extrapolate")(temps_50),
                interp1d(df_cap["Time_s"], df_cap["Z"], kind="linear", fill_value="extrapolate")(temps_50),
            )

        ax, ay, az = interp(df_acc)
        gx, gy, gz = interp(df_gyro)

    elif all(col in df_raw.columns for col in ["Temps_s", "Acc_X", "Acc_Y", "Acc_Z", "Gyr_X", "Gyr_Y", "Gyr_Z"]):
        t_raw = df_raw["Temps_s"].values
        t_rel = t_raw - t_raw[0]
        if t_rel[-1] <= 1.0:
            raise ValueError("Enregistrement trop court (< 1 s).")
        temps_50 = np.arange(0.0, t_rel[-1], 1.0 / FREQUENCE_CIBLE)
        ax = interp1d(t_rel, df_raw["Acc_X"].values, kind="linear", fill_value="extrapolate")(temps_50)
        ay = interp1d(t_rel, df_raw["Acc_Y"].values, kind="linear", fill_value="extrapolate")(temps_50)
        az = interp1d(t_rel, df_raw["Acc_Z"].values, kind="linear", fill_value="extrapolate")(temps_50)
        gx = interp1d(t_rel, df_raw["Gyr_X"].values, kind="linear", fill_value="extrapolate")(temps_50)
        gy = interp1d(t_rel, df_raw["Gyr_Y"].values, kind="linear", fill_value="extrapolate")(temps_50)
        gz = interp1d(t_rel, df_raw["Gyr_Z"].values, kind="linear", fill_value="extrapolate")(temps_50)
    else:
        raise ValueError("Format CSV non reconnu (attendu Timestamp/SensorType ou Temps_s/Acc_*/Gyr_*).")

    df_out = pd.DataFrame({
        "Temps_s": temps_50,
        "Acc_X": _butter_lowpass(ax, FREQUENCE_COUPURE_PASSE_BAS, FREQUENCE_CIBLE),
        "Acc_Y": _butter_lowpass(ay, FREQUENCE_COUPURE_PASSE_BAS, FREQUENCE_CIBLE),
        "Acc_Z": _butter_lowpass(az, FREQUENCE_COUPURE_PASSE_BAS, FREQUENCE_CIBLE),
        "Gyr_X": _butter_lowpass(gx, FREQUENCE_COUPURE_PASSE_BAS, FREQUENCE_CIBLE),
        "Gyr_Y": _butter_lowpass(gy, FREQUENCE_COUPURE_PASSE_BAS, FREQUENCE_CIBLE),
        "Gyr_Z": _butter_lowpass(gz, FREQUENCE_COUPURE_PASSE_BAS, FREQUENCE_CIBLE),
    })
    return df_out, stats_hr


def calculer_score_mouvement(df: pd.DataFrame, poids_acc: float, poids_gyr: float) -> np.ndarray:
    """Calcule un score positif >= 0 à chaque instant (0 = poignet fixe), pondéré selon l'exercice."""
    w = max(3, int(round(SCORE_WIN_SEC * FREQUENCE_CIBLE)))
    acc = df[["Acc_X", "Acc_Y", "Acc_Z"]].values
    gyr = df[["Gyr_X", "Gyr_Y", "Gyr_Z"]].values

    norm_acc = np.linalg.norm(acc, axis=1)
    norm_gyr = np.linalg.norm(gyr, axis=1)

    var_acc = pd.Series(norm_acc).rolling(w, center=True, min_periods=1).var().fillna(0.0).values
    dev_g = pd.Series(np.abs(norm_acc - GRAVITE)).rolling(w, center=True, min_periods=1).mean().fillna(0.0).values
    moy_gyr = pd.Series(norm_gyr).rolling(w, center=True, min_periods=1).mean().fillna(0.0).values

    score_acc = var_acc / SEUIL_VAR_ACC + dev_g / SEUIL_DEV_GRAVITE
    score_gyr = moy_gyr / SEUIL_MOY_GYR
    return 2.0 * (poids_acc * score_acc + poids_gyr * score_gyr)


def trimming_grossier(df: pd.DataFrame, score: np.ndarray):
    """Conserve le plus grand bloc actif via un seuil adaptatif sur la médiane glissante du score."""
    w_smooth = max(3, int(round(TRIM_SMOOTH_WIN_SEC * FREQUENCE_CIBLE)))
    score_lisse = pd.Series(score).rolling(w_smooth, center=True, min_periods=1).median().values

    pts_non_immobiles = score_lisse[score_lisse > SEUIL_SCORE_IMMOBILE]
    if len(pts_non_immobiles) >= 20:
        ref_haute = float(np.percentile(pts_non_immobiles, 65))
        seuil_adapt = max(SEUIL_SCORE_IMMOBILE, TRIM_ADAPTIVE_RATIO * ref_haute)
    else:
        seuil_adapt = SEUIL_SCORE_IMMOBILE

    actifs = np.where(score_lisse > seuil_adapt)[0]
    if len(actifs) == 0:
        actifs = np.where(score > SEUIL_SCORE_IMMOBILE)[0]
    if len(actifs) == 0:
        return df.copy().reset_index(drop=True), score.copy(), 0, len(df) - 1, float(seuil_adapt)

    max_gap_pts = int(round(MAX_PAUSE_INTRA_SERIE_SEC * FREQUENCE_CIBLE))
    blocs = []
    bloc_debut = int(actifs[0])
    bloc_fin = int(actifs[0])

    for idx in actifs[1:]:
        idx_i = int(idx)
        if idx_i - bloc_fin <= max_gap_pts:
            bloc_fin = idx_i
        else:
            blocs.append((bloc_debut, bloc_fin))
            bloc_debut = idx_i
            bloc_fin = idx_i
    blocs.append((bloc_debut, bloc_fin))

    # Sélection du bloc actif le plus long (ignore les sursauts isolés dans le pre-roll / post-roll)
    meilleur_debut, meilleur_fin = max(blocs, key=lambda b: b[1] - b[0])

    marge = int(round(MARGE_TRIM_SEC * FREQUENCE_CIBLE))
    debut = max(0, meilleur_debut - marge)
    fin = min(len(df) - 1, meilleur_fin + marge)
    return df.iloc[debut : fin + 1].copy().reset_index(drop=True), score[debut : fin + 1].copy(), debut, fin, float(seuil_adapt)


def resserrer_bornes_cycle(start: int, mid: int, end: int, score: np.ndarray, v_p1: np.ndarray):
    """Avance start et recule end à travers les plats de repos pour ne pas étaler la Passe 2 sur du silence."""
    seg_v = np.abs(v_p1[start : end + 1])
    v_pic = float(np.max(seg_v)) if len(seg_v) > 0 else 0.0
    seuil_v = v_pic * FRAC_VIT_DEMARRAGE_CYCLE

    # Avance tant que l'on est encore immobile ET à vitesse quasi nulle avant mid
    s = start
    limite_s = max(start, mid - 3)
    while s < limite_s and score[s] <= SEUIL_SCORE_IMMOBILE and abs(v_p1[s]) <= seuil_v:
        s += 1
    s = max(start, s - 1)

    # Recule tant que l'on est encore immobile ET à vitesse quasi nulle après mid
    e = end
    limite_e = min(end, mid + 3)
    while e > limite_e and score[e] <= SEUIL_SCORE_IMMOBILE and abs(v_p1[e]) <= seuil_v:
        e -= 1
    e = min(end, e + 1)

    return int(s), int(e)


def appliquer_acp(df: pd.DataFrame, score: np.ndarray = None) -> pd.DataFrame:
    """Projette Acc et Gyr sur 3 composantes PCA en excluant les chocs extrêmes du fit."""
    df = df.copy()
    acc = df[["Acc_X", "Acc_Y", "Acc_Z"]].values
    gyr = df[["Gyr_X", "Gyr_Y", "Gyr_Z"]].values

    if score is not None and len(score) == len(df):
        seuil_choc = float(np.percentile(score, PCA_SCORE_QUANTILE_MAX))
        mask = score <= seuil_choc
        if np.sum(mask) < 50:
            mask = np.ones(len(df), dtype=bool)
    else:
        mask = np.ones(len(df), dtype=bool)

    acc_mu = np.mean(acc[mask], axis=0)
    pca_acc = PCA(n_components=3).fit(acc[mask] - acc_mu)
    acc_pca = pca_acc.transform(acc - acc_mu)

    gyr_mu = np.mean(gyr[mask], axis=0)
    pca_gyr = PCA(n_components=3).fit(gyr[mask] - gyr_mu)
    gyr_pca = pca_gyr.transform(gyr - gyr_mu)

    df["Acc_PC1"], df["Acc_PC2"], df["Acc_PC3"] = acc_pca[:, 0], acc_pca[:, 1], acc_pca[:, 2]
    df["Gyr_PC1"], df["Gyr_PC2"], df["Gyr_PC3"] = gyr_pca[:, 0], gyr_pca[:, 1], gyr_pca[:, 2]
    return df


def passe1_decouverte_sans_ancres(signal: np.ndarray, dt: float, capteur: str):
    """Passe 1 : intègre et applique un filtre passe-haut (0,2 Hz) pour repérer TOP/BOTTOM sans dérive."""
    fs = 1.0 / dt
    sig_c = signal - np.median(signal)
    if capteur == "Acc":
        v = _butter_highpass(cumulative_trapezoid(sig_c, dx=dt, initial=0.0), FREQUENCE_COUPURE_PASSE_HAUT_PASSE1, fs)
    else:
        v = _butter_highpass(sig_c, FREQUENCE_COUPURE_PASSE_HAUT_PASSE1, fs)
    p = _butter_highpass(cumulative_trapezoid(v, dx=dt, initial=0.0), FREQUENCE_COUPURE_PASSE_HAUT_PASSE1, fs)
    return v, p


def detecter_tops_bottoms_amplitude(amplitude: np.ndarray, seuil_amp: float):
    """Détecte les extrema TOP et BOTTOM de la position avec seuil minimal."""
    tops, bottoms = [], []
    max_val = min_val = amplitude[0]
    max_pos = min_pos = 0
    etat = None

    for i in range(1, len(amplitude)):
        val = amplitude[i]
        if etat is None:
            if val >= min_val + seuil_amp:
                etat = "MONTEE"
                max_val, max_pos = val, i
                bottoms.append(min_pos)
            elif val <= max_val - seuil_amp:
                etat = "DESCENTE"
                min_val, min_pos = val, i
                tops.append(max_pos)
            else:
                if val > max_val:
                    max_val, max_pos = val, i
                if val < min_val:
                    min_val, min_pos = val, i
        elif etat == "MONTEE":
            if val > max_val:
                max_val, max_pos = val, i
            elif val <= max_val - seuil_amp:
                tops.append(max_pos)
                etat = "DESCENTE"
                min_val, min_pos = val, i
        elif etat == "DESCENTE":
            if val < min_val:
                min_val, min_pos = val, i
            elif val >= min_val + seuil_amp:
                bottoms.append(min_pos)
                etat = "MONTEE"
                max_val, max_pos = val, i

    if etat == "MONTEE":
        tops.append(max_pos)
    elif etat == "DESCENTE":
        bottoms.append(min_pos)
    return tops, bottoms


def detecter_tops_bottoms_adaptatif(amplitude: np.ndarray, seuil_amp_min: float):
    """Détection en 2 temps : estime l'amplitude typique de Passe 1 puis relance avec un seuil adaptatif."""
    tops_0, bots_0 = detecter_tops_bottoms_amplitude(amplitude, seuil_amp_min)
    tops_0 = [i for i in tops_0 if 0 < i < len(amplitude) - 1]
    bots_0 = [i for i in bots_0 if 0 < i < len(amplitude) - 1]

    evs_0 = sorted([(i, "TOP") for i in tops_0] + [(i, "BOTTOM") for i in bots_0], key=lambda x: x[0])
    excursions = [
        abs(float(amplitude[evs_0[k + 1][0]] - amplitude[evs_0[k][0]]))
        for k in range(len(evs_0) - 1)
        if evs_0[k][1] != evs_0[k + 1][1]
    ]

    seuil_adapt = seuil_amp_min
    if len(excursions) >= 4:
        ref_amp = float(np.percentile(excursions, 65))
        seuil_adapt = max(seuil_amp_min, PASSE1_ADAPT_AMP_RATIO * ref_amp)

    if seuil_adapt > seuil_amp_min * 1.05:
        tops, bots = detecter_tops_bottoms_amplitude(amplitude, seuil_adapt)
        tops = [i for i in tops if 0 < i < len(amplitude) - 1]
        bots = [i for i in bots if 0 < i < len(amplitude) - 1]
        return tops, bots, seuil_adapt

    return tops_0, bots_0, seuil_amp_min


def _angle_deg(a: np.ndarray, b: np.ndarray) -> float:
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.degrees(np.arccos(np.clip(np.dot(a, b) / (na * nb), -1.0, 1.0))))


def choisir_type_ancre(tops, bottoms, acc_xyz: np.ndarray, score: np.ndarray) -> str:
    """Choisit TOP ou BOTTOM comme borne de rep : celui dont l'orientation du poignet
    (vecteur gravité) correspond à l'orientation au début de la série.
    Repli sur l'extremum le plus immobile si l'orientation ne discrimine pas (squat, bench)."""
    if not tops or not bottoms:
        return "TOP" if tops else "BOTTOM"

    n0 = max(1, int(round(0.3 * FREQUENCE_CIBLE)))
    g_depart = np.mean(acc_xyz[:n0], axis=0)
    demi = 5

    def angle_median(indices):
        return float(np.median([
            _angle_deg(g_depart, np.mean(acc_xyz[max(0, i - demi) : i + demi + 1], axis=0))
            for i in indices
        ]))

    a_top, a_bot = angle_median(tops), angle_median(bottoms)
    if abs(a_top - a_bot) > SEUIL_DIFF_ANGLE_ANCRE_DEG:
        return "TOP" if a_top < a_bot else "BOTTOM"

    score_tops = float(np.median(score[tops]))
    score_bots = float(np.median(score[bottoms]))
    return "TOP" if score_tops <= score_bots else "BOTTOM"


def recaler_sur_minimum_mouvement(indices, score: np.ndarray):
    """Recale chaque borne TOP/BOTTOM sur argmin(score_mouvement) dans ±SNAPPING_WINDOW_SEC."""
    rayon = max(1, int(round(SNAPPING_WINDOW_SEC * FREQUENCE_CIBLE)))
    recales = []
    for idx in indices:
        d = max(0, idx - rayon)
        f = min(len(score), idx + rayon + 1)
        recales.append(int(d + np.argmin(score[d:f])))
    return recales


def angle_gravite_deg(acc_xyz: np.ndarray, i1: int, i2: int, demi_fen: int = 5) -> float:
    """Calcule l'angle (degrés) entre les vecteurs gravité moyens autour de i1 et i2."""
    g1 = np.mean(acc_xyz[max(0, i1 - demi_fen) : min(len(acc_xyz), i1 + demi_fen + 1)], axis=0)
    g2 = np.mean(acc_xyz[max(0, i2 - demi_fen) : min(len(acc_xyz), i2 + demi_fen + 1)], axis=0)
    n1, n2 = np.linalg.norm(g1), np.linalg.norm(g2)
    if n1 == 0 or n2 == 0:
        return 0.0
    cos_t = np.clip(np.dot(g1, g2) / (n1 * n2), -1.0, 1.0)
    return float(np.degrees(np.arccos(cos_t)))


def reechantillonner_1d(seg: np.ndarray, n_pts: int = RESAMPLE_POINTS_FORME) -> np.ndarray:
    """Copie temporaire normalisée à n_pts uniquement pour comparer la forme des cycles."""
    x_old = np.linspace(0.0, 1.0, len(seg))
    x_new = np.linspace(0.0, 1.0, n_pts)
    return np.interp(x_new, x_old, seg)


def correlation_pearson(a: np.ndarray, b: np.ndarray) -> float:
    a_c = a - np.mean(a)
    b_c = b - np.mean(b)
    denom = np.sqrt(np.sum(a_c ** 2) * np.sum(b_c ** 2))
    if denom == 0:
        return 0.0
    return float(np.sum(a_c * b_c) / denom)


def integrer_passe2_rep(seg_pc1: np.ndarray, dt: float, capteur: str):
    """Passe 2 : ZUPT + ZPUT linéaire local entre les deux bornes fixes (sans passe-haut)."""
    n_seg = len(seg_pc1)
    if capteur == "Acc":
        v_brute = cumulative_trapezoid(seg_pc1, dx=dt, initial=0.0)
        v_propre = v_brute - np.linspace(v_brute[0], v_brute[-1], n_seg)
    else:
        v_propre = seg_pc1 - np.linspace(seg_pc1[0], seg_pc1[-1], n_seg)

    p_brute = cumulative_trapezoid(v_propre, dx=dt, initial=0.0)
    p_propre = p_brute - np.linspace(p_brute[0], p_brute[-1], n_seg)
    return v_propre, p_propre


def process_continuous_file(file_path: str, output_json_dir: str = None, exercice_force: str = None,
                            skip_trim: bool = False) -> dict:
    """Traite un fichier CSV issu du mode continu et renvoie le rapport complet."""
    nom_fichier = os.path.basename(file_path)
    exercice = exercice_force or resoudre_exercice(nom_fichier)
    poids_kg = extraire_poids_kg(nom_fichier)
    params = PARAMETRES_CONTINU.get(exercice, PARAMETRES_CONTINU["Defaut"])
    capteur = params["capteur"]
    dt = 1.0 / FREQUENCE_CIBLE

    df_50, stats_hr = charger_et_pretraiter(file_path)
    score_brut = calculer_score_mouvement(df_50, params["poids_acc"], params["poids_gyr"])
    if skip_trim:
        df_trim, score_trim = df_50.copy().reset_index(drop=True), score_brut.copy()
        idx_trim_debut, idx_trim_fin, seuil_trim_utilise = 0, len(df_50) - 1, 0.0
        trim_method = "manual_pretrimmed"
    else:
        nn_res = trimming_nn(df_50, score_brut)
        if nn_res is not None:
            df_trim, score_trim, idx_trim_debut, idx_trim_fin, seuil_trim_utilise = nn_res
            trim_method = "nn_cnn1d"
        else:
            df_trim, score_trim, idx_trim_debut, idx_trim_fin, seuil_trim_utilise = trimming_grossier(df_50, score_brut)
            trim_method = "heuristic"
    df_acp = appliquer_acp(df_trim, score_trim)

    pc1 = df_acp[f"{capteur}_PC1"].values
    pc2 = df_acp[f"{capteur}_PC2"].values
    pc3 = df_acp[f"{capteur}_PC3"].values
    acc_xyz = df_acp[["Acc_X", "Acc_Y", "Acc_Z"]].values
    t = df_acp["Temps_s"].values

    # Passe 1 sans ancres de pics + hystérésis adaptative (ignore les micro-blocages en milieu de rep)
    v_p1, p_p1 = passe1_decouverte_sans_ancres(pc1, dt, capteur=capteur)
    tops_raw, bottoms_raw, seuil_amp_utilise = detecter_tops_bottoms_adaptatif(p_p1, params["seuil_amp"])

    # Recalage fin sur argmin(score_mouvement)
    tops = recaler_sur_minimum_mouvement(tops_raw, score_trim)
    bottoms = recaler_sur_minimum_mouvement(bottoms_raw, score_trim)

    # Ancre = extremum dont l'orientation du poignet correspond au début de série
    anchor_type = choisir_type_ancre(tops, bottoms, acc_xyz, score_trim)

    events = sorted([(i, "TOP") for i in tops] + [(i, "BOTTOM") for i in bottoms], key=lambda x: x[0])

    # Groupement des triplets alternés commençant et finissant sur anchor_type + resserrage des plats
    cycles_candidats = []
    if len(events) >= 3:
        for i in range(len(events) - 2):
            e1, e2, e3 = events[i], events[i + 1], events[i + 2]
            if e1[1] == anchor_type and e2[1] != anchor_type and e3[1] == anchor_type and (e3[0] - e1[0] >= 10):
                s_tight, e_tight = resserrer_bornes_cycle(e1[0], e2[0], e3[0], score_trim, v_p1)
                if e_tight - s_tight < 10:
                    continue
                seg1, seg2 = (s_tight, e2[0]), (e2[0], e_tight)
                if params["phase_1"] == "excentrique":
                    cycles_candidats.append({"exc": seg1, "conc": seg2, "start": s_tight, "mid": e2[0], "end": e_tight})
                else:
                    cycles_candidats.append({"conc": seg1, "exc": seg2, "start": s_tight, "mid": e2[0], "end": e_tight})

    facteur_pos = 100.0 if capteur == "Acc" else float(np.degrees(1.0))
    unite_vit = "m/s" if capteur == "Acc" else "rad/s"
    unite_pos = "cm" if capteur == "Acc" else "deg"
    v_seuil = 0.05 if capteur == "Acc" else 0.1

    # Passe 2 préliminaire + copies 50 pts pour calcul du cycle médian
    pre_cycles = []
    formes_50 = []
    for c in cycles_candidats:
        s, e = c["start"], c["end"]
        seg_pc1 = pc1[s : e + 1]
        v_p2, p_p2 = integrer_passe2_rep(seg_pc1, dt, capteur=capteur)
        amp = float(np.max(np.abs(p_p2)) * facteur_pos)
        duree = float((e - s) * dt)
        angle_g = angle_gravite_deg(acc_xyz, s, e)
        forme = reechantillonner_1d(p_p2, RESAMPLE_POINTS_FORME)
        formes_50.append(forme)
        pre_cycles.append({
            **c,
            "v_p2": v_p2,
            "p_p2": p_p2,
            "seg_pc1": seg_pc1,
            "amp": amp,
            "duree": duree,
            "angle_g": angle_g,
            "forme_50": forme,
        })

    # Contrôle qualité anti-dérackage / rackage
    reps_valides = []
    reps_rejetees = []
    cycle_median = None

    if pre_cycles:
        cycle_median = np.median(np.vstack(formes_50), axis=0)
        med_duree = float(np.median([x["duree"] for x in pre_cycles]))
        med_amp = float(np.median([x["amp"] for x in pre_cycles]))

        n_cycles = len(pre_cycles)
        for idx, item in enumerate(pre_cycles):
            corr = correlation_pearson(item["forme_50"], cycle_median)
            est_bord = (idx == 0 or idx == n_cycles - 1)
            raisons = []
            warnings = []

            # 1. Règles strictes (clairement un dérackage, rackage, faux pic ou cycle inversé)
            if n_cycles >= 3:
                if item["duree"] < DUREE_RATIO_MIN * med_duree or item["duree"] > DUREE_RATIO_MAX * med_duree:
                    raisons.append("duree_atypique")
                if item["amp"] < AMP_RATIO_MIN * med_amp or item["amp"] > AMP_RATIO_MAX * med_amp:
                    raisons.append("amplitude_atypique")
                if corr < SEUIL_CORR_INVERSEE:
                    raisons.append("forme_inversee")

            seuil_angle = SEUIL_ANGLE_GRAVITE_BORD_DEG if est_bord else SEUIL_ANGLE_GRAVITE_INTERNE_DEG
            if item["angle_g"] > seuil_angle:
                raisons.append("angle_gravite_eleve")

            # 2. Règle combinée (évite de rejeter une vraie rep centrale légèrement différente)
            if n_cycles >= 3 and corr < SEUIL_CORR_FAIBLE:
                anomalie_secondaire = (
                    item["duree"] < 0.50 * med_duree
                    or item["duree"] > 1.80 * med_duree
                    or item["amp"] < 0.50 * med_amp
                    or item["amp"] > 2.00 * med_amp
                    or item["angle_g"] > SEUIL_ANGLE_GRAVITE_SOFT_DEG
                )
                if anomalie_secondaire:
                    raisons.append("forme_atypique_confirmee")
                else:
                    warnings.append("forme_variable")

            s, e = item["start"], item["end"]
            loc_conc_s = item["conc"][0] - s
            loc_conc_e = item["conc"][1] - s
            loc_exc_s = item["exc"][0] - s
            loc_exc_e = item["exc"][1] - s

            v_conc = item["v_p2"][loc_conc_s:loc_conc_e]
            v_exc = item["v_p2"][loc_exc_s:loc_exc_e]

            vmax_conc = float(np.max(np.abs(v_conc))) if len(v_conc) > 0 else 0.0
            vavg_conc = float(np.mean(np.abs(v_conc))) if len(v_conc) > 0 else 0.0
            t_exc_actif = float(np.sum(np.abs(v_exc) >= v_seuil) * dt)
            t_conc_actif = float(np.sum(np.abs(v_conc) >= v_seuil) * dt)
            t_pause = float((np.sum(np.abs(v_exc) < v_seuil) + np.sum(np.abs(v_conc) < v_seuil)) * dt)

            var_pc2 = float(np.var(pc2[s : e + 1]))
            var_pc3 = float(np.var(pc3[s : e + 1]))

            serie_temps = [
                {
                    "time": round(j * dt, 2),
                    "velocity": round(float(item["v_p2"][j]), 3),
                    "position": round(float(item["p_p2"][j] * facteur_pos), 2),
                    "signal": round(float(item["seg_pc1"][j]), 3),
                }
                for j in range(len(item["v_p2"]))
            ]

            rep_dict = {
                "cycle_index": idx + 1,
                "t_start": round(float(t[s]), 2),
                "t_end": round(float(t[e]), 2),
                "duration_s": round(item["duree"], 2),
                "amplitude": round(item["amp"], 1),
                "peak_velocity_concentric": round(vmax_conc, 3),
                "avg_velocity_concentric": round(vavg_conc, 3),
                "tempo_eccentric_s": round(t_exc_actif, 2),
                "tempo_concentric_s": round(t_conc_actif, 2),
                "pause_s": round(t_pause, 2),
                "stability_var_pc2": round(var_pc2, 3),
                "stability_var_pc3": round(var_pc3, 3),
                "shape_corr_median": round(corr, 3),
                "gravity_angle_deg": round(item["angle_g"], 1),
                "valid": len(raisons) == 0,
                "rejection_reasons": raisons,
                "warnings": warnings,
                "time_series": serie_temps,
            }

            if rep_dict["valid"]:
                reps_valides.append(rep_dict)
            else:
                reps_rejetees.append(rep_dict)

    # Synthèse de la série
    summary = {
        "reps_detected_total": len(pre_cycles),
        "reps_valid": len(reps_valides),
        "reps_rejected": len(reps_rejetees),
        "avg_amplitude": round(float(np.mean([r["amplitude"] for r in reps_valides])), 1) if reps_valides else 0.0,
        "avg_velocity_concentric": round(float(np.mean([r["avg_velocity_concentric"] for r in reps_valides])), 3) if reps_valides else 0.0,
        "peak_velocity_concentric": round(float(np.max([r["peak_velocity_concentric"] for r in reps_valides])), 3) if reps_valides else 0.0,
        "avg_tempo_eccentric_s": round(float(np.mean([r["tempo_eccentric_s"] for r in reps_valides])), 2) if reps_valides else 0.0,
        "avg_tempo_concentric_s": round(float(np.mean([r["tempo_concentric_s"] for r in reps_valides])), 2) if reps_valides else 0.0,
        "avg_stability_var_pc3": round(float(np.mean([r["stability_var_pc3"] for r in reps_valides])), 3) if reps_valides else 0.0,
        "velocity_loss_pct": (
            round(float((reps_valides[0]["avg_velocity_concentric"] - reps_valides[-1]["avg_velocity_concentric"])
                        / max(reps_valides[0]["avg_velocity_concentric"], 1e-6) * 100.0), 1)
            if len(reps_valides) >= 2 else 0.0
        ),
        "weight_kg": poids_kg,
        "volume_load_kg": round(float(poids_kg * len(reps_valides)), 1) if poids_kg is not None else None,
    }

    rapport = {
        "filename": nom_fichier,
        "processed_at": datetime.now(timezone.utc).isoformat(),
        "exercise": exercice,
        "weight_kg": poids_kg,
        "primary_sensor": capteur,
        "units": {"velocity": unite_vit, "position": unite_pos},
        "trim_window_s": {
            "method": trim_method,
            "raw_duration_s": round(float(df_50["Temps_s"].iloc[-1]), 2),
            "start_s": round(float(idx_trim_debut * dt), 2),
            "end_s": round(float(idx_trim_fin * dt), 2),
            "adaptive_threshold": round(float(seuil_trim_utilise), 2),
        },
        "heart_rate": stats_hr,
        "summary": summary,
        "reps_valid": reps_valides,
        "reps_rejected": reps_rejetees,
    }

    if output_json_dir:
        os.makedirs(output_json_dir, exist_ok=True)
        out_name = f"{os.path.splitext(nom_fichier)[0]}_continuous.json"
        out_path = os.path.join(output_json_dir, out_name)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(rapport, f, indent=2, ensure_ascii=False)
        rapport["output_json_path"] = out_path

    # Données internes optionnelles pour le tracé diagnostic
    rapport["_debug"] = {
        "t": t,
        "pc1": pc1,
        "score": score_trim,
        "v_p1": v_p1,
        "p_p1": p_p1 * facteur_pos,
        "tops": tops,
        "bottoms": bottoms,
        "anchor_type": anchor_type,
        "pre_cycles": pre_cycles,
        "cycle_median": cycle_median * facteur_pos if cycle_median is not None else None,
        "facteur_pos": facteur_pos,
    }
    return rapport


def sauvegarder_plot_diagnostic(rapport: dict, out_png_path: str):
    """Génère un graphique de contrôle (PC1, score_mouvement, Passe 1/2, cycles 50 pts vs médiane)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    dbg = rapport["_debug"]
    t = dbg["t"]
    facteur = dbg["facteur_pos"]
    unite_pos = rapport["units"]["position"]
    unite_vit = rapport["units"]["velocity"]

    fig, axes = plt.subplots(4, 1, figsize=(13, 12))
    fig.suptitle(
        f"CONTINU — {rapport['filename']} | {rapport['exercise']} ({rapport['primary_sensor']}) | "
        f"{rapport['summary']['reps_valid']} reps valides / {rapport['summary']['reps_rejected']} rejetées",
        fontweight="bold",
    )

    axes[0].plot(t, dbg["pc1"], color="#e74c3c", label=f"{rapport['primary_sensor']}_PC1")
    axes[0].set_title("1. Signal PC1 (après trimming grossier et ACP)")
    axes[0].legend(loc="upper right")
    axes[0].grid(True, linestyle=":", alpha=0.6)

    axes[1].plot(t, dbg["score"], color="#8e44ad", label="score_mouvement 3D")
    axes[1].axhline(SEUIL_SCORE_IMMOBILE, color="#27ae60", linestyle="--", label="Seuil repos")
    ancres = dbg["tops"] if dbg["anchor_type"] == "TOP" else dbg["bottoms"]
    autres = dbg["bottoms"] if dbg["anchor_type"] == "TOP" else dbg["tops"]
    if ancres:
        axes[1].plot(t[ancres], dbg["score"][ancres], "o", color="#27ae60", label=f"Ancres ({dbg['anchor_type']}, v=0)")
    if autres:
        axes[1].plot(t[autres], dbg["score"][autres], "x", color="#7f8c8d", label="Extremum milieu de rep")
    axes[1].set_title("2. Score de mouvement 3D pondéré et ancres recalées")
    axes[1].legend(loc="upper right")
    axes[1].grid(True, linestyle=":", alpha=0.6)

    axes[2].plot(t, dbg["p_p1"], color="#3498db", alpha=0.35, label="Position Passe 1 (passe-haut 0.2 Hz)")
    valid_starts = {round(r["t_start"], 2) for r in rapport["reps_valid"]}
    label_valide_ajoute = False
    for c in dbg["pre_cycles"]:
        t_seg = t[c["start"] : c["end"] + 1]
        is_valid = round(float(t[c["start"]]), 2) in valid_starts
        color = "#e67e22" if is_valid else "#95a5a6"
        lbl = None
        if is_valid and not label_valide_ajoute:
            lbl = "Passe 2 ZPUT (valide)"
            label_valide_ajoute = True
        axes[2].plot(t_seg, c["p_p2"] * facteur, color=color, linewidth=2.2, label=lbl)
    axes[2].set_title(f"3. Position Passe 1 vs Passe 2 ZPUT ({unite_pos}) — gris = rejeté")
    axes[2].set_ylabel(unite_pos)
    axes[2].legend(loc="upper right")
    axes[2].grid(True, linestyle=":", alpha=0.6)

    x_norm = np.linspace(0, 100, RESAMPLE_POINTS_FORME)
    for c in dbg["pre_cycles"]:
        is_valid = round(float(t[c["start"]]), 2) in valid_starts
        axes[3].plot(
            x_norm,
            c["forme_50"] * facteur,
            color="#3498db" if is_valid else "#e74c3c",
            alpha=0.55 if is_valid else 0.85,
            linestyle="-" if is_valid else "--",
        )
    if dbg["cycle_median"] is not None:
        axes[3].plot(x_norm, dbg["cycle_median"], color="#111111", linewidth=2.8, label="Cycle médian")
    axes[3].set_title(f"4. Contrôle qualité de forme (cycles rééchantillonnés à {RESAMPLE_POINTS_FORME} pts vs médiane)")
    axes[3].set_xlabel("Progression du cycle (%)")
    axes[3].set_ylabel(unite_pos)
    axes[3].legend(loc="upper right")
    axes[3].grid(True, linestyle=":", alpha=0.6)

    os.makedirs(os.path.dirname(out_png_path), exist_ok=True)
    plt.tight_layout()
    plt.savefig(out_png_path, dpi=120)
    plt.close(fig)
