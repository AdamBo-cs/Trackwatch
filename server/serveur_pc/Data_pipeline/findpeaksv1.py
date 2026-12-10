import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os

DOSSIER_SCRIPT = os.path.dirname(os.path.abspath(__file__))
DOSSIER = '03_donnees_trimmed'
FICHIER = 'Barbellrow_20260718_151903_trimmed.csv'

CHEMIN_COMPLET = os.path.join(DOSSIER_SCRIPT, DOSSIER, FICHIER)
FREQUENCE = 50.0
COLONNE_CIBLE = 'Acc_X'

# Seuils de détection de pics par hystérésis
SEUIL_HAUTEUR = 3
DISTANCE_SEC = 1
CHUTE_MIN = 8


def detecteur_pics_embarque(signal, seuil_hauteur, distance_pts, chute_min):
    """Détecteur de pics en O(N) par machine à états (conçu pour portage embarqué)."""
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

    return pics


if __name__ == "__main__":
    if not os.path.exists(CHEMIN_COMPLET):
        print(f"Erreur : fichier introuvable -> {CHEMIN_COMPLET}")
    else:
        df = pd.read_csv(CHEMIN_COMPLET)

        if 'Magnitude_Acc' not in df.columns:
            df['Magnitude_Acc'] = np.sqrt(df['Acc_X']**2 + df['Acc_Y']**2 + df['Acc_Z']**2)
        if 'Magnitude_Gyr' not in df.columns:
            df['Magnitude_Gyr'] = np.sqrt(df['Gyr_X']**2 + df['Gyr_Y']**2 + df['Gyr_Z']**2)

        signal = df[COLONNE_CIBLE].values
        temps = df['Temps_s'].values

        distance_pts = int(DISTANCE_SEC * FREQUENCE)
        index_pics = detecteur_pics_embarque(signal, SEUIL_HAUTEUR, distance_pts, CHUTE_MIN)
        nombre_reps = len(index_pics)

        print("\n" + "=" * 40)
        print(f"Fichier analysé : {FICHIER}")
        print(f"Canal utilisé   : {COLONNE_CIBLE}")
        print(f"Répétitions     : {nombre_reps}")
        print("=" * 40 + "\n")

        plt.figure(figsize=(12, 5))
        plt.title(f"Détection de pics - {COLONNE_CIBLE} ({nombre_reps} répétitions)")
        plt.plot(temps, signal, label=f"Signal {COLONNE_CIBLE}", color="#3498db")
        plt.plot(temps[index_pics], signal[index_pics], "x", color="#e74c3c", markersize=12, markeredgewidth=3, label="Pics validés")
        plt.axhline(y=SEUIL_HAUTEUR, color="green", linestyle="--", alpha=0.5, label=f"Seuil hauteur ({SEUIL_HAUTEUR})")

        plt.xlabel("Temps (s)")
        plt.ylabel("Amplitude")
        plt.legend()
        plt.grid(True, linestyle='--', alpha=0.6)
        plt.tight_layout()
        plt.show()