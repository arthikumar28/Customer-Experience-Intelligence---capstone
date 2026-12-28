from pathlib import Path
import pickle
import numpy as np
import pandas as pd
import tensorflow as tf
from deep_translator import GoogleTranslator
from tensorflow.keras.preprocessing.sequence import pad_sequences

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

reviews = pd.read_csv(DATA_DIR / "reviews_cleaned.csv")
text_col = "comment_message" if "comment_message" in reviews.columns else reviews.columns[0]
label_col = "sentiment" if "sentiment" in reviews.columns else None

keras_path = DATA_DIR / "sentiment_lstm_model.keras"
h5_path = DATA_DIR / "sentiment_lstm_model.h5"
model = tf.keras.models.load_model(keras_path if keras_path.exists() else h5_path)

with open(DATA_DIR / "tokenizer.pickle", "rb") as handle:
    tokenizer = pickle.load(handle)

# Sample up to 200 rows for a fast first check (increase or remove .head() for full audit)
sample = reviews.dropna(subset=[text_col]).head(200).copy()

translator = GoogleTranslator(source="auto", target="english")
translated_texts = []
translation_ok = []

for raw_text in sample[text_col].astype(str):
    cleaned_raw = raw_text.strip()
    if cleaned_raw == "" or cleaned_raw.lower() == "no comment provided":
        translated_texts.append("")
        translation_ok.append(False)
        continue
    try:
        out = translator.translate(cleaned_raw)
        if out and out.strip() != "":
            translated_texts.append(out.strip())
            translation_ok.append(True)
        else:
            translated_texts.append(cleaned_raw)
            translation_ok.append(False)
    except Exception:
        translated_texts.append(cleaned_raw)
        translation_ok.append(False)

sample["translated_text"] = translated_texts
sample["translation_ok"] = translation_ok

seqs = tokenizer.texts_to_sequences(sample["translated_text"].tolist())
padded = pad_sequences(seqs, maxlen=100, padding="post", truncating="post")
probs = model.predict(padded, verbose=0)
pred_ids = np.argmax(probs, axis=1)

id_to_label = {0: "Negative", 1: "Neutral", 2: "Positive"}
sample["pred_sentiment"] = [id_to_label.get(int(i), "Positive") for i in pred_ids]
sample["max_prob"] = np.max(probs, axis=1).round(3)
sample["oov_rate"] = [
    round(sum(1 for tok in seq if tok in (0, 1)) / max(len(seq), 1), 2) for seq in seqs
]

print("Translation success rate:", round(sample["translation_ok"].mean() * 100, 1), "%")
print("\nPredicted sentiment counts:")
print(sample["pred_sentiment"].value_counts())

if label_col and label_col in sample.columns:
    gt = sample[label_col].astype(str).str.strip().str.title()
    pred = sample["pred_sentiment"].astype(str).str.strip().str.title()
    print("\nAgreement with ground-truth sentiment:", round((gt == pred).mean() * 100, 1), "%")
    print(pd.crosstab(gt, pred, rownames=["Actual"], colnames=["Predicted"]))

audit_path = DATA_DIR / "multilingual_audit.csv"
sample[[text_col, "translated_text", "translation_ok", "pred_sentiment", "max_prob", "oov_rate"]].to_csv(
    audit_path, index=False
)
print("\nSaved audit report to:", audit_path)