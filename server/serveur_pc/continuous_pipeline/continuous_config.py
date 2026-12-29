"""Configuration partagée pour le pipeline continu (post-séance)."""

FREQUENCE_CIBLE = 50.0
FREQUENCE_COUPURE_PASSE_BAS = 10.0
FREQUENCE_COUPURE_PASSE_HAUT_PASSE1 = 0.2

# Détection d'immobilité 3D (score_mouvement)
SCORE_WIN_SEC = 0.25
SEUIL_VAR_ACC = 0.2
SEUIL_DEV_GRAVITE = 0.5
SEUIL_MOY_GYR = 0.3
SEUIL_SCORE_IMMOBILE = 2.5
TRIM_SMOOTH_WIN_SEC = 2.0
TRIM_ADAPTIVE_RATIO = 0.35
MAX_PAUSE_INTRA_SERIE_SEC = 5.0
MARGE_TRIM_SEC = 0.8

# ACP robuste : quantile maximal de score_mouvement inclus dans le fit (exclut les chocs de rackage)
PCA_SCORE_QUANTILE_MAX = 95.0

# Recalage fin (snapping) et resserrage des plats de repos aux bornes des cycles
SNAPPING_WINDOW_SEC = 0.2
FRAC_VIT_DEMARRAGE_CYCLE = 0.12

# Choix de l'ancre (TOP/BOTTOM) : écart d'angle gravité minimal pour trancher par l'orientation
SEUIL_DIFF_ANGLE_ANCRE_DEG = 20.0

# Hystérésis adaptative en Passe 1 (évite les faux extrema sur les ralentissements proches de l'échec)
PASSE1_ADAPT_AMP_RATIO = 0.35

# Contrôle qualité des cycles (conservateur : évite de supprimer de vraies répétitions)
RESAMPLE_POINTS_FORME = 50
SEUIL_CORR_INVERSEE = 0.0
SEUIL_CORR_FAIBLE = 0.40
DUREE_RATIO_MIN = 0.35
DUREE_RATIO_MAX = 2.50
AMP_RATIO_MIN = 0.30
AMP_RATIO_MAX = 3.00
SEUIL_ANGLE_GRAVITE_BORD_DEG = 40.0
SEUIL_ANGLE_GRAVITE_INTERNE_DEG = 60.0
SEUIL_ANGLE_GRAVITE_SOFT_DEG = 35.0
GRAVITE = 9.81

# Paramètres par exercice (alignés sur Radar_chart/integration.py)
PARAMETRES_CONTINU = {
    "Squat": {
        "capteur": "Acc", "seuil_amp": 0.15, "phase_1": "excentrique",
        "poids_acc": 0.85, "poids_gyr": 0.15,
    },
    "Benchpress": {
        "capteur": "Acc", "seuil_amp": 0.15, "phase_1": "excentrique",
        "poids_acc": 0.85, "poids_gyr": 0.15,
    },
    "Inclinedbenchpress": {
        "capteur": "Acc", "seuil_amp": 0.15, "phase_1": "excentrique",
        "poids_acc": 0.85, "poids_gyr": 0.15,
    },
    "Militarypress": {
        "capteur": "Acc", "seuil_amp": 0.10, "phase_1": "concentrique",
        "poids_acc": 0.80, "poids_gyr": 0.20,
    },
    "Barbellrow": {
        "capteur": "Acc", "seuil_amp": 0.10, "phase_1": "concentrique",
        "poids_acc": 0.80, "poids_gyr": 0.20,
    },
    "Onearmdumbellrow": {
        "capteur": "Acc", "seuil_amp": 0.10, "phase_1": "concentrique",
        "poids_acc": 0.75, "poids_gyr": 0.25,
    },
    "Latpulldown": {
        "capteur": "Acc", "seuil_amp": 0.15, "phase_1": "concentrique",
        "poids_acc": 0.80, "poids_gyr": 0.20,
    },
    "RDL": {
        "capteur": "Acc", "seuil_amp": 0.10, "phase_1": "concentrique",
        "poids_acc": 0.75, "poids_gyr": 0.25,
    },
    "Curlbiceps": {
        "capteur": "Gyr", "seuil_amp": 0.20, "phase_1": "concentrique",
        "poids_acc": 0.20, "poids_gyr": 0.80,
    },
    "Overheadtricepsextension": {
        "capteur": "Gyr", "seuil_amp": 0.15, "phase_1": "concentrique",
        "poids_acc": 0.25, "poids_gyr": 0.75,
    },
    "Underhandtricepsextension": {
        "capteur": "Gyr", "seuil_amp": 0.15, "phase_1": "concentrique",
        "poids_acc": 0.25, "poids_gyr": 0.75,
    },
    "Pecfly": {
        "capteur": "Gyr", "seuil_amp": 0.15, "phase_1": "concentrique",
        "poids_acc": 0.25, "poids_gyr": 0.75,
    },
    "Reardelt": {
        "capteur": "Gyr", "seuil_amp": 0.20, "phase_1": "concentrique",
        "poids_acc": 0.25, "poids_gyr": 0.75,
    },
    "Lateralraise": {
        "capteur": "Gyr", "seuil_amp": 0.15, "phase_1": "concentrique",
        "poids_acc": 0.25, "poids_gyr": 0.75,
    },
    "Hipthrust": {
        "capteur": "Gyr", "seuil_amp": 0.15, "phase_1": "excentrique",
        "poids_acc": 0.40, "poids_gyr": 0.60,
    },
    "Defaut": {
        "capteur": "Acc", "seuil_amp": 0.12, "phase_1": "excentrique",
        "poids_acc": 0.50, "poids_gyr": 0.50,
    },
}


def resoudre_exercice(nom_fichier: str) -> str:
    """Extrait le nom d'exercice depuis un nom de fichier standard ou CONTINUOUS_<EXO>_..."""
    base = nom_fichier.replace(".csv", "")
    morceaux = base.split("_")
    candidat = morceaux[1] if morceaux[0].upper() == "CONTINUOUS" and len(morceaux) > 1 else morceaux[0]
    for cle in PARAMETRES_CONTINU:
        if cle.lower() == candidat.lower():
            return cle
    return "Defaut"


def extraire_poids_kg(nom_fichier: str):
    """Extrait la charge en kg depuis un nom de fichier contenant _<POIDS>KG (ex. _80KG, _12.5KG)."""
    import re
    m = re.search(r"_(\d+(?:\.\d+)?)KG(?=[_.]|$)", nom_fichier, flags=re.IGNORECASE)
    if not m:
        return None
    val = float(m.group(1))
    return int(val) if val.is_integer() else val
