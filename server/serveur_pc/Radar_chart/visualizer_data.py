import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os

DOSSIER_SCRIPT = os.path.dirname(os.path.abspath(__file__))
NOM_DOSSIER = '04_data_ACP'
NOM_FICHIER = 'Onearmdumbellrow_20260722_140538_trimmed_acp.csv'
CHEMIN_COMPLET = os.path.join(DOSSIER_SCRIPT, NOM_DOSSIER, NOM_FICHIER)

if not os.path.exists(CHEMIN_COMPLET):
    print(f"Erreur : le fichier {CHEMIN_COMPLET} n'existe pas.")
    exit()

print(f"Chargement de {NOM_FICHIER}...")
df = pd.read_csv(CHEMIN_COMPLET)

df['Magnitude_Acc'] = np.sqrt(df['Acc_X']**2 + df['Acc_Y']**2 + df['Acc_Z']**2)
df['Magnitude_Gyr'] = np.sqrt(df['Gyr_X']**2 + df['Gyr_Y']**2 + df['Gyr_Z']**2)

fig, axes = plt.subplots(8, 1, figsize=(14, 16), sharex=True)
fig.canvas.manager.set_window_title(f'Visualisation Complète - {NOM_FICHIER}')

graphiques = [
    ('Acc_PC1', '#e74c3c', 'Accélération PC1'),
    ('Acc_PC2', '#2ecc71', 'Accélération PC2'),
    ('Acc_PC3', '#3498db', 'Accélération PC3'),
    ('Gyr_PC1', '#f39c12', 'Gyroscope PC1'),
    ('Gyr_PC2', '#9b59b6', 'Gyroscope PC2'),
    ('Gyr_PC3', '#1abc9c', 'Gyroscope PC3'),
    ('Magnitude_Acc', '#c0392b', 'Magnitude Accélération (Globale)'),
    ('Magnitude_Gyr', '#8e44ad', 'Magnitude Gyroscope (Globale)')
]

for ax, (colonne, couleur, titre) in zip(axes, graphiques):
    ax.plot(df['Temps_s'], df[colonne], color=couleur, linewidth=1.5)
    ax.text(0.01, 0.85, titre, transform=ax.transAxes, fontsize=10, fontweight='bold',
            bbox=dict(facecolor='white', alpha=0.8, edgecolor='none', pad=2))
    ax.grid(True, linestyle='--', alpha=0.6)
    ax.set_ylabel("")

axes[-1].set_xlabel("Temps (secondes)", fontsize=12, fontweight='bold')

plt.tight_layout()
print("Affichage des courbes.")
plt.show()