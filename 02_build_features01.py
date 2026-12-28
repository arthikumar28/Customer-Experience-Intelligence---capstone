# 1. IMPORTS & PATHS
from pathlib import Path
import numpy as np
import pandas as pd

DATA_DIR = Path(r"C:\Users\intrea\Desktop\Customer Experience Intelligence - capstone\data")

# 2. LOAD SOURCE TABLES
orders = pd.read_csv(DATA_DIR / "orders.csv")
customers = pd.read_csv(DATA_DIR / "customers.csv")
items = pd.read_csv(DATA_DIR / "order_items.csv")
products = pd.read_csv(DATA_DIR / "products.csv")
sellers = pd.read_csv(DATA_DIR / "sellers.csv")
payments = pd.read_csv(DATA_DIR / "payments.csv")

cleaned_reviews_path = DATA_DIR / "reviews_cleaned.csv"
if cleaned_reviews_path.exists():
    reviews = pd.read_csv(cleaned_reviews_path)
else:
    reviews = pd.read_csv(DATA_DIR / "reviews.csv")

# 3. PARSE DATES & FILTER DELIVERED ORDERS
date_cols = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]
for col in date_cols:
    if col in orders.columns:
        orders[col] = pd.to_datetime(orders[col], errors="coerce")

if "order_status" in orders.columns:
    df = orders[orders["order_status"] == "delivered"].copy()
else:
    df = orders.copy()

# 4. MERGE CUSTOMERS
customer_cols = [
    c
    for c in ["customer_id", "customer_unique_id", "customer_city", "customer_state"]
    if c in customers.columns
]
df = df.merge(customers[customer_cols], on="customer_id", how="left")

# 5. MERGE ITEMS, PRODUCTS & (SAFE) SELLERS, THEN AGGREGATE PER ORDER
items_merged = items.merge(products, on="product_id", how="left")

if "seller_id" in items_merged.columns and "seller_id" in sellers.columns:
    seller_cols = [c for c in ["seller_id", "seller_state"] if c in sellers.columns]
    items_merged = items_merged.merge(sellers[seller_cols], on="seller_id", how="left")
else:
    print("Warning: 'seller_id' not found. items_merged cols:", list(items_merged.columns))
    print("sellers cols:", list(sellers.columns))

# 5. AGGREGATE ITEMS, PRODUCTS & SELLERS PER ORDER
items_merged = items.merge(products, on="product_id", how="left")

if "seller_id" in items_merged.columns and "seller_id" in sellers.columns:
    seller_cols = [c for c in ["seller_id", "seller_state"] if c in sellers.columns]
    items_merged = items_merged.merge(sellers[seller_cols], on="seller_id", how="left")
else:
    print("Skipping sellers merge: 'seller_id' not found in sellers table.")

agg_spec = {}
if "order_item_id" in items_merged.columns:
    agg_spec["n_items"] = ("order_item_id", "count")
if "seller_id" in items_merged.columns:
    agg_spec["n_sellers"] = ("seller_id", "nunique")
if "price" in items_merged.columns:
    agg_spec["total_price"] = ("price", "sum")
if "freight_value" in items_merged.columns:
    agg_spec["total_freight"] = ("freight_value", "sum")
if "product_weight_g" in items_merged.columns:
    agg_spec["total_weight_g"] = ("product_weight_g", "sum")
if "product_photos_qty" in items_merged.columns:
    agg_spec["avg_photos"] = ("product_photos_qty", "mean")
if "product_description_lenght" in items_merged.columns:
    agg_spec["avg_desc_len"] = ("product_description_lenght", "mean")
if "product_category_name" in items_merged.columns:
    agg_spec["main_category"] = ("product_category_name", "first")
if "seller_state" in items_merged.columns:
    agg_spec["seller_state"] = ("seller_state", "first")

if agg_spec:
    order_agg = items_merged.groupby("order_id").agg(**agg_spec).reset_index()
    df = df.merge(order_agg, on="order_id", how="left")

# 6. FREIGHT RATIO & SAME-STATE INDICATOR
if "total_price" not in df.columns:
    df["total_price"] = 0.0
if "total_freight" not in df.columns:
    df["total_freight"] = 0.0

df["total_price"] = pd.to_numeric(df["total_price"], errors="coerce").fillna(0.0)
df["total_freight"] = pd.to_numeric(df["total_freight"], errors="coerce").fillna(0.0)

freight_ratio = np.zeros(len(df), dtype=float)
pos_mask = df["total_price"] > 0
freight_ratio[pos_mask] = (
    df.loc[pos_mask, "total_freight"] / df.loc[pos_mask, "total_price"]
)
df["freight_ratio"] = freight_ratio

if "customer_state" in df.columns and "seller_state" in df.columns:
    df["same_state"] = (df["customer_state"] == df["seller_state"]).astype(int)
else:
    df["same_state"] = 0

# 7. PAYMENT AGGREGATION
payment_agg_spec = {}
if "payment_sequential" in payments.columns:
    payment_agg_spec["n_payments"] = ("payment_sequential", "count")
if "payment_type" in payments.columns:
    payment_agg_spec["payment_type"] = ("payment_type", "first")
if "payment_value" in payments.columns:
    payment_agg_spec["payment_value"] = ("payment_value", "sum")

if payment_agg_spec:
    pay_agg = payments.groupby("order_id").agg(**payment_agg_spec).reset_index()
    df = df.merge(pay_agg, on="order_id", how="left")

if "payment_type" in df.columns:
    df["is_cod"] = (df["payment_type"].astype(str).str.upper() == "COD").astype(int)
else:
    df["is_cod"] = 0

# 8. TIME & DELIVERY TARGET FEATURES
purchase_ts = df["order_purchase_timestamp"]
df["purchase_month"] = purchase_ts.dt.month
df["purchase_dow"] = purchase_ts.dt.dayofweek
df["purchase_hour"] = purchase_ts.dt.hour
df["is_weekend"] = (purchase_ts.dt.dayofweek >= 5).astype(int)

if "order_estimated_delivery_date" in df.columns:
    df["estimated_days"] = (
        df["order_estimated_delivery_date"] - purchase_ts
    ).dt.total_seconds() / 86400.0

if "order_approved_at" in df.columns:
    approval_hours = (df["order_approved_at"] - purchase_ts).dt.total_seconds() / 3600.0
    df["approval_hours"] = approval_hours.clip(lower=0)

if "order_delivered_customer_date" in df.columns:
    df["delivery_time_days"] = (
        df["order_delivered_customer_date"] - purchase_ts
    ).dt.total_seconds() / 86400.0
    if "order_estimated_delivery_date" in df.columns:
        df["is_late"] = (
            df["order_delivered_customer_date"] > df["order_estimated_delivery_date"]
        ).astype(int)

# 9. MERGE REVIEWS & SAVE MODELLING TABLE
review_cols = [
    c
    for c in [
        "order_id",
        "review_score",
        "is_bad_review",
        "sentiment",
        "reason_category",
        "comment_message",
    ]
    if c in reviews.columns
]
reviews_dedup = reviews[review_cols].drop_duplicates(subset=["order_id"]).copy()
df = df.merge(reviews_dedup, on="order_id", how="left")

output_path = DATA_DIR / "order_features.csv"
df.to_csv(output_path, index=False)
print(f"Saved {output_path} with shape: {df.shape}")
