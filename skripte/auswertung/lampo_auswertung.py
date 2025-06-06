import pandas as pd
import ast
import math
from collections import Counter
import numpy as np

# =====================================================
# === Hilfsfunktionen ===
# =====================================================

def make_response_odd(response_list):
    return response_list[:-1] if len(response_list) % 2 == 0 else response_list

def get_consensus(response_list):
    counts = Counter(response_list)
    return 'A' if counts['A'] > counts['B'] else 'B' if counts['B'] > counts['A'] else None

def assign_unweighted_consistency_scores(df_A, df_B):
    df_A_cons = df_A[['surrogate_id', 'class_id', 'consensus']].copy()
    df_A_cons.rename(columns={'consensus': 'cons_A_first'}, inplace=True)

    df_B_cons = df_B[['surrogate_id', 'class_id', 'consensus']].copy()
    df_B_cons.rename(columns={'consensus': 'cons_B_first'}, inplace=True)

    df_pair = df_A_cons.merge(df_B_cons, on=['surrogate_id', 'class_id'])

    def compute_score(group):
        score = 0
        for row in group.itertuples(index=False):
            if row.cons_A_first == 'A' and row.cons_B_first == 'B':
                score += 1
            elif row.cons_A_first == 'B' and row.cons_B_first == 'A':
                score -= 1
        return pd.Series({'score_unweighted': score, 'n_classes': len(group)})

    return df_pair.groupby('surrogate_id').apply(compute_score).reset_index()

def map_score_to_class_dynamic(score, n_classes):
    return math.ceil((score + n_classes) / 2)

def estimate_price(row, step=250):
    c, score = row['class'], row['score']
    low, high = c * step, (c + 1) * step
    return high if score % 2 != 0 else (low + high) / 2


def compute_exact_price_estimate(df, n_classes_df, class_id_min_df, target, step=250):
    df = df.copy()
    df['response'] = df['response'].apply(make_response_odd)
    df['n_A'] = df['response'].apply(lambda r: r.count(target))

    agg = df.groupby('surrogate_id').agg(
        total_A=('n_A', 'sum'),
        total_entries=('response', lambda x: sum(len(r) for r in x))
    ).reset_index()

    agg['ratio_A'] = agg['total_A'] / agg['total_entries']

    agg = (
        agg
        .merge(n_classes_df, on='surrogate_id')
        .merge(class_id_min_df, on='surrogate_id')
    )

    agg['price_estimate_exact'] = ((agg['class_id_min'] + agg['ratio_A'] * agg['n_classes']) * step).round().astype(int)

    return agg[['surrogate_id', 'price_estimate_exact']]

# =====================================================
# === Daten einlesen und vorbereiten ===
# =====================================================

def load_and_prepare(filepath):
    df = pd.read_csv(filepath)
    df['response'] = df['response'].apply(ast.literal_eval)
    df['response'] = df['response'].apply(make_response_odd)
    df['consensus'] = df['response'].apply(get_consensus)
    return df

df_A = load_and_prepare("data/immobilienschätzungen/lampo/lampo_A.csv")
df_B = load_and_prepare("data/immobilienschätzungen/lampo/lampo_B.csv")

print(df_A.head())

# === Hilfstabellen
class_id_min_df = df_A.groupby('surrogate_id')['class_id'].min().reset_index(name='class_id_min')
n_classes_df = df_A.groupby('surrogate_id')['class_id'].nunique().reset_index(name='n_classes')

# =====================================================
# === (1) Ungewichtete Variante
# =====================================================

score_df_unweighted = assign_unweighted_consistency_scores(df_A, df_B)
df_unweighted = score_df_unweighted.merge(class_id_min_df, on='surrogate_id')

df_unweighted['class'] = df_unweighted.apply(
    lambda row: map_score_to_class_dynamic(row['score_unweighted'], row['n_classes']), axis=1
)
df_unweighted['class_global'] = df_unweighted['class'] + df_unweighted['class_id_min']
df_unweighted['price_estimate_unweighted'] = df_unweighted.apply(
    lambda row: estimate_price({'class': row['class_global'], 'score': row['score_unweighted']}), axis=1
)

# =====================================================
# === (2) Regressionsbasierte Variante
# =====================================================

exact_A = compute_exact_price_estimate(df_A, n_classes_df, class_id_min_df, target="A")
exact_B = compute_exact_price_estimate(df_B, n_classes_df, class_id_min_df, target="B")
exact_mean = exact_A.rename(columns={'price_estimate_exact': 'price_A'}).merge(
    exact_B.rename(columns={'price_estimate_exact': 'price_B'}), on='surrogate_id'
)
exact_mean['price_estimate_exact'] = exact_mean[['price_A', 'price_B']].mean(axis=1).round().astype(int)

# =====================================================
# === Endgültige Zusammenführung & Export
# =====================================================

df_final = (
    df_unweighted[['surrogate_id', 'price_estimate_unweighted']]
    .merge(exact_mean[['surrogate_id', 'price_estimate_exact']], on='surrogate_id')
)

df_final.to_csv("data/immobilienschätzungen/llm/gpt-4o-mini/lampo_final_clean.csv", index=False)
print(df_final.head())





# =====================================================
# Plots & Bias-Analyse (angepasst für ungewichtete Methode)
# =====================================================

import matplotlib.pyplot as plt
import seaborn as sns

# === Grenzfälle analysieren: Nur A- oder nur B-Antworten ===
only_A = df_unweighted[df_unweighted['score_unweighted'] == df_unweighted['n_classes']]
only_B = df_unweighted[df_unweighted['score_unweighted'] == -df_unweighted['n_classes']]

print(f"Anzahl surrogate_ids mit NUR A-Antworten: {len(only_A)}")
print(f"Anzahl surrogate_ids mit NUR B-Antworten: {len(only_B)}")

# === Prompt-Bias Analyse: Konsensvergleich A→B vs B→A ===

df_A_cons = df_A[['surrogate_id', 'class_id', 'consensus']].copy()
df_A_cons.rename(columns={'consensus': 'cons_A_first'}, inplace=True)

df_B_cons = df_B[['surrogate_id', 'class_id', 'consensus']].copy()
df_B_cons.rename(columns={'consensus': 'cons_B_first'}, inplace=True)

df_bias = df_A_cons.merge(df_B_cons, on=['surrogate_id', 'class_id'])

# Konsistenz prüfen (semantisch gegenteilig = konsistent)
df_bias['consistent'] = (
    (df_bias['cons_A_first'] == 'A') & (df_bias['cons_B_first'] == 'B')
) | (
    (df_bias['cons_A_first'] == 'B') & (df_bias['cons_B_first'] == 'A')
)

df_bias['bias'] = (~df_bias['consistent']).astype(int)

df_bias['bias_direction'] = df_bias.apply(
    lambda row: 'A→A' if row['cons_A_first'] == 'A' and row['cons_B_first'] == 'A'
    else 'B→B' if row['cons_A_first'] == 'B' and row['cons_B_first'] == 'B'
    else 'Konsistent',
    axis=1
)

# Übersicht der Inkonsistenzen
bias_rate = df_bias['bias'].mean()
print(f"Anteil mit Prompt-Bias (semantisch widersprüchlich): {bias_rate:.2%}")
print("\nVerteilung der Bias-Richtung (bei Bias):")
print(df_bias[df_bias['bias'] == 1]['bias_direction'].value_counts())

# Plot der Konsistenz
plt.figure(figsize=(5, 4))
sns.countplot(
    x=df_bias['bias'].map({0: 'Konsistent', 1: 'Inkonsistent'}),
    palette=['#4CAF50', '#F44336']
)
plt.xlabel("Antworten", fontsize=14)
plt.ylabel("Anzahl Vergleichspaare", fontsize=14)
plt.xticks(fontsize=12)
plt.yticks(fontsize=12)
plt.tight_layout()


plt.savefig(f"resultate/llm/plots/konsistent_inkonsistent.png", dpi=300)
plt.show()

plt.show()

# =====================================================
# Validierung der Entscheidung basierend auf echten Preisen
# =====================================================

df_base = pd.read_csv("data/bereinigte_daten/immobilien/alle_immo_angereichert.csv")[['surrogate_id', 'preis']]
df_class_repr = pd.read_csv("skripte/modelle/llm/prompts/prompt_templates/class_repr_lampo.csv")
df_class_repr = df_class_repr.rename(columns={'price_class': 'class_id'})

df_eval = df_bias[df_bias['bias'] == 0].copy()

df_eval = df_eval.merge(
    df_base.rename(columns={'surrogate_id': 'surrogate_base', 'preis': 'preis_A'}),
    left_on='surrogate_id', right_on='surrogate_base', how='left'
)

df_eval = df_eval.merge(
    df_class_repr[['class_id', 'surrogate_id']].rename(columns={'surrogate_id': 'surrogate_B'}),
    on='class_id', how='left'
)

df_eval = df_eval.merge(
    df_base.rename(columns={'surrogate_id': 'surrogate_B', 'preis': 'preis_B'}),
    on='surrogate_B', how='left'
)

def is_price_decision_correct(row):
    if row['cons_A_first'] == 'A':
        return row['preis_A'] > row['preis_B']
    elif row['cons_A_first'] == 'B':
        return row['preis_B'] > row['preis_A']
    return False

df_eval['correct'] = df_eval.apply(is_price_decision_correct, axis=1)
accuracy = df_eval['correct'].mean()
print(f"\n🎯 Korrekte Preisvergleiche bei konsistenten Prompts: {accuracy:.2%} ({df_eval['correct'].sum()} von {len(df_eval)})")

# =====================================================
# Unsichere Fälle: Wie groß sind die Preisunterschiede?
# =====================================================

df_uncertain = df_bias[df_bias['bias'] == 1].copy()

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

df_uncertain['preis_diff_abs'] = (df_uncertain['preis_A'] - df_uncertain['preis_B']).abs()

plt.figure(figsize=(8, 4))
plt.hist(df_uncertain['preis_diff_abs'], bins=30, edgecolor='black')
plt.xlabel("Absoluter Preisunterschied (CHF)")
plt.ylabel("Anzahl Vergleiche")
plt.title("")
plt.grid(axis='y')
plt.tight_layout()

plt.savefig(f"resultate/llm/plots/verteilung_inkonsistent.png", dpi=300)
plt.show()



