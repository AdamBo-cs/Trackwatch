import os
import json
import numpy as np
import pandas as pd
from scipy.interpolate import interp1d
from scipy.signal import butter, filtfilt
from scipy.integrate import cumulative_trapezoid
from datetime import datetime, timezone

from .database import SessionLocal
from .models import Workout, Exercise, Set

# Paramètres biomécaniques ZPUT par exercice (à compléter depuis Radar_chart/integration.py)
PARAMETRES_BIOMECA = {
    "Squat": {
        "capteur": "Acc", "hauteur_min": 3, "distance_sec": 1.2, "chute_min": 2.5,
        "seuil_variance": 0.2, "duree_pause_sec": 0.8, "seuil_amp": 0.15, "phase_1": "excentrique",
        "trim_variance_threshold": 1.0, "trim_window_sec": 2.0
    },
    "Benchpress": {
        "capteur": "Acc", "hauteur_min": 4.0, "distance_sec": 1.2, "chute_min": 2.0,
        "seuil_variance": 0.15, "duree_pause_sec": 0.8, "seuil_amp": 0.15, "phase_1": "excentrique",
        "trim_variance_threshold": 1.0, "trim_window_sec": 2.0
    },
    "Defaut": {
        "capteur": "Gyr", "hauteur_min": 2.0, "distance_sec": 1.0, "chute_min": 1.5,
        "seuil_variance": 0.05, "duree_pause_sec": 0.5, "seuil_amp": 0.10, "phase_1": "excentrique",
        "trim_variance_threshold": 0.5, "trim_window_sec": 2.0
    }
}

FREQUENCE_CIBLE = 50.0
FREQUENCE_COUPURE_FILTRE = 10.0

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JSON_OUT_DIR = os.path.join(BASE_DIR, "Data_pipeline", "02_donnees_traitees")
os.makedirs(JSON_OUT_DIR, exist_ok=True)


def filtrer_et_interpoler(df):
    """Rééchantillonne le signal brut à 50 Hz et applique un filtre passe-bas Butterworth d'ordre 4."""
    t0 = df['Timestamp'].min()
    df_acc = df[df['SensorType'] == 1].groupby('Timestamp', as_index=False).mean()
    df_gyro = df[df['SensorType'] == 4].groupby('Timestamp', as_index=False).mean()

    df_acc['Time_s'] = (df_acc['Timestamp'] - t0) / 1000.0
    df_gyro['Time_s'] = (df_gyro['Timestamp'] - t0) / 1000.0

    t_max = min(df_acc['Time_s'].max(), df_gyro['Time_s'].max())
    temps_parfait = np.arange(0, t_max, 1.0 / FREQUENCE_CIBLE)

    def interp(df_cap, t_cible):
        return (
            interp1d(df_cap['Time_s'], df_cap['X'], kind='linear', fill_value="extrapolate")(t_cible),
            interp1d(df_cap['Time_s'], df_cap['Y'], kind='linear', fill_value="extrapolate")(t_cible),
            interp1d(df_cap['Time_s'], df_cap['Z'], kind='linear', fill_value="extrapolate")(t_cible)
        )

    acc_x, acc_y, acc_z = interp(df_acc, temps_parfait)
    gyr_x, gyr_y, gyr_z = interp(df_gyro, temps_parfait)

    def filtrer(donnees):
        b, a = butter(4, FREQUENCE_COUPURE_FILTRE / (0.5 * FREQUENCE_CIBLE), btype='low', analog=False)
        return filtfilt(b, a, donnees)

    df_propre = pd.DataFrame({
        'Temps_s': temps_parfait,
        'Acc_X': filtrer(acc_x), 'Acc_Y': filtrer(acc_y), 'Acc_Z': filtrer(acc_z),
        'Gyr_X': filtrer(gyr_x), 'Gyr_Y': filtrer(gyr_y), 'Gyr_Z': filtrer(gyr_z)
    })

    # Colonnes PC simplifiées (projection directe sur X, Y, Z en attendant l'ACP complète)
    df_propre['Acc_PC1'] = df_propre['Acc_X']
    df_propre['Acc_PC2'] = df_propre['Acc_Y']
    df_propre['Acc_PC3'] = df_propre['Acc_Z']

    df_propre['Gyr_PC1'] = df_propre['Gyr_X']
    df_propre['Gyr_PC2'] = df_propre['Gyr_Y']
    df_propre['Gyr_PC3'] = df_propre['Gyr_Z']

    df_propre['Magnitude_Acc'] = np.sqrt(df_propre['Acc_X']**2 + df_propre['Acc_Y']**2 + df_propre['Acc_Z']**2)
    return df_propre


def heuristique_trimming(df, threshold, window_sec):
    """Rogne le début et la fin du signal hors zone d'activité (variance glissante)."""
    window_pts = int(window_sec * FREQUENCE_CIBLE)
    variance_acc = df['Magnitude_Acc'].rolling(window=window_pts, center=True).var().fillna(0)

    zones_actives = np.where(variance_acc > threshold)[0]

    if len(zones_actives) > 0:
        debut = max(0, zones_actives[0] - window_pts)
        fin = min(len(df) - 1, zones_actives[-1] + window_pts)
        return df.iloc[debut:fin].copy().reset_index(drop=True)
    return df.copy()


def detecteur_pics_et_silences(signal, seuil_hauteur, distance_pts, chute_min):
    """Détecte les pics par hystérésis (seuil de hauteur, distance min et chute min)."""
    pics = []
    max_val = -float('inf')
    max_pos = -1
    en_montee = True
    dernier_pic_pos = -distance_pts

    for i in range(1, len(signal)):
        val = signal[i]
        if en_montee:
            if val > max_val:
                max_val = val
                max_pos = i
            elif val <= max_val - chute_min:
                en_montee = False
                if max_val >= seuil_hauteur and (max_pos - dernier_pic_pos) >= distance_pts:
                    pics.append(max_pos)
                    dernier_pic_pos = max_pos
        else:
            if val > signal[i - 1]:
                en_montee = True
                max_val = val
                max_pos = i
    if en_montee and max_val >= seuil_hauteur and (max_pos - dernier_pic_pos) >= distance_pts:
        pics.append(max_pos)
    return pics


def detecter_zones_immobiles(signal, seuil_variance=0.1, duree_min_sec=0.5):
    """Repère les fenêtres de faible variance servant d'ancres de vitesse nulle."""
    fenetre_pts = int(duree_min_sec * FREQUENCE_CIBLE)
    ancres_silence = []
    for i in range(0, len(signal) - fenetre_pts, fenetre_pts // 2):
        morceau = signal[i : i + fenetre_pts]
        if np.var(morceau) < seuil_variance:
            ancres_silence.append(i + fenetre_pts // 2)
    return ancres_silence


def detecter_tops_bottoms_amplitude(amplitude, seuil_amp):
    """Segmente la courbe de position en sommets (TOP) et creux (BOTTOM) avec seuil d'amplitude."""
    tops, bottoms = [], []
    max_val = min_val = amplitude[0]
    max_pos = min_pos = 0
    etat = None

    for i in range(1, len(amplitude)):
        val = amplitude[i]
        if etat is None:
            if val >= min_val + seuil_amp:
                etat = 'MONTEE'
                max_val, max_pos = val, i
                bottoms.append(min_pos)
            elif val <= max_val - seuil_amp:
                etat = 'DESCENTE'
                min_val, min_pos = val, i
                tops.append(max_pos)
            else:
                if val > max_val: max_val, max_pos = val, i
                if val < min_val: min_val, min_pos = val, i
        elif etat == 'MONTEE':
            if val > max_val:
                max_val, max_pos = val, i
            elif val <= max_val - seuil_amp:
                tops.append(max_pos)
                etat = 'DESCENTE'
                min_val, min_pos = val, i
        elif etat == 'DESCENTE':
            if val < min_val:
                min_val, min_pos = val, i
            elif val >= min_val + seuil_amp:
                bottoms.append(min_pos)
                etat = 'MONTEE'
                max_val, max_pos = val, i

    if etat == 'MONTEE': tops.append(max_pos)
    elif etat == 'DESCENTE': bottoms.append(min_pos)
    return tops, bottoms


def process_workout(file_path: str, nom_fichier: str):
    """Exécute le pipeline complet (filtrage, ZPUT 2 passes) et persiste les résultats en BDD et JSON."""
    print(f"[SERVICES] Début de l'analyse ZPUT pour : {nom_fichier}")

    df_raw = pd.read_csv(file_path)
    if 'SensorType' not in df_raw.columns:
        print("Fichier invalide : colonne SensorType absente.")
        return

    exercice_extrait = nom_fichier.split('_')[0]
    params = PARAMETRES_BIOMECA.get(exercice_extrait, PARAMETRES_BIOMECA["Defaut"])

    df = filtrer_et_interpoler(df_raw)
    df = heuristique_trimming(df, params["trim_variance_threshold"], params["trim_window_sec"])

    # Passe 1 : intégration par segments entre ancres pour détecter les répétitions
    prefixe = params["capteur"]
    pc1 = df[f'{prefixe}_PC1'].values
    pc1 = pc1 - pc1[0]
    dt = 1.0 / FREQUENCE_CIBLE
    t = df['Temps_s'].values

    dist_pts = int(params["distance_sec"] * FREQUENCE_CIBLE)
    pics = detecteur_pics_et_silences(pc1, params["hauteur_min"], dist_pts, params["chute_min"])
    ancres_silence = detecter_zones_immobiles(pc1, params["seuil_variance"], params["duree_pause_sec"])
    ancres = sorted(list(set([0] + list(pics) + list(ancres_silence) + [len(pc1) - 1])))

    v_corr = np.zeros(len(pc1))
    for i in range(len(ancres) - 1):
        idx_d, idx_f = ancres[i], ancres[i + 1]
        seg = pc1[idx_d:idx_f + 1]
        if len(seg) < 2: continue
        v_brute = cumulative_trapezoid(seg, dx=dt, initial=0)
        derive_v = np.linspace(v_brute[0], v_brute[-1], len(seg))
        v_corr[idx_d:idx_f + 1] = v_brute - derive_v
    p1_decouverte = cumulative_trapezoid(v_corr, dx=dt, initial=0)

    tops, bottoms = detecter_tops_bottoms_amplitude(p1_decouverte, params.get("seuil_amp", 0.1))
    events = [(idx, 'TOP') for idx in tops] + [(idx, 'BOTTOM') for idx in bottoms]
    events.sort(key=lambda x: x[0])

    reps = []
    if len(events) >= 3:
        for i in range(0, len(events) - 2, 2):
            e1, e2, e3 = events[i], events[i + 1], events[i + 2]
            if e1[1] != e2[1] and e2[1] != e3[1]:
                seg1 = (e1[0], e2[0])
                seg2 = (e2[0], e3[0])
                if params["phase_1"] == "excentrique":
                    reps.append({'exc': seg1, 'conc': seg2})
                else:
                    reps.append({'conc': seg1, 'exc': seg2})

    # Passe 2 : ré-intégration top-to-top par répétition, export JSON et écriture BDD
    db = SessionLocal()

    workout = Workout(
        name=f"Séance {exercice_extrait}",
        volume_load=0,
        readiness_score=85.0
    )
    db.add(workout)
    db.commit()
    db.refresh(workout)

    exercise = Exercise(
        workout_id=workout.id,
        name=exercice_extrait,
        muscle_group="Global"
    )
    db.add(exercise)
    db.commit()
    db.refresh(exercise)

    facteur_pos = 100 if prefixe == "Acc" else np.degrees(1)

    for i, rep in enumerate(reps):
        idx_exc_start, idx_exc_end = rep['exc']
        idx_conc_start, idx_conc_end = rep['conc']

        idx_start_rep = min(idx_exc_start, idx_conc_start)
        idx_end_rep = max(idx_exc_end, idx_conc_end)

        seg_acc = pc1[idx_start_rep : idx_end_rep + 1]
        N_seg = len(seg_acc)

        # Correction linéaire de la dérive sur la vitesse puis sur la position (ZPUT)
        v_brute = cumulative_trapezoid(seg_acc, dx=dt, initial=0)
        derive_v = np.linspace(v_brute[0], v_brute[-1], N_seg)
        v_propre = v_brute - derive_v

        p_brute = cumulative_trapezoid(v_propre, dx=dt, initial=0)
        derive_p = np.linspace(p_brute[0], p_brute[-1], N_seg)
        p_propre = p_brute - derive_p

        amp = np.max(np.abs(p_propre)) * facteur_pos

        loc_conc_start = idx_conc_start - idx_start_rep
        loc_conc_end = idx_conc_end - idx_start_rep
        v_conc_segment = v_propre[loc_conc_start:loc_conc_end]
        vmax_conc = np.max(np.abs(v_conc_segment)) if len(v_conc_segment) > 0 else 0
        v_avg_conc = np.mean(np.abs(v_conc_segment)) if len(v_conc_segment) > 0 else 0

        json_filename = f"{nom_fichier}_set_{i + 1}.json"
        json_path = os.path.join(JSON_OUT_DIR, json_filename)

        time_series = []
        for j in range(len(v_propre)):
            time_series.append({
                "time": round(j * dt, 2),
                "velocity": round(v_propre[j], 2),
                "force": round(seg_acc[j] * 100, 0)
            })

        with open(json_path, "w") as f:
            json.dump(time_series, f)

        # Valeurs par défaut en attendant le parsing des métadonnées du nom de fichier
        n_set = Set(
            exercise_id=exercise.id,
            set_number=i + 1,
            weight=100.0,
            reps=1,
            avg_velocity_concentric=round(v_avg_conc, 2),
            peak_velocity=round(vmax_conc, 2),
            avg_amplitude=round(amp, 1),
            stability_variance_pc3=0.1,
            json_data_path=json_filename
        )
        db.add(n_set)

    db.commit()
    db.close()

    print(f"[SERVICES] Analyse terminée et sauvegardée en BDD ({len(reps)} répétitions détectées)")
