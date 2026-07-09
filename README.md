# E-Commerce SQL Analytics — Olist Dataset
[![Python](https://img.shields.io/badge/Python-3.8+-green)](https://python.org)
[![SQL](https://img.shields.io/badge/SQL-10%2B%20Analytical%20Queries-blue)](sql/ecommerce_analysis.sql)
[![DuckDB](https://img.shields.io/badge/Engine-DuckDB-yellow)](https://duckdb.org/)

## Business Problem

An e-commerce business needs to understand: which customers are most valuable, which products drive revenue, where deliveries are failing, and whether customers are coming back. This project answers all four questions using SQL analytics on the Olist Brazilian E-Commerce dataset (100K+ orders).

## Dataset

| Source | Details |
|--------|---------|
| [Olist Brazilian E-Commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) | 100K orders, 9 relational tables, 2016–2018 |
| Tables used | orders, order_items, customers, products, reviews, payments, sellers, geolocation |

## SQL Analytics (10 production-ready queries)

See [`sql/ecommerce_analysis.sql`](sql/ecommerce_analysis.sql):

| Query | Technique | Business Question |
|-------|-----------|-------------------|
| Business KPI scorecard | Aggregation | Revenue, AOV, customer count |
| Monthly revenue trend | Window function `LAG()` | MoM growth rate |
| Customer LTV cohort | CTE + `DATE_TRUNC` | Lifetime value by acquisition month |
| Category performance | Multi-table join | Which categories drive revenue? |
| Delivery vs satisfaction | CASE + window | Do late deliveries hurt ratings? |
| Repeat purchase rate | CTE + conditional aggregation | What % of customers return? |
| Seller performance ranking | `RANK()` window | Top sellers by revenue |
| Payment method mix | Proportion window | Credit card vs boleto split |
| Geographic distribution | Group by state/city | Where are customers located? |
| NPS proxy by category | Promoter/detractor ratio | Which categories have best reviews? |

## Python EDA Pipeline

`eda_pipeline.py` runs fully self-contained (synthetic data activates if Kaggle CSVs are absent).

**The charts committed below were generated from the synthetic fallback**, since the Olist CSVs
require a Kaggle login and are not redistributable here — treat them as pipeline demos, not real
Olist findings. To regenerate them from real data, download the
[Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) into `data/` and
rerun the pipeline (it prints which source it loaded). The SQL queries above, by contrast, are
written for and only meaningful against the real Olist schema.

| Output | Chart (synthetic demo) |
|--------|-------|
| Monthly revenue trend | ![Monthly Revenue](outputs/01_monthly_revenue.png) |
| Category revenue | ![Category Revenue](outputs/02_category_revenue.png) |
| Review distribution | ![Reviews](outputs/03_review_distribution.png) |
| Payment mix | ![Payments](outputs/04_payment_mix.png) |
| Revenue by state | ![By State](outputs/05_revenue_by_state.png) |

## Quickstart

```bash
git clone https://github.com/Shreya-Macherla/Ecommerce-SQL-Analytics
cd Ecommerce-SQL-Analytics
pip install -r requirements.txt

# Download Olist dataset from Kaggle and place CSVs in data/
# https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce

# Run EDA pipeline
python eda_pipeline.py

# Run SQL queries (DuckDB — no server needed)
python -c "import duckdb; duckdb.sql(open('sql/ecommerce_analysis.sql').read())"
```

## Repository Structure

```
Ecommerce-SQL-Analytics/
├── sql/
│   └── ecommerce_analysis.sql   # 10 analytical SQL queries
├── eda_pipeline.py               # Python EDA + visualisation pipeline
├── data/                         # Place Kaggle CSVs here (gitignored)
├── outputs/                      # Generated charts
├── requirements.txt
└── README.md
```

## Tools

`Python 3.8` `SQL` `DuckDB` `Pandas` `Matplotlib` `Seaborn`
