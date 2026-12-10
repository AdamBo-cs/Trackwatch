import json
import os
import re
import numpy as np
import pandas as pd

DOSSIER_SCRIPT = os.path.dirname(os.path.abspath(__file__))
DOSSIER_ENTREE = os.path.join(DOSSIER_SCRIPT, '03_donnees_trimmed')
DOSSIER_SORTIE = os.path.join(DOSSIER_SCRIPT, '04_donnees_tensor_devinexo')

os.makedirs(DOSSIER_SORTIE, exist_ok=True)

# Paramètres de fenêtrage glissant (4 s avec 80 % de recouvrement)
FREQUENCE = 50.0
TAILLE_FENETRE_SEC = 4.0
CHEVAUCHEMENT_POURCENT = 0.8

# Paramètres de séparation train / validation au niveau des séries (zéro fuite)
VAL_RATIO = 0.2
RANDOM_SEED = 42

COLONNES_CAPTEURS = ['Acc_X', 'Acc_Y', 'Acc_Z', 'Gyr_X', 'Gyr_Y', 'Gyr_Z']

taille_fenetre_pts = int(round(TAILLE_FENETRE_SEC * FREQUENCE))
pas_avancement_pts = int(round(taille_fenetre_pts * (1.0 - CHEVAUCHEMENT_POURCENT)))


def extraire_cle_groupe(nom_fichier):
    """Regroupe les segments issus d'un même enregistrement (ex. Nothing_*_1 et *_2)."""
    match = re.search(r'(\d{8}_\d{6})', nom_fichier)
    if match:
        return match.group(1)
    return os.path.splitext(nom_fichier)[0]


def extraire_fenetres(chemin_csv):
    """Découpe un fichier CSV en fenêtres glissantes de taille (taille_fenetre_pts, 6)."""
    df = pd.read_csv(chemin_csv)
    donnees = df[COLONNES_CAPTEURS].values
    fenetres = []
    for debut in range(0, len(donnees) - taille_fenetre_pts + 1, pas_avancement_pts):
        fin = debut + taille_fenetre_pts
        fenetres.append(donnees[debut:fin, :])
    return fenetres


def main():
    print(f"Fenêtre : {taille_fenetre_pts} points ({TAILLE_FENETRE_SEC}s)")
    print(f"Pas     : {pas_avancement_pts} points ({pas_avancement_pts / FREQUENCE}s)")
    print(f"Split   : {int((1 - VAL_RATIO) * 100)}% train / {int(VAL_RATIO * 100)}% validation par série (seed={RANDOM_SEED})\n")

    if not os.path.exists(DOSSIER_ENTREE):
        print(f"Erreur : le dossier {DOSSIER_ENTREE} n'existe pas.")
        return

    fichiers_csv = sorted(f for f in os.listdir(DOSSIER_ENTREE) if f.endswith('.csv'))
    if not fichiers_csv:
        print(f"Aucun fichier CSV trouvé dans {DOSSIER_ENTREE}.")
        return

    # 1. Lecture et filtrage des fichiers contenant au moins une fenêtre complète
    series_par_classe = {}
    fichiers_ignores = 0

    for fichier in fichiers_csv:
        label = fichier.split('_')[0]
        chemin = os.path.join(DOSSIER_ENTREE, fichier)
        fenetres = extraire_fenetres(chemin)

        if not fenetres:
            fichiers_ignores += 1
            continue

        cle_groupe = extraire_cle_groupe(fichier)
        series_par_classe.setdefault(label, {}).setdefault(cle_groupe, []).append({
            'filename': fichier,
            'label': label,
            'fenetres': fenetres,
        })

    if not series_par_classe:
        print("Aucune fenêtre valide extraite.")
        return

    # Ordre alphabétique déterministe des classes (aligné avec SignalProcessor.kt)
    classes_triees = sorted(series_par_classe.keys())
    dictionnaire_classes = {nom: idx for idx, nom in enumerate(classes_triees)}

    # 2. Split stratifié par classe au niveau des groupes/séries
    rng = np.random.default_rng(RANDOM_SEED)

    X_train_list, Y_train_list = [], []
    X_val_list, Y_val_list, val_series_ids_list = [], [], []
    train_series_meta = []
    val_series_meta = []

    train_groupes_verif = set()
    val_groupes_verif = set()
    val_series_counter = 0

    print(f"{'Classe':<28} | {'Séries Train':>12} | {'Fen. Train':>10} | {'Séries Val':>10} | {'Fen. Val':>8}")
    print("-" * 80)

    for label in classes_triees:
        class_id = dictionnaire_classes[label]
        groupes = list(series_par_classe[label].keys())
        rng.shuffle(groupes)

        if len(groupes) >= 2:
            nb_val = max(1, int(round(len(groupes) * VAL_RATIO)))
            nb_val = min(nb_val, len(groupes) - 1)
            groupes_val = sorted(groupes[:nb_val])
            groupes_train = sorted(groupes[nb_val:])
        else:
            print(f"Attention : la classe '{label}' n'a qu'une seule série, placée en train uniquement.")
            groupes_val = []
            groupes_train = groupes

        nb_series_train_cls = 0
        nb_fen_train_cls = 0
        nb_series_val_cls = 0
        nb_fen_val_cls = 0

        for grp in groupes_train:
            train_groupes_verif.add((label, grp))
            for serie in series_par_classe[label][grp]:
                n_w = len(serie['fenetres'])
                X_train_list.extend(serie['fenetres'])
                Y_train_list.extend([class_id] * n_w)
                train_series_meta.append({
                    'filename': serie['filename'],
                    'label': label,
                    'class_id': class_id,
                    'num_windows': n_w,
                })
                nb_series_train_cls += 1
                nb_fen_train_cls += n_w

        for grp in groupes_val:
            val_groupes_verif.add((label, grp))
            for serie in series_par_classe[label][grp]:
                n_w = len(serie['fenetres'])
                X_val_list.extend(serie['fenetres'])
                Y_val_list.extend([class_id] * n_w)
                val_series_ids_list.extend([val_series_counter] * n_w)
                val_series_meta.append({
                    'series_id': val_series_counter,
                    'filename': serie['filename'],
                    'label': label,
                    'class_id': class_id,
                    'num_windows': n_w,
                })
                val_series_counter += 1
                nb_series_val_cls += 1
                nb_fen_val_cls += n_w

        print(f"{label:<28} | {nb_series_train_cls:>12} | {nb_fen_train_cls:>10} | {nb_series_val_cls:>10} | {nb_fen_val_cls:>8}")

    # Vérification stricte de l'absence de fuite entre train et validation
    assert train_groupes_verif.isdisjoint(val_groupes_verif), "Fuite de données détectée entre train et validation."

    X_train = np.array(X_train_list, dtype=np.float32)
    Y_train = np.array(Y_train_list, dtype=np.int64)
    X_val = np.array(X_val_list, dtype=np.float32)
    Y_val = np.array(Y_val_list, dtype=np.int64)
    val_series_ids = np.array(val_series_ids_list, dtype=np.int64)

    print("-" * 80)
    print(f"Fichiers trop courts ignorés (< {TAILLE_FENETRE_SEC}s) : {fichiers_ignores}")
    print(f"X_train : {X_train.shape} | Y_train : {Y_train.shape} ({len(train_series_meta)} séries)")
    print(f"X_val   : {X_val.shape} | Y_val   : {Y_val.shape} ({len(val_series_meta)} séries jamais vues)")

    # 3. Sauvegarde des tenseurs et métadonnées
    np.save(os.path.join(DOSSIER_SORTIE, 'X_train.npy'), X_train)
    np.save(os.path.join(DOSSIER_SORTIE, 'Y_train.npy'), Y_train)
    np.save(os.path.join(DOSSIER_SORTIE, 'X_val.npy'), X_val)
    np.save(os.path.join(DOSSIER_SORTIE, 'Y_val.npy'), Y_val)
    np.save(os.path.join(DOSSIER_SORTIE, 'val_series_ids.npy'), val_series_ids)

    with open(os.path.join(DOSSIER_SORTIE, 'classes_map.json'), 'w', encoding='utf-8') as f:
        json.dump(dictionnaire_classes, f, indent=4)

    with open(os.path.join(DOSSIER_SORTIE, 'val_series_meta.json'), 'w', encoding='utf-8') as f:
        json.dump(val_series_meta, f, indent=4)

    with open(os.path.join(DOSSIER_SORTIE, 'train_series_meta.json'), 'w', encoding='utf-8') as f:
        json.dump(train_series_meta, f, indent=4)

    print(f"\nDataset sauvegardé dans '{DOSSIER_SORTIE}'.")


if __name__ == "__main__":
    main()
