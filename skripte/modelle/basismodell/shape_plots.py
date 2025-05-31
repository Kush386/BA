import os
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import config

# ----------------------------------------------------------------------------
# Lädt Meta-Labels und aggregierte SHAP-Werte
# ----------------------------------------------------------------------------
def load_meta_labels(json_path):
    with open(json_path, 'r', encoding=config.JSON_ENCODING) as f:
        meta = json.load(f)
    label_map = {}
    for cat_vars in meta.values():
        for var, desc in cat_vars.items():
            label_map[var] = desc
    return label_map


def load_aggregated_shap(model_label):
    path = os.path.join(config.MODEL_OUTPUT_DIR, model_label, f"aggregated_shap_{model_label}.json")
    with open(path, 'r', encoding=config.JSON_ENCODING) as f:
        data = json.load(f)
    return pd.Series(data, name=model_label)

# ----------------------------------------------------------------------------
# Hauptplot: horizontale gruppierte Balken für A, B-only, C-only mit Farben
# und Blockbeschriftungen am rechten Rand
# ----------------------------------------------------------------------------
def plot_shap_all(output_filename="shap_grouped_all.png"):
    # Modelle laden
    shap_A = load_aggregated_shap('A')
    shap_B = load_aggregated_shap('B')
    shap_C = load_aggregated_shap('C')

    # Feature-Gruppen definieren
    feats_A = list(shap_A.index)
    feats_B = list(shap_B.index)
    feats_C = list(shap_C.index)
    feats_B_only = [f for f in feats_B if f not in feats_A]
    feats_C_only = [f for f in feats_C if f not in feats_B]

    # Sortierung: absteigende Wichtigkeit jedes Modells
    feats_A = sorted(feats_A, key=lambda x: shap_A[x], reverse=True)
    feats_B_only = sorted(feats_B_only, key=lambda x: shap_B[x], reverse=True)
    feats_C_only = sorted(feats_C_only, key=lambda x: shap_C[x], reverse=True)

    # Kombinierte Features
    features = feats_A + feats_B_only + feats_C_only
    n_feat = len(features)

    # Achsenbeschriftungen
    label_map = load_meta_labels(config.JSON_PATH)
    nice_labels = [label_map.get(f, f) for f in features]

    # Farben und Legende Namen
    color_map = {'A': 'tab:blue', 'B': 'tab:orange', 'C': 'tab:green'}
    legend_name_map = {'A': 'A', 'B': 'AB', 'C': 'ABC'}
    block_label_map = {
        'A': 'A: Wohnungsmerkmale',
        'B': 'B: Gemeindemerkmale',
        'C': 'C: Individuelle_Umgebungsmerkmale'
    }

    # Plot Setup
    y_base = np.arange(n_feat)
    bar_height = 0.8 / 3
    fig, ax = plt.subplots(figsize=(8, n_feat * 0.25 + 1))

    # Legenden-Tracker
    plotted = {'A': False, 'B': False, 'C': False}

    # Balken zeichnen
    for i, feat in enumerate(features):
        vals, models = [], []
        if feat in shap_A.index:
            vals.append(shap_A[feat]); models.append('A')
        if feat in shap_B.index:
            vals.append(shap_B[feat]); models.append('B')
        if feat in shap_C.index:
            vals.append(shap_C[feat]); models.append('C')
        offsets = (np.arange(len(vals)) - (len(vals)-1)/2) * bar_height
        for j, (val, model) in enumerate(zip(vals, models)):
            y = i + offsets[j]
            label = legend_name_map[model] if not plotted[model] else ""
            ax.barh(y, val, height=bar_height, color=color_map[model], label=label)
            plotted[model] = True

    # Achsenticks
    ax.set_yticks(y_base)
    ax.set_yticklabels(nice_labels, fontsize=8)
    ax.invert_yaxis()
    ax.set_xlabel('SHAP Werte')

    # Legende
    ax.legend(title='Datengrundlage', loc='upper right')

    # Trennlinien
    idx_B = len(feats_A)
    idx_C = idx_B + len(feats_B_only)
    ax.axhline(idx_B - 0.4, color='gray', linewidth=0.5)
    ax.axhline(idx_C - 0.4, color='gray', linewidth=0.5)

        # Blockbeschriftungen mit grauem Hintergrund in den jeweiligen Gruppen
    for start, group, key in zip([0, idx_B, idx_C], [feats_A, feats_B_only, feats_C_only], ['A','B','C']):
        mid = start + len(group)/2 - 0.5
        ax.text(
            0.98, mid,
            block_label_map[key],
            ha='right', va='center',
            fontweight='bold', fontsize=9,
            transform=ax.get_yaxis_transform(),
            color='white',
            bbox=dict(facecolor='gray', alpha=0.5, edgecolor='none', pad=2)
        )

    # Legende unten rechts
    ax.legend(title='Datengrundlage', loc='lower right')

    plt.tight_layout()
    out_path = os.path.join(config.MODEL_OUTPUT_DIR, output_filename)
    plt.savefig(out_path, dpi=300, bbox_inches='tight')
    plt.close(fig)
    print(f"Horizontal gruppierter SHAP-Plot gespeichert in: {out_path}")

if __name__ == '__main__':
    plot_shap_all()
