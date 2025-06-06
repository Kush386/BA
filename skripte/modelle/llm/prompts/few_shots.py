import yaml
import numpy as np
import faiss
from sklearn.preprocessing import StandardScaler
from scipy.spatial.distance import cdist

from few_shot_utils import train_test_split,  build_and_save_results, load_and_process_data, build_and_save_results_with_distances


def scale_features(df_train, df_test):
    """
    Scales numeric and boolean features using StandardScaler and returns
    train and test scaled arrays (float32).

    - We include boolean columns by converting them to float.
    - Then we select dtypes=[number, bool] to ensure dummy columns are included.
    """
    # 1) Convert boolean columns to float (so they become 0/1) in both train and test
    bool_cols = df_train.select_dtypes(include=["bool"]).columns
    df_train[bool_cols] = df_train[bool_cols].astype(float)
    df_test[bool_cols] = df_test[bool_cols].astype(float)
    
    # 2) Now select all numeric columns (including floats and ints)
    df_train_num = df_train.select_dtypes(include=["number"]).copy()
    df_test_num = df_test.select_dtypes(include=["number"]).copy()

    # 3) Scale
    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(df_train_num)
    test_scaled = scaler.transform(df_test_num)

    # 4) Ensure float32 and contiguous
    train_scaled = np.ascontiguousarray(train_scaled.astype('float32'))
    test_scaled = np.ascontiguousarray(test_scaled.astype('float32'))

    return train_scaled, test_scaled, df_train_num, df_test_num


def create_random_indices(df_train, df_test, few_shot_size, seed=None):
    """
    Creates a random indices array of shape (num_test, k),
    where each row contains k random row-indices from df_train.
    """
    if seed is not None:
        np.random.seed(seed)
    num_test = len(df_test)
    num_train = len(df_train)
    # Each test row gets k random indices within [0 .. num_train-1]
    random_indices = np.random.randint(0, num_train, size=(num_test, few_shot_size))
    return random_indices


def create_latlon_indices(df_train, df_test, few_shot_size):
    """
    Creates an indices array (num_test, k) based on nearest neighbors 
    in latitude/longitude space. Assumes df has columns named 'lat' and 'lon'.
    (Adjust names if your columns differ.)
    """
    # Extract lat/lon from both dataframes as NumPy arrays
    # Adjust the column names if yours are 'latitude'/'longitude' or something else
    train_coords = df_train[['latitude_4326', 'longitude_4326']].values
    test_coords  = df_test[['latitude_4326', 'longitude_4326']].values

    # Compute pairwise distances with Euclidean
    # If you want a geospatial measure (like Haversine), adjust accordingly
    distances = cdist(test_coords, train_coords, metric='euclidean')

    # Get the indices of the nearest train rows for each test row
    latlon_indices = np.argsort(distances, axis=1)[:, :few_shot_size]  # shape (num_test, k)

    return latlon_indices


def main():
    # 1) Load overall config
    with open("skripte/modelle/llm/config.yaml", "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)
        # Pfade einlesen
        json_file_path = config["prompts"]["abc_einteilung"]
        csv_file_path = config["data"]["bereinigt_20250529"]
        out_put_path = config["output"]["few_shots"]

    df = load_and_process_data(json_file_path, csv_file_path)

    # 4) Train/Test-Split
    df_train, df_test = train_test_split(df, split_column="split_5000", train_label="train", test_label="test")

    few_shot_size = 32
    # --------------------------------------------------------------
    # Embedding
    # --------------------------------------------------------------
    # 5) Scale numeric + boolean features (the dummy columns)
    train_scaled, test_scaled, df_train_num, df_test_num = scale_features(df_train, df_test)

    # 6) Build FAISS index
    d = train_scaled.shape[1]  # dimensionality
    index = faiss.IndexFlatL2(d)
    index.add(train_scaled)

    # 7) prüfen ob alles wie gewollt funktioniert hat
    print("Train shape:", train_scaled.shape)
    print("Test shape:", test_scaled.shape)
    print("Some example scaled row (train):", train_scaled[0, :5])

    # 8) Perform nearest-neighbor search
    distances, nbr_indices = index.search(test_scaled, few_shot_size)

    build_and_save_results_with_distances(
        df_test,
        df_train,
        nbr_indices,
        distances,
        out_put_path,
        "20250529_embedding_fewshots_with_distance.json"
    )

    print(nbr_indices)
    build_and_save_results(df_test, df_train, nbr_indices, out_put_path, "20250529_embedding_fewshots.json")

    # --------------------------------------------------------------
    # Random
    # --------------------------------------------------------------
    random_indices = create_random_indices(df_train, df_test, few_shot_size, seed=42)

    print(random_indices)
    build_and_save_results(df_test, df_train, random_indices, out_put_path, "20250529_random_fewshots.json")

    # --------------------------------------------------------------
    # Distanz
    # --------------------------------------------------------------
    latlon_indices = create_latlon_indices(df_train, df_test, few_shot_size)

    print(latlon_indices)
    build_and_save_results(df_test, df_train, latlon_indices, out_put_path, "20250529_distance_fewshots.json")


if __name__ == "__main__":
    main()
