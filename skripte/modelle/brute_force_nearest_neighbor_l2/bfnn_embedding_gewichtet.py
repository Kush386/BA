from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter
import numpy as np
import pandas as pd
import yaml

# ── Configuration ────────────────────────────────────────────────────────────
CONFIG_PATH = "skripte/modelle/brute_force_nearest_neighbor_l2/config.yaml"
ID_COL = "surrogate_id"
PRICE_COL = "preis"
WEIGHT_EPS = 1e-9  # to avoid division‑by‑zero if distance == 0

# ── Helper utilities ─────────────────────────────────────────────────────────
def load_cfg(path: str | Path) -> dict:
    with open(path, "r", encoding="utf‑8") as cf:
        return yaml.safe_load(cf)


def load_neighbors_with_distance(path: str | Path) -> Dict[int, List[Tuple[int, float]]]:
    """Read the embedding neighbours JSON and return a dict {test_id: [(neigh_id, distance), ...]}.

    Tolerates both new (dict) and legacy (plain ID) formats.
    Neighbours with unknown distance get np.inf, excluding them from weighted stats.
    """
    with open(path, "r", encoding="utf‑8") as f:
        raw = json.load(f)

    neighbours: Dict[int, List[Tuple[int, float]]] = {}
    for key, lst in raw.items():
        test_id = int(float(key))
        cleaned: list[tuple[int, float]] = []
        for item in lst:
            if isinstance(item, dict):
                sid = int(item.get("surrogate_id", item.get(ID_COL)))
                dist = float(item.get("distance", np.inf))
            else:
                sid = int(float(item))
                dist = np.inf
            cleaned.append((sid, dist))
        neighbours[test_id] = cleaned
    return neighbours


def weighted_mean(values: np.ndarray, weights: np.ndarray) -> float:
    if values.size == 0 or weights.sum() == 0:
        return np.nan
    return np.average(values, weights=weights)


def weighted_median(values: np.ndarray, weights: np.ndarray) -> float:
    if values.size == 0 or weights.sum() == 0:
        return np.nan
    sorter = np.argsort(values)
    values, weights = values[sorter], weights[sorter]
    cumulative = np.cumsum(weights)
    cutoff = weights.sum() / 2.0
    return values[np.searchsorted(cumulative, cutoff)]

# ── main─────────────────────────────────────────────────────────
def main() -> None:
    cfg = load_cfg(CONFIG_PATH)

    csv_path = cfg["data"]["bereinigt"]
    emb_json = cfg["data"]["embedding_with_distance"]

    """
    csv_path = cfg["data"]["bereinigt_20250529"]
    emb_json = cfg["data"]["embedding_with_distance_20250529"]
    """

    results_csv = cfg["output"]["results_path_20250529"]
    # Speicherort für Plot (aus Config)
    plot_dir = Path(cfg["output"]["plots"])
    plot_dir.mkdir(parents=True, exist_ok=True)  # Falls nicht vorhanden, erstellen
    plot_path = plot_dir / "mae_plot_embedding_gewichtet.png"

    # Load base data
    df = pd.read_csv(csv_path)
    df[ID_COL] = pd.to_numeric(df[ID_COL], errors="coerce").astype(int)
    df = df.set_index(ID_COL)

    test_ids = df.loc[df["split_5000"] == "test"].index.tolist()
    price_dict = df[PRICE_COL].to_dict()

    emb_neighbors = load_neighbors_with_distance(emb_json)
    emb_neighbors = {i: neigh for i, neigh in emb_neighbors.items() if i in test_ids}

    max_k = max(len(lst) for lst in emb_neighbors.values())
    ks = list(range(1, max_k + 1))

    # Compute predictions for all test points and all k, then overwrite results
    rows: list[dict] = []
    for test_id, neigh in emb_neighbors.items():
        neigh_ids, distances = np.array(neigh).T
        neigh_ids = neigh_ids.astype(int)
        distances = distances.astype(float)
        neigh_prices = np.fromiter((price_dict.get(n, np.nan) for n in neigh_ids), dtype=float)

        for k in ks:
            prices_k = neigh_prices[:k]
            dist_k = distances[:k]
            w_k = 1.0 / (dist_k + WEIGHT_EPS)

            # Unweighted stats
            valid_unw = ~np.isnan(prices_k)
            mean_u = prices_k[valid_unw].mean() if valid_unw.any() else np.nan
            med_u  = np.median(prices_k[valid_unw]) if valid_unw.any() else np.nan

            # Weighted stats
            valid_w = valid_unw & np.isfinite(dist_k)
            wmean = weighted_mean(prices_k[valid_w], w_k[valid_w]) if valid_w.any() else np.nan
            wmed  = weighted_median(prices_k[valid_w], w_k[valid_w]) if valid_w.any() else np.nan

            rows.append({
                ID_COL: test_id,
                "k": k,
                "pred_mean": mean_u,
                "pred_median": med_u,
                "pred_wmean": wmean,
                "pred_wmedian": wmed,
            })


    preds_df = pd.DataFrame(rows)

   

    # Save mean and weighted mean for k=3,5,10
    target_ks = [3, 5, 10]
    filtered = preds_df[preds_df["k"].isin(target_ks)].copy()

    # Pivot to wide format
    pivoted = filtered.pivot(index=ID_COL, columns="k")[["pred_mean", "pred_wmean"]]

    # Rename columns to match required output
    pivoted.columns = [f"k{k}_{'weighted_mean' if stat == 'pred_wmean' else 'mean'}"
                    for stat, k in pivoted.columns]

    # Reset index and save
    pivoted = pivoted.reset_index()
    pivoted.to_csv(results_csv, index=False, encoding="utf-8")
    print(f"Saved mean/weighted_mean predictions for k=3,5,10 → {results_csv}")

    # Compute and plot MSE convergence
    preds_df["actual"] = preds_df[ID_COL].map(price_dict)
    
    def mae_per_k(df: pd.DataFrame, col: str) -> pd.Series:
        return (df[col] - df["actual"]).abs().groupby(df["k"]).mean().rename(col)
    
    mae_df = pd.concat(
        [mae_per_k(preds_df, c) for c in ["pred_mean", "pred_median", "pred_wmean", "pred_wmedian"]],
        axis=1
    ).reset_index()

    plt.figure(figsize=(10, 6))
    style_map = {
        "pred_mean":   ("-",  "Mean Embedding"),
        "pred_median": ("-", "Median Embedding"),
        "pred_wmean":  ("-", "Mean Embedding gewichtet"),
        "pred_wmedian":("-",  "Median Embedding gewichtet"),
    }
    for col, (ls, label) in style_map.items():
        plt.plot(mae_df["k"], mae_df[col], linestyle=ls, marker="o", label=label)

    plt.xlim(1, max_k)
    ticks = [1] + list(range(5, max_k+1, 5))
    plt.xticks(ticks)
    plt.xlabel("Anzahl Nachbarn")
    plt.ylabel("Mean Absolute Error [MAE]")
    plt.grid(True)

    # wissenschaftliche Notation ausschalten
    ax = plt.gca()
    ax.yaxis.set_major_formatter(ScalarFormatter())
    ax.yaxis.get_major_formatter().set_scientific(False)
    ax.yaxis.get_major_formatter().set_useOffset(False)

    plt.legend()
    plt.tight_layout()

    # Bild als PNG speichern
    plt.savefig(plot_path, dpi=300, bbox_inches="tight")
    print(f"MAE-Plot gespeichert unter: {plot_path.resolve()}")

    plt.show()

if __name__ == "__main__":
    main()
