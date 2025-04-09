import pandas as pd

# Pfad und Encoding aus deiner Config
CSV_PATH = "data/bereinigte_daten/immobilien/alle_immo_angereichert.csv"
CSV_ENCODING = "utf-8"

# CSV einlesen
df = pd.read_csv(CSV_PATH, encoding=CSV_ENCODING)

# Kategorielle Variablen auswählen (Typ object und category)
categorical_cols = df.select_dtypes(include=['object', 'category']).columns

# Anzahl der einzigartigen Ausprägungen pro kategorialer Variable
unique_counts = df[categorical_cols].nunique()

print("Anzahl der Ausprägungen in den kategorialen Variablen:")
print(unique_counts)
