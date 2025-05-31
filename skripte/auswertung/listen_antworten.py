import os
import glob
import ast
import numpy as np
import pandas as pd
import config

def process_files():
    # Rekursives Suchen nach allen Dateien, die mit 'listen_antworten' beginnen
    pattern = os.path.join(config.RESULTS_ROOT, '**', 'listen_antworten*')
    files = glob.glob(pattern, recursive=True)

    if not files:
        print(f"Keine Dateien gefunden mit Pattern {pattern}")
        return

    for filepath in files:
        print(f"\nVerarbeite Datei: {filepath}")
        # Einlesen der CSV-Datei
        df = pd.read_csv(filepath)

        # Überprüfen, ob die erste Spalte 'surrogate_id' ist und eine zweite Spalte existiert
        spalten = df.columns.tolist()
        if len(spalten) < 2 or spalten[0] != 'surrogate_id':
            print(f"Unerwartetes Spaltenformat in {filepath}: {spalten}")
            continue

        liste_spalte = spalten[1]  # z.B. 'response_abc'

        # Umwandeln des Strings in eine echte Python-Liste
        df[liste_spalte] = df[liste_spalte].apply(ast.literal_eval)

        stats = []
        for _, row in df.iterrows():
            sid = row['surrogate_id']
            werte_liste = row[liste_spalte]
            werte = np.array(werte_liste, dtype=float)

            mean   = np.mean(werte)
            median = np.median(werte)
            std    = np.std(werte)
            span   = np.max(werte) - np.min(werte)

            stats.append({
                'surrogate_id': sid,
                'mean': mean,
                'median': median,
                'std': std,
                'range': span
            })

        # DataFrame aus Statistik-Liste
        df_stats = pd.DataFrame(stats)
        df_stats.sort_values('range', ascending=False, inplace=True)
        df_stats = df_stats.round(0).astype(int)

        # --- Speichern der vollständigen Metriken unter RESULTS_OUTPUT_ROOT ---
        rel_path = os.path.relpath(filepath, config.RESULTS_ROOT)
        rel_dir = os.path.dirname(rel_path)
        output_dir = os.path.join(config.RESULTS_OUTPUT_ROOT, rel_dir)
        os.makedirs(output_dir, exist_ok=True)

        base_name = os.path.splitext(os.path.basename(filepath))[0]
        output_file_full = os.path.join(
            output_dir,
            f"{config.METRIC_PREFIX_LISTEN}{base_name}.csv"
        )
        df_stats.to_csv(output_file_full, index=False)
        print(f"Vollständige Metriken gespeichert in {output_file_full}")

        # --- Speichern der aggregierten Metriken ---
        df_aggr = df_stats[['surrogate_id', 'mean', 'median']]
        input_dir = os.path.dirname(filepath)
        output_file_aggr = os.path.join(
            input_dir,
            f"{config.METRIC_PREFIX_LISTEN}{base_name}.csv"
        )
        df_aggr.to_csv(output_file_aggr, index=False)
        print(f"Aggregierte Metriken gespeichert in {output_file_aggr}")

if __name__ == '__main__':
    process_files()
