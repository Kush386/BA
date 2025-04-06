import os
import re
import pandas as pd
import csv
import config

def normalize_link(link_value: str) -> str:
    """
    Beispielhafte Normalisierungsfunktion für Links:
    - in Kleinbuchstaben umwandeln
    - führende und abschließende Leerzeichen entfernen
    (Du kannst hier beliebig erweitern, z.B. "www." entfernen, trailing Slash entfernen etc.)
    """
    if not isinstance(link_value, str):
        link_value = str(link_value) if link_value else ""
    link_value = link_value.strip().lower()
    return link_value

def read_all_files(base_path):
    """
    Liest alle CSV-Dateien aus allen Unterordnern des Basisverzeichnisses ein,
    die im Set ALLOWED_FILES definiert sind. Bereinigt Spaltennamen, String-Werte und
    normalisiert die Link-Spalte. Gibt ein einzelnes DataFrame zurück.
    """
    all_dfs = []
    for root, dirs, files in os.walk(base_path):
        folder_name = os.path.basename(root)
        for file in files:
            if file in config.ALLOWED_FILES:
                file_path = os.path.join(root, file)
                try:
                    df = pd.read_csv(
                        file_path, 
                        encoding="utf-8", 
                        delimiter=",",
                        on_bad_lines="skip"
                    )
                    # Spaltennamen bereinigen
                    df.columns = [col.strip().strip("'").lower() for col in df.columns]
                    # Alle String-Werte bereinigen
                    for col in df.columns:
                        if df[col].dtype == object:
                            df[col] = df[col].apply(lambda x: x.strip().strip("'") if isinstance(x, str) else x)
                    # Link-Spalte normalisieren, falls vorhanden
                    if 'link' in df.columns:
                        df['link'] = df['link'].apply(normalize_link)

                    # Spalte 'start' hinzufügen (Name des aktuellen Ordners)
                    df['start'] = folder_name
                    all_dfs.append(df)
                except Exception as e:
                    print(f"Fehler beim Einlesen von {file_path}: {e}")

    if all_dfs:
        return pd.concat(all_dfs, ignore_index=True)
    else:
        return pd.DataFrame()

def find_inconsistent_entries(df):
    """
    Ermittelt alle Link-Gruppen, in denen 
      - preis, 
      - fläche und 
      - zimmer 
    jeweils mehr als 1 unique Wert haben (also 2 oder mehr).
    """
    if 'link' not in df.columns:
        print("Die Spalte 'link' wurde nicht gefunden. Verfügbare Spalten:", df.columns.tolist())
        return pd.DataFrame()
    
    inconsistent_entries = []
    for link, group in df.groupby('link'):
        # Prüft, ob es für jede Spalte mind. 2 verschiedene Werte in der gesamten Gruppe gibt
        if (group['preis'].nunique() > 1 and 
            group['fläche'].nunique() > 1 and 
            group['zimmer'].nunique() > 1):
            inconsistent_entries.append(group)
    if inconsistent_entries:
        return pd.concat(inconsistent_entries, ignore_index=True)
    else:
        return pd.DataFrame()

def compute_mode_price_per_link(df):
    """
    Berechnet für jeden Link den am häufigsten vorkommenden Preis (Modus)
    und übernimmt den zugehörigen Wert (erste Zeile mit diesem Preis) 
    aus den Spalten 'fläche' und 'zimmer'.

    Gibt einen DataFrame mit 'link', 'preis', 'fläche' und 'zimmer' zurück.
    """
    df.loc[:, 'preis'] = pd.to_numeric(df['preis'], errors='coerce')
    mode_list = []
    for link, group in df.groupby('link'):
        mode_series = group['preis'].mode()
        if not mode_series.empty:
            mode_price = mode_series.iloc[0]
            mode_rows = group[group['preis'] == mode_price]
            first_row = mode_rows.iloc[0]
            flaeche_value = first_row.get('fläche', None)
            zimmer_value = first_row.get('zimmer', None)
        else:
            mode_price = None
            flaeche_value = None
            zimmer_value = None
        mode_list.append({
            "link": link,
            "preis": mode_price,
            "fläche": flaeche_value,
            "zimmer": zimmer_value
        })
    return pd.DataFrame(mode_list)

def update_export_data():
    """
    Liest die Datei alle_immo_angereichert.csv (Datengrundlage) und die Datei
    richtige_eintraege.csv ein. Für jeden Datensatz (jeden Link) aus den richtigen Einträgen
    wird in der Exportdatei geprüft, ob ALLE DREI Werte (Preis, Fläche, Zimmeranzahl) 
    abweichen. Nur dann wird angepasst. Weicht nur eine oder zwei Spalten ab, passiert NICHTS.

    Ergebnis wird in OUTPUT_ENRICHED gespeichert (utf-8, quoting=QUOTE_ALL).
    """
    try:
        df_export = pd.read_csv(config.DATENGRUNDLAGE_EXPORT, encoding="utf-8", delimiter=",")
    except Exception as e:
        print(f"Fehler beim Einlesen von {config.DATENGRUNDLAGE_EXPORT}: {e}")
        return
    
    try:
        df_richtige = pd.read_csv(config.OUTPUT_MODE_PRICE, encoding="utf-8", delimiter=",")
    except Exception as e:
        print(f"Fehler beim Einlesen von {config.OUTPUT_MODE_PRICE}: {e}")
        return

    # Normalisiere die "link"-Spalte
    df_export["link"] = df_export["link"].apply(normalize_link)
    df_richtige["link"] = df_richtige["link"].apply(normalize_link)

    total_changes = 0

    # Iteriere über alle Zeilen in df_richtige
    for idx, row in df_richtige.iterrows():
        link = row["link"]
        mask = (df_export["link"] == link)
        if mask.sum() == 0:
            print(f"Link {link}: nicht in Export-Datei gefunden.")
            continue

        # 'richtiger' Wert aus df_richtige
        try:
            new_preis = float(row["preis"]) if row["preis"] not in [None, "", "nan"] else None
        except Exception:
            new_preis = None
        try:
            new_flaeche = float(row["fläche"]) if row["fläche"] not in [None, "", "nan"] else None
        except Exception:
            new_flaeche = None
        try:
            new_zimmer = float(row["zimmer"]) if row["zimmer"] not in [None, "", "nan"] else None
        except Exception:
            new_zimmer = None

        for j in df_export[mask].index:
            # Alte Werte aus df_export
            try:
                old_preis = float(df_export.at[j, "preis"]) if df_export.at[j, "preis"] not in [None, "", "nan"] else None
            except Exception:
                old_preis = None
            try:
                old_flaeche = float(df_export.at[j, "fläche"]) if df_export.at[j, "fläche"] not in [None, "", "nan"] else None
            except Exception:
                old_flaeche = None
            try:
                old_zimmer = float(df_export.at[j, "zimmeranzahl"]) if df_export.at[j, "zimmeranzahl"] not in [None, "", "nan"] else None
            except Exception:
                old_zimmer = None

            # Prüfe, ob ALLE DREI Spalten abweichen:
            # (Der Einfachheit halber vergleichen wir "ungleich" direkt, 
            #  aber Achtung bei None-Werten!)
            all_three_diff = (
                old_preis   is not None and new_preis   is not None and old_preis   != new_preis   and
                old_flaeche is not None and new_flaeche is not None and old_flaeche != new_flaeche and
                old_zimmer  is not None and new_zimmer  is not None and old_zimmer  != new_zimmer
            )

            if all_three_diff:
                print(f"Link {link}: ALLE 3 Spalten weichen ab -> aktualisiere Zeile {j}")
                # Jetzt werden alle Werte neu gesetzt
                df_export.at[j, "preis"] = new_preis
                df_export.at[j, "fläche"] = new_flaeche
                df_export.at[j, "zimmeranzahl"] = new_zimmer
                total_changes += 1
            else:
                print(f"Link {link}, Zeile {j}: weicht NICHT in allen 3 Spalten ab, keine Änderung.")

    if total_changes == 0:
        print("Keine Zeilen gefunden, in denen ALLE 3 Spalten abweichen – keine Änderungen vorgenommen.")
    else:
        print(f"Insgesamt wurden {total_changes} Zeilen geändert (alle 3 Spalten).")

    # Speichere das aktualisierte DataFrame
    try:
        df_export.to_csv(config.OUTPUT_ENRICHED, index=False, encoding="utf-8", quoting=csv.QUOTE_ALL)
        print(f"Das aktualisierte alle_immo_angereichert.csv wurde in '{config.OUTPUT_ENRICHED}' gespeichert.")
    except Exception as e:
        print(f"Fehler beim Speichern von {config.OUTPUT_ENRICHED}: {e}")

def main():
    all_inconsistent_dfs = []
    all_mode_price_dfs = []

    # Verarbeitung der Basisverzeichnisse getrennt
    for base_path in config.BASE_PATHS:
        # Extrahiere das Jahr (z.B. "2024" oder "2025") aus dem Verzeichnisnamen
        year = base_path.split("_")[-1]
        
        df = read_all_files(base_path)
        if df.empty:
            print(f"Keine Daten gefunden in {base_path}.")
            continue
        
        # Ermitteln inkonsistenter Einträge (Gruppenebene!)
        inconsistent_df = find_inconsistent_entries(df)
        if not inconsistent_df.empty:
            inconsistent_df['year'] = year
            all_inconsistent_dfs.append(inconsistent_df)
        else:
            print(f"Keine inkonsistenten Einträge in {base_path} gefunden.")
        
        # Links, die in den inkonsistenten Einträgen vorkommen
        inconsistent_links = set(inconsistent_df['link'].unique()) if not inconsistent_df.empty else set()
        if not inconsistent_links:
            print(f"Keine inkonsistenten Links in {base_path} gefunden, Preis-Modus wird nicht erstellt für {year}.")
            continue

        df_filtered = df[df['link'].isin(inconsistent_links)]
        mode_price_df = compute_mode_price_per_link(df_filtered)
        mode_price_df['year'] = year
        all_mode_price_dfs.append(mode_price_df)
    
    # Ergebnisse zusammenführen und in gemeinsame Dateien schreiben
    if all_inconsistent_dfs:
        combined_inconsistent_df = pd.concat(all_inconsistent_dfs, ignore_index=True)
        combined_inconsistent_df.rename(columns={'start': 'Start'}, inplace=True)
        combined_inconsistent_df.to_csv(
            config.OUTPUT_INCONSISTENT, 
            index=False, 
            encoding="utf-8", 
            quoting=csv.QUOTE_ALL
        )
        print(f"Inkonsistente Einträge wurden in '{config.OUTPUT_INCONSISTENT}' gespeichert.")
    else:
        print("Keine inkonsistenten Einträge gefunden.")
    
    if all_mode_price_dfs:
        combined_mode_price_df = pd.concat(all_mode_price_dfs, ignore_index=True)
        combined_mode_price_df.to_csv(
            config.OUTPUT_MODE_PRICE, 
            index=False, 
            encoding="utf-8", 
            quoting=csv.QUOTE_ALL
        )
        print(f"Die Modus-Preise (mit zugehöriger fläche, zimmer und Jahr) wurden in '{config.OUTPUT_MODE_PRICE}' gespeichert.")
    else:
        print("Keine Preis-Modus-Datei erstellt.")
    
    # Aktualisiere die Exportdatei basierend auf den "richtigen" Einträgen.
    # Nur Zeilen, bei denen alle 3 Spalten abweichen, werden geändert.
    update_export_data()

if __name__ == "__main__":
    main()
