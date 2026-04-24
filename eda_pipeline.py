"""
E-Commerce EDA Pipeline — Olist Brazilian Dataset
Loads the Olist CSVs when available, otherwise generates realistic
synthetic data so the pipeline always produces output charts.

Download real data from:
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce
Place all CSVs in a 'data/' folder before running.
"""

from __future__ import annotations

import os
import warnings
from typing import Dict

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

warnings.filterwarnings("ignore")
sns.set_theme(style="whitegrid", palette="muted")
os.makedirs("outputs", exist_ok=True)


# ---------------------------------------------------------------------------
# 1. DATA LOADING / SYNTHETIC GENERATION
# ---------------------------------------------------------------------------

DATA_FILES = {
    "orders": "data/olist_orders_dataset.csv",
    "order_items": "data/olist_order_items_dataset.csv",
    "customers": "data/olist_customers_dataset.csv",
    "products": "data/olist_products_dataset.csv",
    "reviews": "data/olist_order_reviews_dataset.csv",
    "payments": "data/olist_order_payments_dataset.csv",
}


def _generate_synthetic_master() -> pd.DataFrame:
    """
    Generates ~8,000 rows of realistic e-commerce order data covering
    the same columns used by the real Olist dataset pipeline.
    """
    rng = np.random.default_rng(42)
    n = 8_000

    categories = [
        "bed_bath_table", "health_beauty", "sports_leisure", "computers_accessories",
        "furniture_decor", "housewares", "watches_gifts", "telephony", "toys",
        "garden_tools", "auto", "cool_stuff", "electronics", "books_general_interest",
        "fashion_bags_accessories",
    ]
    cat_weights = [0.12, 0.11, 0.10, 0.09, 0.08, 0.08, 0.07, 0.06, 0.06,
                   0.05, 0.05, 0.04, 0.04, 0.03, 0.02]

    states = ["SP", "RJ", "MG", "RS", "PR", "SC", "BA", "GO", "ES", "PE"]
    state_w = [0.42, 0.13, 0.11, 0.07, 0.07, 0.05, 0.04, 0.03, 0.03, 0.05]

    purchase_dates = pd.date_range("2017-01-01", "2018-08-31", periods=n)
    idx = rng.permutation(n)
    purchase_dates = purchase_dates[idx]

    price = rng.lognormal(mean=4.0, sigma=0.8, size=n).clip(10, 800).round(2)
    freight = (price * rng.uniform(0.05, 0.25, n)).round(2)
    review_scores = rng.choice([1, 2, 3, 4, 5], n,
                               p=[0.08, 0.07, 0.10, 0.25, 0.50])

    df = pd.DataFrame({
        "order_id": [f"ORD{i:06d}" for i in range(n)],
        "customer_unique_id": [f"CUST{rng.integers(0, int(n * 0.6)):06d}" for _ in range(n)],
        "order_purchase_timestamp": purchase_dates,
        "order_status": "delivered",
        "product_category_name_english": rng.choice(categories, n, p=cat_weights),
        "price": price,
        "freight_value": freight,
        "order_value": price + freight,
        "review_score": review_scores,
        "customer_state": rng.choice(states, n, p=state_w),
        "payment_type": rng.choice(
            ["credit_card", "boleto", "voucher", "debit_card"],
            n, p=[0.74, 0.19, 0.05, 0.02]
        ),
    })
    df["purchase_month"] = df["order_purchase_timestamp"].dt.to_period("M")
    print(f"[DATA]  Generated synthetic dataset  {len(df):,} rows")
    return df


def load_data() -> pd.DataFrame:
    """Loads Olist CSVs or falls back to synthetic data."""
    required = ["orders", "order_items", "customers", "products", "reviews"]
    dfs: Dict[str, pd.DataFrame] = {}

    for name in required:
        path = DATA_FILES[name]
        if os.path.exists(path):
            dfs[name] = pd.read_csv(path)
            print(f"[LOAD]  {name:<20} {len(dfs[name]):>8,} rows")

    if len(dfs) < 3:
        print("[INFO]  Kaggle CSVs not found — using synthetic data (run is fully self-contained)")
        return _generate_synthetic_master()

    # --- Real data: join and standardise ---
    orders = dfs["orders"].copy()
    items = dfs["order_items"].copy()
    customers = dfs["customers"].copy()
    products = dfs["products"].copy()
    reviews = dfs.get("reviews", pd.DataFrame())

    for col in ["order_purchase_timestamp", "order_delivered_customer_date",
                "order_estimated_delivery_date"]:
        if col in orders.columns:
            orders[col] = pd.to_datetime(orders[col])

    df = (
        orders
        .merge(items, on="order_id", how="inner")
        .merge(customers, on="customer_id", how="left")
        .merge(products[["product_id", "product_category_name_english"]].drop_duplicates(),
               on="product_id", how="left")
    )
    if not reviews.empty:
        df = df.merge(
            reviews[["order_id", "review_score"]].drop_duplicates("order_id"),
            on="order_id", how="left",
        )

    df = df[df["order_status"] == "delivered"].copy()
    df["order_value"] = df["price"] + df["freight_value"]
    df["purchase_month"] = df["order_purchase_timestamp"].dt.to_period("M")
    return df


# ---------------------------------------------------------------------------
# 2. KEY METRICS
# ---------------------------------------------------------------------------

def compute_kpis(df: pd.DataFrame) -> dict:
    return {
        "total_orders": df["order_id"].nunique(),
        "total_customers": df["customer_unique_id"].nunique(),
        "gross_revenue_R$": f"R$ {df['order_value'].sum():,.0f}",
        "avg_order_value_R$": f"R$ {df['order_value'].mean():.2f}",
        "avg_review_score": round(df["review_score"].mean(), 2) if "review_score" in df else "N/A",
    }


# ---------------------------------------------------------------------------
# 3. VISUALISATIONS
# ---------------------------------------------------------------------------

def plot_monthly_revenue(df: pd.DataFrame):
    monthly = (
        df.groupby("purchase_month")["order_value"]
        .sum()
        .reset_index()
    )
    monthly["purchase_month"] = monthly["purchase_month"].astype(str)

    fig, ax = plt.subplots(figsize=(14, 5))
    ax.fill_between(range(len(monthly)), monthly["order_value"] / 1e3,
                    alpha=0.18, color="#4C72B0")
    ax.plot(range(len(monthly)), monthly["order_value"] / 1e3,
            marker="o", linewidth=2.5, color="#4C72B0", markersize=5)
    ax.set_xticks(range(len(monthly)))
    ax.set_xticklabels(monthly["purchase_month"], rotation=45, ha="right", fontsize=8)
    ax.set_title("Monthly Gross Revenue (R$ thousands)", fontsize=14, fontweight="bold", pad=14)
    ax.set_ylabel("Revenue (R$ 000s)")
    ax.set_xlabel("")
    sns.despine()
    plt.tight_layout()
    plt.savefig("outputs/01_monthly_revenue.png", dpi=150, bbox_inches="tight")
    plt.close()
    print("[PLOT]  01_monthly_revenue.png")


def plot_category_revenue(df: pd.DataFrame):
    top = (
        df.groupby("product_category_name_english")["order_value"]
        .sum()
        .sort_values(ascending=False)
        .head(12)
        .reset_index()
    )
    top.columns = ["category", "revenue"]
    top["category"] = top["category"].str.replace("_", " ").str.title()

    fig, ax = plt.subplots(figsize=(11, 6))
    bars = ax.barh(top["category"], top["revenue"] / 1e3,
                   color="#DD8452", edgecolor="white", height=0.65)
    for bar, val in zip(bars, top["revenue"] / 1e3):
        ax.text(bar.get_width() + 0.5, bar.get_y() + bar.get_height() / 2,
                f"R${val:.0f}k", va="center", fontsize=8)
    ax.set_title("Top 12 Product Categories by Revenue", fontsize=14, fontweight="bold", pad=14)
    ax.set_xlabel("Revenue (R$ 000s)")
    ax.invert_yaxis()
    sns.despine()
    plt.tight_layout()
    plt.savefig("outputs/02_category_revenue.png", dpi=150, bbox_inches="tight")
    plt.close()
    print("[PLOT]  02_category_revenue.png")


def plot_review_distribution(df: pd.DataFrame):
    if "review_score" not in df.columns:
        return
    counts = df["review_score"].value_counts().sort_index()
    colors = ["#d62728", "#ff7f0e", "#ffbb78", "#98df8a", "#2ca02c"]

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    axes[0].bar(counts.index.astype(str), counts.values,
                color=colors, edgecolor="white", width=0.6)
    axes[0].set_title("Review Score Distribution", fontsize=13, fontweight="bold")
    axes[0].set_xlabel("Review Score")
    axes[0].set_ylabel("Number of Orders")
    for i, v in enumerate(counts.values):
        axes[0].text(i, v + counts.max() * 0.01, f"{v:,}", ha="center", fontsize=9)

    pct = (counts / counts.sum() * 100).round(1)
    wedges, _, autotexts = axes[1].pie(
        counts, labels=[str(s) for s in counts.index],
        autopct="%1.1f%%", colors=colors,
        startangle=90, wedgeprops={"edgecolor": "white", "linewidth": 1.5},
    )
    axes[1].set_title("Review Score Share (%)", fontsize=13, fontweight="bold")

    plt.suptitle("Customer Satisfaction Analysis", fontsize=15, fontweight="bold", y=1.02)
    plt.tight_layout()
    plt.savefig("outputs/03_review_distribution.png", dpi=150, bbox_inches="tight")
    plt.close()
    print("[PLOT]  03_review_distribution.png")


def plot_payment_mix(df: pd.DataFrame):
    if "payment_type" not in df.columns:
        return
    mix = df["payment_type"].value_counts()
    mix.index = mix.index.str.replace("_", " ").str.title()
    colors = ["#4C72B0", "#DD8452", "#55A868", "#C44E52"]

    fig, ax = plt.subplots(figsize=(7, 7))
    wedges, texts, autotexts = ax.pie(
        mix, labels=mix.index, autopct="%1.1f%%",
        colors=colors[:len(mix)], startangle=140,
        wedgeprops={"edgecolor": "white", "linewidth": 2},
    )
    for at in autotexts:
        at.set_fontsize(10)
    ax.set_title("Payment Method Mix", fontsize=14, fontweight="bold")
    plt.tight_layout()
    plt.savefig("outputs/04_payment_mix.png", dpi=150, bbox_inches="tight")
    plt.close()
    print("[PLOT]  04_payment_mix.png")


def plot_revenue_by_state(df: pd.DataFrame):
    if "customer_state" not in df.columns:
        return
    state_rev = (
        df.groupby("customer_state")["order_value"]
        .sum()
        .sort_values(ascending=False)
        .head(10)
        .reset_index()
    )
    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.bar(state_rev["customer_state"], state_rev["order_value"] / 1e3,
                  color="#4C72B0", edgecolor="white", width=0.65)
    for bar, val in zip(bars, state_rev["order_value"] / 1e3):
        ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 0.5,
                f"R${val:.0f}k", ha="center", fontsize=9)
    ax.set_title("Revenue by State (Top 10)", fontsize=14, fontweight="bold", pad=14)
    ax.set_xlabel("State")
    ax.set_ylabel("Revenue (R$ 000s)")
    sns.despine()
    plt.tight_layout()
    plt.savefig("outputs/05_revenue_by_state.png", dpi=150, bbox_inches="tight")
    plt.close()
    print("[PLOT]  05_revenue_by_state.png")


# ---------------------------------------------------------------------------
# MAIN
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("\n[START] E-Commerce EDA Pipeline\n" + "=" * 42)
    df = load_data()
    print(f"\n[DATA]  Shape: {df.shape[0]:,} rows × {df.shape[1]} columns\n")

    kpis = compute_kpis(df)
    print("[KPIs]")
    for k, v in kpis.items():
        print(f"  {k:<30} {v}")

    print("\n[PLOT]  Generating output charts...")
    plot_monthly_revenue(df)
    plot_category_revenue(df)
    plot_review_distribution(df)
    plot_payment_mix(df)
    plot_revenue_by_state(df)
    print("\n[DONE]  All charts saved to outputs/")
