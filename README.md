# Customer Experience Intelligence Platform

End-to-end data cleaning, feature engineering, machine learning, artifact verification, and Flask web application for e-commerce delivery delay prediction, customer segmentation, and review sentiment analysis.

## Repository Structure

```text
Customer-Experience-Intelligence---capstone/
├── 01_data_cleaning.py
├── 02_build_features.py
├── 02_build_features01.py
├── 03_machine_learning.py
├── evaluate_multilingual_reviews.py
├── verify_artifacts.py
├── README.md
├── data/
│   ├── customers.csv
│   ├── geolocation.csv
│   ├── order_items.csv
│   ├── orders.csv
│   ├── payments.csv
│   ├── product_category_translation.csv
│   ├── products.csv
│   ├── reviews.csv
│   ├── sellers.csv
│   ├── order_features.csv
│   ├── reviews_cleaned.csv
│   ├── multilingual_audit.csv
│   ├── delivery_model.pkl
│   ├── kmeans_model.pkl
│   ├── scaler.pkl
│   ├── sentiment_lstm_model.keras
│   └── tokenizer.pickle
└── webapp/
    ├── app.py
    └── templates/
        └── index.html
