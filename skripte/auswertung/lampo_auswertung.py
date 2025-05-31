import pandas as pd
import ast
import math
from collections import Counter
import numpy as np


# === Hilfsfunktionen ===
def make_response_odd(response_list):
    """Entfernt das letzte Element, wenn die Liste gerade ist."""
    return response_list[:-1] if len(response_list) % 2 == 0 else response_list

def get_consensus(response_list):
    counts = Counter(response_list)
    return 'A' if counts['A'] > counts['B'] else 'B' if counts['B'] > counts['A'] else None

def assign_score_from_consensus(df, target):
    df['score'] = df['consensus'].apply(lambda x: 1 if x == "A" else 0)
    score_df = df.groupby('surrogate_id')['score'].sum().reset_index()
    score_df.rename(columns={'score': f'score_{target}'}, inplace=True)
    return score_df

def map_score_to_class_dynamic(score, n_classes):
    return math.ceil((score + n_classes) / 2)

def class_to_price_range(c, step=250):
    low, high = c * step, (c + 1) * step
    return f"[{low}, {high}]" if c == 0 else f"]{low}, {high}]"

def estimate_price(row, step=250):
    c, score = row['class'], row['score_diff']
    low, high = c * step, (c + 1) * step
    return high if score % 2 != 0 else (low + high) / 2

# =====================================================
# === Daten einlesen und vorbereiten ===
# =====================================================
def load_and_prepare(filepath):
    df = pd.read_csv(filepath)
    df['response'] = df['response'].apply(ast.literal_eval)
    df['response'] = df['response'].apply(make_response_odd)
    df['consensus'] = df['response'].apply(get_consensus)
    return df

df_A = load_and_prepare("data/immobilienschätzungen/llm/gpt-4o-mini/lampo_A.csv")
df_B = load_and_prepare("data/immobilienschätzungen/llm/gpt-4o-mini/lampo_B.csv")


# =====================================================
# Preis anhand der Klassen mit Konsens bestimmen
# =====================================================

# === Scores berechnen ===
score_df_A = assign_score_from_consensus(df_A, "A")
score_df_B = assign_score_from_consensus(df_B, "B")

# === Klassenzahl und Minimal-ID je surrogate_id ===
df_all = pd.concat([df_A, df_B], ignore_index=True)
n_classes_df = df_all.groupby('surrogate_id')['class_id'].nunique().reset_index(name='n_classes')
class_id_min_df = df_all.groupby('surrogate_id')['class_id'].min().reset_index(name='class_id_min')

# === Scoring & Klassenzuweisung ===
df_scores = (
    score_df_A.merge(score_df_B, on='surrogate_id', how='outer').fillna(0)
    .merge(n_classes_df, on='surrogate_id')
    .merge(class_id_min_df, on='surrogate_id')
)

df_scores['score_diff'] = df_scores['score_A'] - df_scores['score_B']
df_scores['class'] = df_scores.apply(
    lambda row: map_score_to_class_dynamic(row['score_diff'], row['n_classes']), axis=1
)
df_scores['class_global'] = df_scores['class'] + df_scores['class_id_min']

# === Preisschätzung ===
df_scores['price_range'] = df_scores['class_global'].apply(class_to_price_range)
df_scores['price_estimate'] = df_scores.apply(
    lambda row: estimate_price({'class': row['class_global'], 'score_diff': row['score_diff']}), axis=1
)

# === Vorschau ===
print(df_scores.head(10))

# =====================================================
# Exakten Preis anhand der Modellunsicherheit ermitteln
# =====================================================
def compute_exact_price_estimate(df, n_classes_df, class_id_min_df, target, step=250, ):
    df = df.copy()
    df['response'] = df['response'].apply(make_response_odd)
    df['n_A'] = df['response'].apply(lambda r: r.count(target))

    agg = df.groupby('surrogate_id').agg(
        total_A=('n_A', 'sum'),
        total_entries=('response', lambda x: sum(len(r) for r in x))
    ).reset_index()

    agg['ratio_A'] = agg['total_A'] / agg['total_entries']

    # Klasseninformation mergen
    agg = (
        agg
        .merge(n_classes_df, on='surrogate_id')
        .merge(class_id_min_df, on='surrogate_id')
    )

    # Globale Preisberechnung (kontinuierlich, korrekt gerundet)
    agg['price_estimate'] = ((agg['class_id_min'] + agg['ratio_A'] * agg['n_classes']) * step).round().astype(int)


    return agg[['surrogate_id', 'price_estimate']]


exact_A = compute_exact_price_estimate(df_A, n_classes_df, class_id_min_df, "A")
exact_B = compute_exact_price_estimate(df_B, n_classes_df, class_id_min_df, "B")

exact_mean = (
    exact_A.rename(columns={'price_estimate': 'price_A'})
    .merge(exact_B.rename(columns={'price_estimate': 'price_B'}), on='surrogate_id')
)

exact_mean['price_estimate_exact'] = exact_mean[['price_A', 'price_B']].mean(axis=1).round().astype(int)

# =====================================================
# === Schätzungen speichern
# =====================================================
df_scores = df_scores.merge(
    exact_mean[['surrogate_id', 'price_estimate_exact']], on='surrogate_id'
)

# === Nur Preisschätzungen anzeigen ===
df_selected = df_scores[['surrogate_id', 'price_estimate', 'price_estimate_exact']]
print(df_selected.head(10))

df_selected.to_csv("data/immobilienschätzungen/llm/gpt-4o-mini/lampo_final.csv", index=False)


# =====================================================
# Plots
# =====================================================
import matplotlib.pyplot as plt

# === Grenzfälle analysieren ===
only_A = df_scores[df_scores['score_A'] == df_scores['n_classes']]
only_B = df_scores[df_scores['score_B'] == df_scores['n_classes']]

print(f"Anzahl surrogate_ids mit NUR A-Antworten: {len(only_A)}")
print(f"Anzahl surrogate_ids mit NUR B-Antworten: {len(only_B)}")





# === Prompt-Bias Analyse: Konsensvergleich A→B vs B→A (semantisch korrekt) ===

# 1. Konsens extrahieren und umbenennen
df_A_cons = df_A[['surrogate_id', 'class_id', 'consensus']].copy()
df_A_cons.rename(columns={'consensus': 'cons_A_first'}, inplace=True)

df_B_cons = df_B[['surrogate_id', 'class_id', 'consensus']].copy()
df_B_cons.rename(columns={'consensus': 'cons_B_first'}, inplace=True)

# 2. Paare zusammenführen
df_bias = df_A_cons.merge(df_B_cons, on=['surrogate_id', 'class_id'])

# 3. Korrekte Bias-Kennzeichnung (inhaltlich konsistent = A vs B stimmt mit B vs A überein)
df_bias['consistent'] = (
    (df_bias['cons_A_first'] == 'A') & (df_bias['cons_B_first'] == 'B')
) | (
    (df_bias['cons_A_first'] == 'B') & (df_bias['cons_B_first'] == 'A')
)

df_bias['bias'] = (~df_bias['consistent']).astype(int)

# 4. Richtung des Prompt-Bias (semantisch widersprüchlich)
df_bias['bias_direction'] = df_bias.apply(
    lambda row: 'A→A' if row['cons_A_first'] == 'A' and row['cons_B_first'] == 'A'
    else 'B→B' if row['cons_A_first'] == 'B' and row['cons_B_first'] == 'B'
    else 'Konsistent',
    axis=1
)

# 5. Ergebnisse anzeigen
bias_rate = df_bias['bias'].mean()
print(f"Anteil mit Prompt-Bias (semantisch widersprüchlich): {bias_rate:.2%}")
print("\nVerteilung der Bias-Richtung (bei Bias):")
print(df_bias[df_bias['bias'] == 1]['bias_direction'].value_counts())

# 6. Plot: Richtung des Prompt-Bias (nur bei widersprüchlichen Fällen)
import seaborn as sns
import matplotlib.pyplot as plt


plt.figure(figsize=(5, 4))
sns.countplot(
    x=df_bias['bias'].map({0: 'Konsistent', 1: 'Inkonsistent'}),
    palette=['#4CAF50', '#F44336']
)
plt.title("")  # Titel entfernen
plt.xlabel("Antworten", fontsize=14)  # Größere X-Achsenbeschriftung
plt.ylabel("Anzahl Vergleichspaare", fontsize=14)  # Größere Y-Achsenbeschriftung
# Tick-Labels für X- und Y-Achse größer
plt.xticks(fontsize=12)
plt.yticks(fontsize=12)

plt.tight_layout()
plt.show()

















# === Weitere Daten einlesen ===
base_data_path = "data/bereinigte_daten/immobilien/alle_immo_angereichert.csv"
class_repr_path = "skripte/modelle/llm/prompts/prompt_templates/class_repr_lampo.csv"

df_base = pd.read_csv(base_data_path)[['surrogate_id', 'preis']]
df_class_repr = pd.read_csv(class_repr_path).rename(columns={'price_class': 'class_id'})

# 1. Nur konsistente Antworten auswerten
df_eval = df_bias[df_bias['bias'] == 0].copy()

# 2. Preis für Wohnung A (base_id) zuordnen
df_eval = df_eval.merge(
    df_base.rename(columns={'surrogate_id': 'surrogate_base', 'preis': 'preis_A'}),
    left_on='surrogate_id', right_on='surrogate_base', how='left'
)

# 3. Preis für Wohnung B (über class_id → surrogate_id)
df_eval = df_eval.merge(
    df_class_repr[['class_id', 'surrogate_id']].rename(columns={'surrogate_id': 'surrogate_B'}),
    on='class_id', how='left'
)

df_eval = df_eval.merge(
    df_base.rename(columns={'surrogate_id': 'surrogate_B', 'preis': 'preis_B'}),
    on='surrogate_B', how='left'
)

# 4. Entscheidung korrekt?
def is_price_decision_correct(row):
    if row['cons_A_first'] == 'A':
        return row['preis_A'] > row['preis_B']
    elif row['cons_A_first'] == 'B':
        return row['preis_B'] > row['preis_A']
    return False  # sollte bei konsistenten nicht vorkommen

df_eval['correct'] = df_eval.apply(is_price_decision_correct, axis=1)

# 5. Ergebnis anzeigen
accuracy = df_eval['correct'].mean()
total = len(df_eval)
correct = df_eval['correct'].sum()
print(f"\n🎯 Korrekte Preisvergleiche bei konsistenten Prompts: {accuracy:.2%} ({correct} von {total})")
















import matplotlib.pyplot as plt

# 1. Inkonstistente Fälle herausfiltern
df_uncertain = df_bias[df_bias['bias'] == 1].copy()

# 2. Preise zuordnen (analog zu vorher)
df_uncertain = df_uncertain.merge(
    df_base.rename(columns={'surrogate_id': 'surrogate_base', 'preis': 'preis_A'}),
    left_on='surrogate_id', right_on='surrogate_base', how='left'
)

df_uncertain = df_uncertain.merge(
    df_class_repr[['class_id', 'surrogate_id']].rename(columns={'surrogate_id': 'surrogate_B'}),
    on='class_id', how='left'
)

df_uncertain = df_uncertain.merge(
    df_base.rename(columns={'surrogate_id': 'surrogate_B', 'preis': 'preis_B'}),
    on='surrogate_B', how='left'
)

# 3. Absoluten Preisunterschied berechnen
df_uncertain['preis_diff_abs'] = (df_uncertain['preis_A'] - df_uncertain['preis_B']).abs()

# 4. Histogramm plotten
plt.figure(figsize=(8, 4))
plt.hist(df_uncertain['preis_diff_abs'], bins=30, edgecolor='black')
plt.xlabel("Absoluter Preisunterschied (CHF)")
plt.ylabel("Anzahl Vergleiche")
plt.title("Unsichere Antworten (bias == 1): Preisunterschied A vs. B")
plt.grid(axis='y')
plt.tight_layout()
plt.show()
