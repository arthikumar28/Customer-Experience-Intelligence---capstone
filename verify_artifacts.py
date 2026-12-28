# 1. IMPORTS & PATH SETUP
from pathlib import Path
import pickle
import joblib
import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow.keras.preprocessing.sequence import pad_sequences

ROOT_DIR = Path(__file__).resolve().parent


def resolve_data_dir() -> Path:
    data_dir = ROOT_DIR / "data"
    if (data_dir / "delivery_model.pkl").exists():
        return data_dir
    alt_dir = ROOT_DIR / "data_clean"
    if (alt_dir / "delivery_model.pkl").exists():
        return alt_dir
    return data_dir


DELIVERY_FEATURES = [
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

SEGMENT_FEATURES = ["total_price", "n_items", "is_late", "freight_ratio"]

# 2. CHECK ARTIFACT FILES
def main() -> None:
    data_dir = resolve_data_dir()
    print(f"Resolved data_dir: {data_dir}")

    required = [
        "delivery_model.pkl",
        "kmeans_model.pkl",
        "scaler.pkl",
        "tokenizer.pickle",
        "sentiment_lstm_model.keras",
    ]
    for name in required:
        path = data_dir / name
        if not path.exists():
            raise FileNotFoundError(f"Missing artifact: {path}")
        print(f"OK: {name}")

    # 3. LOAD MODELS & TOKENIZER
    delivery_model = joblib.load(data_dir / "delivery_model.pkl")
    kmeans_model = joblib.load(data_dir / "kmeans_model.pkl")
    scaler = joblib.load(data_dir / "scaler.pkl")

    keras_path = data_dir / "sentiment_lstm_model.keras"
    h5_path = data_dir / "sentiment_lstm_model.h5"
    if keras_path.exists():
        sentiment_model = tf.keras.models.load_model(keras_path)
    elif h5_path.exists():
        sentiment_model = tf.keras.models.load_model(h5_path)
    else:
        raise FileNotFoundError("Missing sentiment_lstm_model.keras or sentiment_lstm_model.h5")

    with open(data_dir / "tokenizer.pickle", "rb") as handle:
        tokenizer = pickle.load(handle)

    # 4. SMOKE TESTS (DUMMY PREDICTIONS)
    delivery_cols = list(getattr(delivery_model, "feature_names_in_", DELIVERY_FEATURES))
    sample_delivery = pd.DataFrame(
        [
            [
                1,      # same_state
                2,      # n_items
                1,      # n_sellers
                1200.0, # total_price
                120.0,  # total_freight
                0.1,    # freight_ratio
                800.0,  # total_weight_g
                2.0,    # avg_photos
                240.0,  # avg_desc_len
                1,      # n_payments
                0,      # is_cod
                5,      # purchase_month
                2,      # purchase_dow
                14,     # purchase_hour
                0,      # is_weekend
                5.0,    # estimated_days
                3.0,    # approval_hours
            ]
        ],
        columns=DELIVERY_FEATURES,
    )
    for col in delivery_cols:
        if col not in sample_delivery.columns:
            sample_delivery[col] = 0.0
    sample_delivery = sample_delivery[delivery_cols]

    delivery_pred = delivery_model.predict(sample_delivery)
    print(f"Delivery smoke prediction: {delivery_pred.tolist()}")

    seg_cols = list(getattr(scaler, "feature_names_in_", SEGMENT_FEATURES))
    sample_seg = pd.DataFrame(
        [[1200.0, 2.0, float(delivery_pred[0]), 0.1]],
        columns=SEGMENT_FEATURES,
    )
    for col in seg_cols:
        if col not in sample_seg.columns:
            sample_seg[col] = 0.0
    sample_seg = sample_seg[seg_cols]

    segment_pred = kmeans_model.predict(scaler.transform(sample_seg))
    print(f"Segment smoke prediction: {segment_pred.tolist()}")

    sample_texts = [
        "good quality product, fast delivery",
        "damaged box, late delivery and no reply",
    ]
    seqs = tokenizer.texts_to_sequences(sample_texts)
    padded = pad_sequences(seqs, maxlen=80, padding="post", truncating="post")
    probs = sentiment_model.predict(padded, verbose=0)
    pred_classes = np.argmax(probs, axis=1).tolist()
    print(f"Sentiment probs shape: {probs.shape} pred classes: {pred_classes}")


if __name__ == "__main__":
    main()