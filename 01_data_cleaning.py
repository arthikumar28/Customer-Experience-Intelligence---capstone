from pathlib import Path
import pandas as pd

data_dir = Path(r"C:\Users\intrea\Desktop\Customer Experience Intelligence - capstone\data")
files_list = [
    "cleaned_reviews.csv",
    "customers.csv",
    "geolocation.csv",
    "order_items.csv",
    "orders.csv",
    "payments.csv",
    "product_category_translation.csv",
    "products.csv",
    "reviews.csv",
    "sellers.csv",
]

# 1. Check duplicates and nulls across all files
for filename in files_list:
    df = pd.read_csv(data_dir / filename)
    dup_count = df.duplicated().sum()
    null_cols = df.isnull().sum()
    null_cols = null_cols[null_cols > 0]
    print(f"{filename}: rows={len(df)}, duplicates={dup_count}, null_cols={null_cols.to_dict()}")

# 2. Load reviews, fill nulls, remove exact duplicates
reviews = pd.read_csv(data_dir / "reviews.csv")
reviews = reviews.drop_duplicates().copy()

mask_high = reviews["reason_category"].isnull() & (reviews["review_score"] >= 4)
mask_low = reviews["reason_category"].isnull() & (reviews["review_score"] <= 3)
reviews.loc[mask_high, "reason_category"] = "No Issue/Satisfied"
reviews.loc[mask_low, "reason_category"] = "Quality/Delivery Issue"
reviews["comment_message"] = reviews["comment_message"].fillna("No Comment Provided")

# 3. Basic target & sentiment columns
reviews["is_bad_review"] = (reviews["review_score"] <= 3).astype(int)

sentiments = []
for score in reviews["review_score"]:
    if score >= 4:
        sentiments.append("Positive")
    elif score == 3:
        sentiments.append("Neutral")
    else:
        sentiments.append("Negative")
reviews["sentiment"] = sentiments

reviews.to_csv(data_dir / "reviews_cleaned.csv", index=False)
print("Saved reviews_cleaned.csv | Remaining nulls:", reviews.isnull().sum().sum())

from pathlib import Path
print("Current working folder:", Path.cwd().resolve())


