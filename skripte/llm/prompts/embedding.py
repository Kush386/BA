import numpy as np
import faiss
import pandas as pd
import json
import re
from sklearn.preprocessing import StandardScaler


def get_columns_to_select(config):
    """
    Extract the internal column names (keys) from all sections of
    the configuration file and return them as a list.
    """
    columns_to_select = []
    for group in config.values():
        # Use the keys (internal names) instead of mapped values
        columns_to_select.extend(group.keys())
    return list(columns_to_select)


def filter_columns(df, columns_to_select):
    """
    Filter the DataFrame based on the columns to select,
    retaining only those present in `df`.
    """
    actual_cols = [col for col in columns_to_select if col in df.columns]
    return df[actual_cols].copy()


def readd_extra_columns(df_filtered, df_full, extra_cols):
    """
    Re-add necessary columns that might not be in the JSON but are
    needed for further processing.
    """
    for extra in extra_cols:
        if extra in df_full.columns and extra not in df_filtered.columns:
            df_filtered[extra] = df_full[extra]
    return df_filtered


def train_test_split(df, split_column="split_5000", train_label="train", test_label="test"):
    """
    Split the DataFrame into train and test sets based on the given `split_column`.
    By default, uses 'split_5000' with 'train'/'test' labels.
    """
    df_train = df[df[split_column] == train_label].copy()
    df_test = df[df[split_column] == test_label].copy()
    
    # Drop the split column if it is no longer needed
    df_train.drop(columns=[split_column], inplace=True, errors='ignore')
    df_test.drop(columns=[split_column], inplace=True, errors='ignore')
    return df_train, df_test


def scale_features(df_train, df_test):
    """
    Scales numeric features using StandardScaler and returns
    train and test scaled arrays (float32).
    """
    df_train_num = df_train.select_dtypes(include=["number"]).copy()
    df_test_num = df_test.select_dtypes(include=["number"]).copy()

    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(df_train_num)
    test_scaled = scaler.transform(df_test_num)

    # FAISS expects float32 and contiguous arrays
    train_scaled = np.ascontiguousarray(train_scaled.astype('float32'))
    test_scaled = np.ascontiguousarray(test_scaled.astype('float32'))

    return train_scaled, test_scaled, df_train_num, df_test_num


def build_result_dict(df_test, df_train, indices):
    """
    Given the test set, train set, and the neighbor indices from FAISS,
    build a dictionary mapping each test surrogate_id to its neighbors'
    surrogate_ids.
    """
    result_dict = {}
    for i, row in df_test.iterrows():
        test_surrogate_id = row["surrogate_id"]
        neighbor_indices = indices[i]
        
        # Retrieve neighbor surrogate_ids
        neighbor_surrogates = df_train.iloc[neighbor_indices]["surrogate_id"].tolist()
        
        result_dict[str(test_surrogate_id)] = neighbor_surrogates
    return result_dict


def main():
    # 1) Load JSON config (inlined reading file)
    json_file_path = "data/meta_daten/abc_einteilung_shap.json"
    with open(json_file_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    # 2) Get columns to select
    columns_to_select = get_columns_to_select(config)
    print("Columns to select:", columns_to_select)

    # 3) Load CSV (inlined reading file)
    csv_file_path = "data/bereinigte_daten/immobilien/alle_immo_angereichert.csv"
    df = pd.read_csv(csv_file_path, encoding="utf-8")

    # 4) Filter DataFrame by columns in config
    df_filtered = filter_columns(df, columns_to_select)
    
    # 5) Re-add extra columns if needed
    extra_cols = ["split_5000", "surrogate_id"]
    df_filtered = readd_extra_columns(df_filtered, df, extra_cols)

    # 6) One-hot encode specified categorical columns (inlined)
    cat_cols_for_print = ['wärmeerzeuger_heizung', 'wärmeerzeuger_warmwasser', 'typologie_9', 'kanton']
    df_final = pd.get_dummies(df_filtered, columns=cat_cols_for_print)

    # 7) Split into train and test
    df_train, df_test = train_test_split(df_final, split_column="split_5000", train_label="train", test_label="test")

    # Reset the index to ensure 0-based consecutive indexing
    df_train.reset_index(drop=True, inplace=True)
    df_test.reset_index(drop=True, inplace=True)

    # 8) Scale features
    train_scaled, test_scaled, df_train_num, df_test_num = scale_features(df_train, df_test)

    # 9) Build FAISS index (inlined)
    d = train_scaled.shape[1]  # dimensionality
    index = faiss.IndexFlatL2(d)
    index.add(train_scaled)

    # 10) Perform nearest-neighbor search (inlined)
    k = 5  # number of neighbors
    distances, nbr_indices = index.search(test_scaled, k)

    # 11) Build the result mapping (surrogate_id -> list of neighbor surrogate_ids)
    result_dict = build_result_dict(df_test, df_train, nbr_indices)

    # 12) Save results to JSON (inlined)
    output_json_path = "similar_neighbors_faiss_gemeinde.json"
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(result_dict, f, indent=2, ensure_ascii=False)

    print(f"Neighbors saved to '{output_json_path}'.")
    

if __name__ == "__main__":
    main()
