# 1. IMPORTS & PATH SETUP
from pathlib import Path
import os
import pickle
import threading
import webbrowser
import joblib
import numpy as np
import pandas as pd
import tensorflow as tf
from deep_translator import GoogleTranslator
from flask import Flask, jsonify, render_template, request
from tensorflow.keras.preprocessing.sequence import pad_sequences

WEBAPP_DIR = Path(__file__).resolve().parent
DATA_DIR = WEBAPP_DIR.parent / "data"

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
MAX_LEN = 80
SENTIMENT_LABELS = ["Negative", "Neutral", "Positive"]

app = Flask(__name__, template_folder=str(WEBAPP_DIR / "templates"))

# 2. LOAD MODELS & TOKENIZER
delivery_model = joblib.load(DATA_DIR / "delivery_model.pkl")
kmeans_model = joblib.load(DATA_DIR / "kmeans_model.pkl")
scaler = joblib.load(DATA_DIR / "scaler.pkl")

keras_path = DATA_DIR / "sentiment_lstm_model.keras"
h5_path = DATA_DIR / "sentiment_lstm_model.h5"
if keras_path.exists():
    sentiment_model = tf.keras.models.load_model(keras_path)
elif h5_path.exists():
    sentiment_model = tf.keras.models.load_model(h5_path)
else:
    raise FileNotFoundError("Missing sentiment_lstm_model.keras or sentiment_lstm_model.h5")

with open(DATA_DIR / "tokenizer.pickle", "rb") as handle:
    tokenizer = pickle.load(handle)


# 3. HELPER FUNCTIONS (ALIGNMENT, TRANSLATION, SCORING)
def _to_float(values: dict, keys: list[str], default: float) -> float:
    for key in keys:
        if key in values and values[key] not in (None, ""):
            try:
                return float(values[key])
            except (TypeError, ValueError):
                pass
    return default


def _to_int(values: dict, keys: list[str], default: int) -> int:
    for key in keys:
        if key in values and values[key] not in (None, ""):
            try:
                return int(float(values[key]))
            except (TypeError, ValueError):
                pass
    return default


def build_delivery_df(values: dict) -> pd.DataFrame:
    purchase_month = _to_int(values, ["purchase_month", "month"], 5)
    purchase_dow = _to_int(values, ["purchase_dow", "purchase_dayofweek", "day_of_week"], 2)
    n_items = _to_int(values, ["order_count", "n_items"], 1)
    total_price = _to_float(values, ["total_spent", "total_price", "price"], 0.0)
    total_freight = _to_float(values, ["total_freight", "freight_value"], 0.0)
    freight_ratio = (total_freight / total_price) if total_price > 0 else 0.0

    row = {
        "same_state": _to_int(values, ["same_state"], 0),
        "n_items": n_items,
        "n_sellers": _to_int(values, ["n_sellers"], 1),
        "total_price": total_price,
        "total_freight": total_freight,
        "freight_ratio": _to_float(values, ["freight_ratio"], freight_ratio),
        "total_weight_g": _to_float(values, ["total_weight_g"], 500.0),
        "avg_photos": _to_float(values, ["avg_photos"], 1.0),
        "avg_desc_len": _to_float(values, ["avg_desc_len"], 200.0),
        "n_payments": _to_int(values, ["n_payments"], 1),
        "is_cod": _to_int(values, ["is_cod"], 0),
        "purchase_month": purchase_month,
        "purchase_dow": purchase_dow,
        "purchase_hour": _to_int(values, ["purchase_hour"], 12),
        "is_weekend": int(purchase_dow >= 5),
        "estimated_days": _to_float(values, ["estimated_days"], 5.0),
        "approval_hours": _to_float(values, ["approval_hours"], 2.0),
    }

    expected_cols = list(getattr(delivery_model, "feature_names_in_", DELIVERY_FEATURES))
    return pd.DataFrame([[row.get(col, 0.0) for col in expected_cols]], columns=expected_cols)


def translate_review(text: str) -> tuple[str, bool]:
    cleaned = (text or "").strip()
    if not cleaned:
        return "", False
    try:
        translated = GoogleTranslator(source="auto", target="en").translate(cleaned)
        if translated and str(translated).strip():
            return str(translated).strip(), True
    except Exception:
        pass
    return cleaned, False


def predict_sentiment(text: str) -> tuple[str, float, str, bool]:
    translated_text, translation_ok = translate_review(text)
    seq = tokenizer.texts_to_sequences([translated_text.lower()])
    padded = pad_sequences(seq, maxlen=MAX_LEN, padding="post", truncating="post")
    probs = sentiment_model.predict(padded, verbose=0)[0]
    pred_idx = int(np.argmax(probs))
    label = SENTIMENT_LABELS[pred_idx] if pred_idx < len(SENTIMENT_LABELS) else "Positive"
    confidence = float(probs[pred_idx])
    return label, confidence, translated_text, translation_ok


def predict_segment(total_price: float, n_items: int, is_late: int, freight_ratio: float) -> int:
    expected_cols = list(getattr(scaler, "feature_names_in_", SEGMENT_FEATURES))
    values = {
        "total_price": float(total_price),
        "n_items": float(n_items),
        "is_late": float(is_late),
        "freight_ratio": float(freight_ratio),
    }
    seg_df = pd.DataFrame([[values.get(col, 0.0) for col in expected_cols]], columns=expected_cols)
    scaled = scaler.transform(seg_df)
    return int(kmeans_model.predict(scaled)[0])


def _wants_json() -> bool:
    accept = request.headers.get("Accept", "")
    return (
        request.is_json
        or request.headers.get("X-Requested-With") == "XMLHttpRequest"
        or "application/json" in accept
    )


# 4. ROUTES & PREDICTION ENDPOINT
@app.route("/", methods=["GET"])
def home():
    return render_template("index.html")


@app.route("/predict", methods=["POST"])
def predict():
    try:
        if request.is_json:
            payload = request.get_json(silent=True) or {}
        else:
            payload = request.form.to_dict()

        delivery_df = build_delivery_df(payload)
        delivery_pred = int(delivery_model.predict(delivery_df)[0])
        delivery_status = "Late" if delivery_pred == 1 else "On-Time"

        review_text = str(
            payload.get("review_comment_message")
            or payload.get("review_text")
            or payload.get("comment_message")
            or ""
        )
        sentiment_label, confidence, translated_text, translation_ok = predict_sentiment(review_text)

        total_price = float(delivery_df["total_price"].iloc[0])
        n_items = float(delivery_df["n_items"].iloc[0])
        freight_ratio = float(delivery_df["freight_ratio"].iloc[0])
        segment_id = predict_segment(total_price, n_items, delivery_pred, freight_ratio)

        result = {
            "delivery_prediction": delivery_pred,
            "delivery_status": delivery_status,
            "sentiment": sentiment_label,
            "sentiment_confidence": round(confidence, 4),
            "segment": f"Cluster {segment_id}",
            "translated_review": translated_text,
            "translation_ok": translation_ok,
        }

        if _wants_json():
            return jsonify(result)

        return render_template(
            "index.html",
            prediction=result,
            delivery_status=delivery_status,
            sentiment=sentiment_label,
            segment=f"Cluster {segment_id}",
            translated_review=translated_text,
            translation_ok=translation_ok,
            form_values=payload,
        )
    except Exception as exc:
        if _wants_json():
            return jsonify({"error": str(exc)}), 500
        return render_template("index.html", error=f"Error: {exc}"), 500


# 5. APP LAUNCHER
def _open_browser():
    webbrowser.open_new("http://127.0.0.1:5000")


if __name__ == "__main__":
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        threading.Timer(1.2, _open_browser).start()
    app.run(host="127.0.0.1", port=5000, debug=False)