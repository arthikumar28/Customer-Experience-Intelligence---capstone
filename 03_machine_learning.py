"""
STEP 3 - Train ML & Deep Learning models:
  1. Delivery delay classifier -> data/delivery_model.pkl
  2. Customer segmentation (K-Means) -> data/kmeans_model.pkl, data/scaler.pkl
  3. Class-weighted Sentiment LSTM -> data/sentiment_lstm_model.keras, data/tokenizer.pickle

Run:  python 03_machine_learning.py
"""
from pathlib import Path
import pickle
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.utils.class_weight import compute_class_weight
from tensorflow.keras.layers import Bidirectional, Dense, Dropout, Embedding, LSTM, SpatialDropout1D
from tensorflow.keras.models import Sequential
from tensorflow.keras.preprocessing.sequence import pad_sequences
from tensorflow.keras.preprocessing.text import Tokenizer
from tensorflow.keras.utils import to_categorical

ROOT_DIR = Path(__file__).resolve().parent


def resolve_data_dir() -> Path:
    data_dir = ROOT_DIR / "data"
    if (data_dir / "order_features.csv").exists():
        return data_dir
    alt_dir = ROOT_DIR / "data_clean"
    if (alt_dir / "order_features.csv").exists():
        return alt_dir
    return data_dir


def train_delivery_model(df: pd.DataFrame, data_dir: Path) -> None:
    feature_cols = [
        "same_state",
        "n_items",
        "n_sellers",
        "total_price",
        "total_freight",
        "freight_ratio",
        "total_weight_g",
        "avg_photos",
        "avg_desc_len",
        "n_payments",
        "is_cod",
        "purchase_month",
        "purchase_dow",
        "purchase_hour",
        "is_weekend",
        "estimated_days",
        "approval_hours",
    ]
    present_cols = [c for c in feature_cols if c in df.columns]
    if "is_late" not in df.columns or not present_cols:
        print("Skipping delivery_model.pkl: missing is_late or feature columns.")
        return

    model_df = df[present_cols + ["is_late"]].copy()
    model_df["is_late"] = pd.to_numeric(model_df["is_late"], errors="coerce")
    model_df = model_df.dropna(subset=["is_late"])

    X = model_df[present_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    y = model_df["is_late"].astype(int)

    if y.nunique() < 2:
        print("Skipping delivery_model.pkl: only one class present in is_late.")
        return

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    clf = RandomForestClassifier(
        n_estimators=200,
        max_depth=14,
        min_samples_leaf=5,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    clf.fit(X_train, y_train)

    probs = clf.predict_proba(X_test)[:, 1]
    auc = roc_auc_score(y_test, probs)
    print(f"Delivery model ROC-AUC: {auc:.4f}")

    with open(data_dir / "delivery_model.pkl", "wb") as f:
        pickle.dump(clf, f)


def train_segmentation_model(df: pd.DataFrame, data_dir: Path) -> None:
    seg_cols = [c for c in ["total_price", "n_items", "is_late", "freight_ratio"] if c in df.columns]
    if len(seg_cols) < 2:
        print("Skipping segmentation artifacts: insufficient numeric columns.")
        return

    seg_df = df[seg_cols].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(seg_df)

    kmeans = KMeans(n_clusters=3, random_state=42, n_init=10)
    kmeans.fit(X_scaled)
    print("K-Means cluster counts:", pd.Series(kmeans.labels_).value_counts().to_dict())

    with open(data_dir / "scaler.pkl", "wb") as f:
        pickle.dump(scaler, f)
    with open(data_dir / "kmeans_model.pkl", "wb") as f:
        pickle.dump(kmeans, f)


def load_review_training_frame(data_dir: Path, order_df: pd.DataFrame) -> pd.DataFrame:
    candidates = [
        data_dir / "reviews_cleaned.csv",
        data_dir / "reviews.csv",
        data_dir / "order_features.csv",
    ]
    source_df = None
    for path in candidates:
        if path.exists():
            source_df = pd.read_csv(path)
            print(f"Loaded sentiment training data from: {path.name} ({len(source_df)} rows)")
            break

    if source_df is None:
        source_df = order_df.copy()

    text_col = None
    for col in ["review_comment_message", "comment_message", "cleaned_review", "review_text"]:
        if col in source_df.columns:
            text_col = col
            break

    if text_col is None:
        raise ValueError("No review text column found for LSTM training.")

    df_txt = source_df.copy()
    if "sentiment" not in df_txt.columns and "review_score" in df_txt.columns:
        scores = pd.to_numeric(df_txt["review_score"], errors="coerce")
        df_txt["sentiment"] = np.where(
            scores <= 2, "Negative", np.where(scores == 3, "Neutral", "Positive")
        )

    raw_text = df_txt[text_col].fillna("").astype(str).str.strip()
    valid_mask = (raw_text != "") & (raw_text.str.lower() != "no comments provided")
    df_txt = df_txt[valid_mask].copy()
    df_txt["clean_text"] = raw_text[valid_mask].str.lower()

    label_map = {"Negative": 0, "Neutral": 1, "Positive": 2}
    df_txt = df_txt[df_txt["sentiment"].isin(label_map.keys())].copy()
    df_txt["label"] = df_txt["sentiment"].map(label_map).astype(int)

    print("Sentiment text row counts by class:", df_txt["label"].value_counts().sort_index().to_dict())
    return df_txt


def train_sentiment_lstm(data_dir: Path, order_df: pd.DataFrame) -> None:
    df_txt = load_review_training_frame(data_dir, order_df)
    texts = df_txt["clean_text"].tolist()
    labels = df_txt["label"].to_numpy()

    X_train_txt, X_val_txt, y_train, y_val = train_test_split(
        texts,
        labels,
        test_size=0.2,
        random_state=42,
        stratify=labels,
    )

    max_words = 15000
    max_len = 80

    tokenizer = Tokenizer(num_words=max_words, oov_token="<OOV>")
    tokenizer.fit_on_texts(X_train_txt)

    X_train = pad_sequences(
        tokenizer.texts_to_sequences(X_train_txt),
        maxlen=max_len,
        padding="post",
        truncating="post",
    )
    X_val = pad_sequences(
        tokenizer.texts_to_sequences(X_val_txt),
        maxlen=max_len,
        padding="post",
        truncating="post",
    )

    y_train_cat = to_categorical(y_train, num_classes=3)
    y_val_cat = to_categorical(y_val, num_classes=3)

    classes = np.array([0, 1, 2])
    base_weights = compute_class_weight(class_weight="balanced", classes=classes, y=y_train)
    # Slight boost for Negative (0) and damping for Neutral (1) on Romanized review text
    class_weight_dict = {
        0: float(base_weights[0] * 1.15),
        1: float(base_weights[1] * 0.85),
        2: float(base_weights[2]),
    }

    model = Sequential(
        [
            Embedding(input_dim=max_words, output_dim=64),
            SpatialDropout1D(0.2),
            Bidirectional(LSTM(64, dropout=0.2, recurrent_dropout=0.2)),
            Dropout(0.3),
            Dense(32, activation="relu"),
            Dense(3, activation="softmax"),
        ]
    )

    model.compile(
        optimizer="adam",
        loss="categorical_crossentropy",
        metrics=["accuracy"],
    )

    model.fit(
        X_train,
        y_train_cat,
        validation_data=(X_val, y_val_cat),
        epochs=8,
        batch_size=64,
        class_weight=class_weight_dict,
        verbose=1,
    )

    val_probs = model.predict(X_val, verbose=0)
    val_preds = np.argmax(val_probs, axis=1)
    print("Validation Confusion Matrix (rows=actual, cols=pred):")
    print(confusion_matrix(y_val, val_preds))
    print(
        classification_report(
            y_val,
            val_preds,
            target_names=["Negative", "Neutral", "Positive"],
            digits=3,
            zero_division=0,
        )
    )

    model.save(data_dir / "sentiment_lstm_model.keras")
    with open(data_dir / "tokenizer.pickle", "wb") as f:
        pickle.dump(tokenizer, f)


def main() -> None:
    data_dir = resolve_data_dir()
    print("Resolved data_dir:", data_dir)

    order_df = pd.read_csv(data_dir / "order_features.csv")
    train_delivery_model(order_df, data_dir)
    train_segmentation_model(order_df, data_dir)
    train_sentiment_lstm(data_dir, order_df)

    print("Saved all ML artifacts.")
    for name in [
        "delivery_model.pkl",
        "kmeans_model.pkl",
        "scaler.pkl",
        "sentiment_lstm_model.keras",
        "tokenizer.pickle",
    ]:
        p = data_dir / name
        print(f"{name} -> {p.exists()} {p}")


if __name__ == "__main__":
    main()