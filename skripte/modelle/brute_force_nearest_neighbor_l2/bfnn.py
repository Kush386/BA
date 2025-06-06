from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import matplotlib.pyplot as plt
from matplotlib.ticker import ScalarFormatter
import numpy as np
import pandas as pd
import yaml

# ── Configuration ────────────────────────────────────────────────────────────
CONFIG_PATH = "skripte/modelle/brute_force_nearest_neighbor_l2/config.yaml"
ID_COL      = "surrogate_id"
PRICE_COL   = "preis"

# ── Helper utilities ─────────────────────────────────────────────────────────
def load_cfg(path: Path | str) -> dict:
    with open(path, "r", encoding="utf‑8") as f:
        return yaml.safe_load(f)


def load_neighbor_ids(path: Path | str) -> Dict[int, List[int]]:
    """Load a neighbours JSON of shape ``{test_id: [nid1, nid2, …]}``.

    Keys such as "1234.0" are coerced to int.  For the _embedding_ file, the
    items might be dicts – we still accept that and extract their
    ``surrogate_id`` field so the same loader works for all three lists.
    """
    with open(path, "r", encoding="utf‑8") as f:
        raw = json.load(f)

    cleaned: Dict[int, List[int]] = {}
    for k, lst in raw.items():
        tid = int(float(k))
        ids: list[int] = []
        for item in lst:
            if isinstance(item, dict):
                ids.append(int(item.get("surrogate_id", item.get(ID_COL))))
            else:
                ids.append(int(float(item)))
        cleaned[tid] = ids
    return cleaned


def mae_per_k(df: pd.DataFrame, pred_col: str) -> pd.Series:
    return (df[pred_col] - df["actual"]).abs().groupby(df["k"]).mean().rename(pred_col)



# ── Main ─────────────────────────────────────────────────────────────────────
def main() -> None:
    # ── Paths from config ────────────────────────────────────────────────
    cfg         = load_cfg(CONFIG_PATH)
    csv_path    = Path(cfg["data"]["bereinigt"]) # Alter Datensatz
    emb_path    = Path(cfg["data"]["embedding"])
    dist_path   = Path(cfg["data"]["distance"])
    rand_path   = Path(cfg["data"]["random"])
    
    """"
    csv_path    = Path(cfg["data"]["bereinigt_20250529"]) 
    emb_path    = Path(cfg["data"]["embedding_20250529"])
    dist_path   = Path(cfg["data"]["distance_20250529"])
    rand_path   = Path(cfg["data"]["random_20250529"])
    """
    plot_dir = Path(cfg["output"]["plots"])
    plot_path = plot_dir / "mae_plot.png"

    # ── Load base dataframe ───────────────────────────────────────────────
    df = pd.read_csv(csv_path)
    df[ID_COL] = pd.to_numeric(df[ID_COL], errors="coerce").astype(int)
    df = df.set_index(ID_COL)

    test_ids   = df.loc[df["split_5000"] == "test"].index.tolist()
    price_dict = df[PRICE_COL].to_dict()

    # ── Load neighbour lists ──────────────────────────────────────────────
    emb_neigh  = load_neighbor_ids(emb_path)
    dist_neigh = load_neighbor_ids(dist_path)
    rand_neigh = load_neighbor_ids(rand_path)

    # Restrict to test IDs
    emb_neigh  = {k: v for k, v in emb_neigh.items()  if k in test_ids}
    dist_neigh = {k: v for k, v in dist_neigh.items() if k in test_ids}
    rand_neigh = {k: v for k, v in rand_neigh.items() if k in test_ids}

    max_k = max(len(v) for v in emb_neigh.values())
    ks = list(range(1, max_k + 1))

    # ── Compute predictions ───────────────────────────────────────────────
    rows: list[dict] = []
    for tid, emb_ids in emb_neigh.items():
        for k in ks:
            # Embedding
            prices_e = [price_dict[n] for n in emb_ids[:k] if n in price_dict]
            mean_e   = np.nanmean(prices_e) if prices_e else np.nan
            med_e    = np.nanmedian(prices_e) if prices_e else np.nan

            # Distance
            d_ids    = dist_neigh.get(tid, [])[:k]
            prices_d = [price_dict[n] for n in d_ids if n in price_dict]
            mean_d   = np.nanmean(prices_d) if prices_d else np.nan
            med_d    = np.nanmedian(prices_d) if prices_d else np.nan

            # Random
            r_ids    = rand_neigh.get(tid, [])[:k]
            prices_r = [price_dict[n] for n in r_ids if n in price_dict]
            mean_r   = np.nanmean(prices_r) if prices_r else np.nan
            med_r    = np.nanmedian(prices_r) if prices_r else np.nan

            rows.append({
                ID_COL: tid,
                "k": k,
                "pred_mean_emb":  mean_e,
                "pred_med_emb":   med_e,
                "pred_mean_dist": mean_d,
                "pred_med_dist":  med_d,
                "pred_mean_rand": mean_r,
                "pred_med_rand":  med_r,
            })

    preds_df = pd.DataFrame(rows)
    preds_df["actual"] = preds_df[ID_COL].map(price_dict)

    # ── MAE table ─────────────────────────────────────────────────────────
    mae_df = pd.concat([
        mae_per_k(preds_df, c)
        for c in [
            "pred_mean_emb", "pred_med_emb",
            "pred_mean_dist", "pred_med_dist",
            "pred_mean_rand", "pred_med_rand",
        ]
    ], axis=1).reset_index()

    # ── Plot ──────────────────────────────────────────────────────────────
    plt.figure(figsize=(10, 6))
    style = {
        "pred_mean_emb":  ("-",  "Mean Embedding"),
        "pred_med_emb":   ("-", "Median Embedding"),
        "pred_mean_dist": ("-", "Mean Distance"),
        "pred_med_dist":  ("-",  "Median Distance"),
        "pred_mean_rand": ("-",  "Mean Random"),
        "pred_med_rand":  ("-", "Median Random"),
    }
    for col, (ls, label) in style.items():
        plt.plot(mae_df["k"], mae_df[col], linestyle=ls, marker="o", label=label)

    plt.xlim(1, max_k)
    # Nur Ticks bei 1, 5, 10, 15, … bis max_k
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

    plot_dir.mkdir(parents=True, exist_ok=True)
    plt.savefig(plot_path, dpi=300, bbox_inches="tight")
    print(f"MAE-Plot gespeichert unter: {plot_path}")

    plt.show()


if __name__ == "__main__":
    main()
