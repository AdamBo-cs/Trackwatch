import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os

DOSSIER_SCRIPT = os.path.dirname(os.path.abspath(__file__))
NOM_FICHIER = 'Pecfly_20260717_110002_train.csv'
FICHIER_ENTREE = os.path.join(DOSSIER_SCRIPT, '02_donnees_traitees', NOM_FICHIER)

FREQUENCE = 50.0

nom_sans_extension = os.path.splitext(NOM_FICHIER)[0]
nom_fichier_sortie = f"{nom_sans_extension}_trimmed.csv"
FICHIER_SORTIE = os.path.join(DOSSIER_SCRIPT, '03_donnees_trimmed', nom_fichier_sortie)

# Paramètres de détection par template matching disjoint
TAILLE_FENETRE_SEC = 3.0
PAS_GLISSEMENT_SEC = 0.1
SEUIL_PERIODICITE = 0.85
SEUIL_ENERGIE_MIN = 0.5  # Filtre les fenêtres de repos à faible variance

if not os.path.exists(FICHIER_ENTREE):
    print(f"Fichier introuvable : {FICHIER_ENTREE}")
    exit()

df = pd.read_csv(FICHIER_ENTREE)

# Norme L2 pour rendre le score invariant à l'orientation de la montre
df['Magnitude_Acc'] = np.sqrt(df['Acc_X']**2 + df['Acc_Y']**2 + df['Acc_Z']**2)
df['Magnitude_Gyr'] = np.sqrt(df['Gyr_X']**2 + df['Gyr_Y']**2 + df['Gyr_Z']**2)

taille_fenetre_pts = int(TAILLE_FENETRE_SEC * FREQUENCE)
pas_glissement_pts = int(PAS_GLISSEMENT_SEC * FREQUENCE)
total_pts = len(df)

temps_stac = []
scores_stac = []

print(f"Lecture de : {NOM_FICHIER}")
print("Calcul du template matching (fenêtres disjointes)...")

def calculer_score_disjoint(signal, idx_ref):
    """Calcule la corrélation de Pearson maximale entre W_ref et toute fenêtre disjointe."""
    W_ref = signal[idx_ref : idx_ref + taille_fenetre_pts]

    if np.var(W_ref) < SEUIL_ENERGIE_MIN:
        return 0.0

    W_ref_centree = W_ref - np.mean(W_ref)
    energie_ref = np.sum(W_ref_centree**2)

    if energie_ref == 0:
        return 0.0

    max_pearson = 0.0

    for idx_test in range(0, total_pts - taille_fenetre_pts, pas_glissement_pts):
        # Exclut tout chevauchement avec W_ref
        if (idx_test + taille_fenetre_pts <= idx_ref) or (idx_test >= idx_ref + taille_fenetre_pts):
            W_test = signal[idx_test : idx_test + taille_fenetre_pts]
            W_test_centree = W_test - np.mean(W_test)
            energie_test = np.sum(W_test_centree**2)

            if energie_test == 0:
                continue

            covariance = np.sum(W_ref_centree * W_test_centree)
            pearson = covariance / np.sqrt(energie_ref * energie_test)

            if pearson > max_pearson:
                max_pearson = pearson

    return max_pearson

for debut in range(0, total_pts - taille_fenetre_pts, pas_glissement_pts):
    score_acc = calculer_score_disjoint(df['Magnitude_Acc'].values, debut)
    score_gyr = calculer_score_disjoint(df['Magnitude_Gyr'].values, debut)

    # Fusion capteurs : conserve la meilleure périodicité entre accéléromètre et gyroscope
    score_final = max(score_acc, score_gyr)

    temps_stac.append(df['Temps_s'].iloc[debut + taille_fenetre_pts // 2])
    scores_stac.append(score_final)

# Détection des bornes début/fin de série avec marge de sécurité de 0.5 s
scores_stac = np.array(scores_stac)
temps_stac = np.array(temps_stac)

zones_actives = np.where(scores_stac > SEUIL_PERIODICITE)[0]

if len(zones_actives) > 0:
    debut_serie_sec = max(0, temps_stac[zones_actives[0]] - 0.5)
    fin_serie_sec = min(df['Temps_s'].max(), temps_stac[zones_actives[-1]] + 0.5)

    print(f"Coupure détectée : de {debut_serie_sec:.1f}s à {fin_serie_sec:.1f}s")

    os.makedirs(os.path.dirname(FICHIER_SORTIE), exist_ok=True)

    df_rogne = df[(df['Temps_s'] >= debut_serie_sec) & (df['Temps_s'] <= fin_serie_sec)]
    df_rogne.to_csv(FICHIER_SORTIE, index=False)
    print(f"Fichier sauvegardé : {nom_fichier_sortie}")
else:
    print("Aucune périodicité forte détectée.")
    debut_serie_sec, fin_serie_sec = 0, df['Temps_s'].max()

fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(12, 10), sharex=True)
fig.canvas.manager.set_window_title(f'Template Matching - {nom_sans_extension}')

ax1.plot(df['Temps_s'], df['Magnitude_Acc'], color='#3498db')
ax1.axvline(x=debut_serie_sec, color='red', linestyle='--')
ax1.axvline(x=fin_serie_sec, color='red', linestyle='--')
ax1.set_title("Magnitude Accélération")

ax2.plot(df['Temps_s'], df['Magnitude_Gyr'], color='#2ecc71')
ax2.axvline(x=debut_serie_sec, color='red', linestyle='--')
ax2.axvline(x=fin_serie_sec, color='red', linestyle='--')
ax2.set_title("Magnitude Gyroscope")

ax3.plot(temps_stac, scores_stac, color='#e74c3c', linewidth=2, label="Score Pearson Fusionné")
ax3.axhline(y=SEUIL_PERIODICITE, color='green', linestyle=':', label="Threshold")
ax3.axvline(x=debut_serie_sec, color='red', linestyle='--')
ax3.axvline(x=fin_serie_sec, color='red', linestyle='--')
ax3.set_title("Score Périodicité unifié (Fenêtres disjointes)")
ax3.set_xlabel("Temps (s)")
ax3.legend()

plt.tight_layout()
plt.show()