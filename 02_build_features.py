"""
STEP 2 - Build ONE modelling table (one row per delivered order).
Run:  python 02_build_features.py
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent
if (ROOT_DIR / "data" / "orders.csv").exists():
    D = ROOT_DIR / "data"
else:
    D = ROOT_DIR / "data_clean"

dates = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]

orders = pd.read_csv(D / "orders.csv", parse_dates=dates)
customers = pd.read_csv(D / "customers.csv")
items = pd.read_csv(D / "order_items.csv")
products = pd.read_csv(D / "products.csv")
sellers = pd.read_csv(D / "sellers.csv")
payments = pd.read_csv(D / "payments.csv")
reviews = pd.read_csv(D / "reviews.csv")

# Derive review targets if missing in reviews (1).csv
scores = pd.to_numeric(reviews["review_score"], errors="coerce")
if "is_bad_review" not in reviews.columns:
    reviews["is_bad_review"] = (scores <= 2).astype(int)
if "sentiment" not in reviews.columns:
    reviews["sentiment"] = np.where(
        scores <= 2, "Negative", np.where(scores == 3, "Neutral", "Positive")
    )
reviews["review_comment_message"] = (
    reviews["review_comment_message"].fillna("").astype(str).str.strip()
)
reviews = reviews.drop_duplicates(subset=["order_id"]).copy()

# 1. Keep only delivered orders
df = orders[orders["order_status"] == "delivered"].copy()

# 2. Customer info
df = df.merge(
    customers[["customer_id", "customer_unique_id", "customer_city", "customer_state"]],
    on="customer_id",
    how="left",
)

# 3. Item + product + seller info (aggregate to one row per order)
it = items.merge(products, on="product_id", how="left").merge(
    sellers[["seller_id", "seller_state"]], on="seller_id", how="left"
)
agg = (
    it.groupby("order_id")
    .agg(
        n_items=("order_item_id", "count"),
        n_sellers=("seller_id", "nunique"),
        total_price=("price", "sum"),
        total_freight=("freight_value", "sum"),
        total_weight_g=("product_weight_g", "sum"),
        avg_photos=("product_photos_qty", "mean"),
        avg_desc_len=("product_description_lenght", "mean"),
        main_category=("product_category_name", "first"),
        seller_state=("seller_state", "first"),
    )
    .reset_index()
)
df = df.merge(agg, on="order_id", how="left")
df["same_state"] = (df["customer_state"] == df["seller_state"]).astype(int)
df["freight_ratio"] = np.where(
    df["total_price"] > 0, df["total_freight"] / df["total_price"], 0.0
)

# 4. Payment info
pay = (
    payments.groupby("order_id")
    .agg(
        n_payments=("payment_sequential", "count"),
        payment_type=("payment_type", "first"),
    )
    .reset_index()
)
df = df.merge(pay, on="order_id", how="left")
df["is_cod"] = (df["payment_type"].astype(str).str.upper() == "COD").astype(int)

# 5. Time features
t = df["order_purchase_timestamp"]
df["purchase_month"] = t.dt.month
df["purchase_dow"] = t.dt.dayofweek
df["purchase_hour"] = t.dt.hour
df["is_weekend"] = (t.dt.dayofweek >= 5).astype(int)
df["estimated_days"] = (df["order_estimated_delivery_date"] - t).dt.days
df["approval_hours"] = (df["order_approved_at"] - t).dt.total_seconds() / 3600

# 6. Review info (target for classification + text for NLP)
review_cols = [
    "order_id",
    "review_score",
    "is_bad_review",
    "sentiment",
    "review_return_reason_category",
    "customer_language",
    "review_comment_message",
]
df = df.merge(reviews[review_cols], on="order_id", how="left")

# 7. Keep tidy column set
keep = [
    "order_id",
    "customer_id",
    "customer_unique_id",
    "customer_state",
    "customer_city",
    "seller_state",
    "same_state",
    "n_items",
    "n_sellers",
    "total_price",
    "total_freight",
    "freight_ratio",
    "total_weight_g",
    "avg_photos",
    "avg_desc_len",
    "main_category",
    "payment_type",
    "n_payments",
    "is_cod",
    "purchase_month",
    "purchase_dow",
    "purchase_hour",
    "is_weekend",
    "estimated_days",
    "approval_hours",
    "order_purchase_timestamp",
    "delivery_time_days",
    "is_late",
    "review_score",
    "is_bad_review",
    "sentiment",
    "review_return_reason_category",
    "customer_language",
    "review_comment_message",
]
present_keep = [c for c in keep if c in df.columns]
df = df[present_keep]

output_path = D / "order_features.csv"
df.to_csv(output_path, index=False)
print("Saved", df.shape, "->", output_path)