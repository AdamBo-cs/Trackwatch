"""Exécution en ligne de commande du pipeline continu (post-séance).

Exemples :
    python run_continuous_batch.py
    python run_continuous_batch.py --input ../Data_pipeline/03_donnees_trimmed/Squat_20260720_122808_trimmed.csv --plot
"""
import argparse
import os
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_PC_DIR = os.path.dirname(SCRIPT_DIR)
if SERVER_PC_DIR not in sys.path:
    sys.path.insert(0, SERVER_PC_DIR)

from continuous_pipeline.continuous_zupt import process_continuous_file, sauvegarder_plot_diagnostic

DEFAULT_RAW_DIR = os.path.join(SCRIPT_DIR, "01_continuous_raw")
DEFAULT_OUT_DIR = os.path.join(SCRIPT_DIR, "02_continuous_processed")
DEFAULT_PLOT_DIR = os.path.join(SCRIPT_DIR, "03_continuous_plots")


def main():
    parser = argparse.ArgumentParser(description="Traitement post-séance des séries enregistrées en mode continu.")
    parser.add_argument("--input", type=str, default=None, help="Chemin d'un fichier CSV précis à analyser.")
    parser.add_argument("--raw-dir", type=str, default=DEFAULT_RAW_DIR, help="Dossier de CSV continus en entrée.")
    parser.add_argument("--out-dir", type=str, default=DEFAULT_OUT_DIR, help="Dossier de sortie JSON.")
    parser.add_argument("--plot", action="store_true", help="Génère aussi les graphiques PNG de diagnostic.")
    parser.add_argument("--exercise", type=str, default=None, help="Forcer le nom d'exercice (ex. Squat, Curlbiceps).")
    args = parser.parse_args()

    os.makedirs(args.raw_dir, exist_ok=True)
    os.makedirs(args.out_dir, exist_ok=True)

    if args.input:
        fichiers = [args.input]
    else:
        fichiers = sorted(
            os.path.join(args.raw_dir, f)
            for f in os.listdir(args.raw_dir)
            if f.endswith(".csv")
        )

    if not fichiers:
        print(f"Aucun fichier CSV trouvé dans {args.raw_dir}.")
        return

    for path in fichiers:
        nom = os.path.basename(path)
        print(f"\n[CONTINU] Traitement de : {nom}")
        try:
            rapport = process_continuous_file(path, output_json_dir=args.out_dir, exercice_force=args.exercise)
            s = rapport["summary"]
            print(
                f"  Exercice: {rapport['exercise']} ({rapport['primary_sensor']}) | "
                f"Reps valides: {s['reps_valid']}/{s['reps_detected_total']} "
                f"(rejetées: {s['reps_rejected']}) | "
                f"V_moy: {s['avg_velocity_concentric']} {rapport['units']['velocity']} | "
                f"Amp: {s['avg_amplitude']} {rapport['units']['position']} | "
                f"VL: {s['velocity_loss_pct']}%"
            )
            if rapport["heart_rate"]["samples"] > 0:
                hr = rapport["heart_rate"]
                print(f"  Cardio: moy {hr['mean_bpm']} bpm (min {hr['min_bpm']} / max {hr['max_bpm']})")

            for r in rapport["reps_rejected"]:
                print(
                    f"  [REJET] cycle #{r['cycle_index']} ({r['t_start']}s-{r['t_end']}s) -> "
                    f"{', '.join(r['rejection_reasons'])}"
                )

            if args.plot:
                os.makedirs(DEFAULT_PLOT_DIR, exist_ok=True)
                png_path = os.path.join(DEFAULT_PLOT_DIR, f"{os.path.splitext(nom)[0]}_diag.png")
                sauvegarder_plot_diagnostic(rapport, png_path)
                print(f"  Plot sauvegardé : {png_path}")
        except Exception as e:
            print(f"  Erreur : {e}")


if __name__ == "__main__":
    main()
