# E-Commerce Delivery Performance & Customer Retention Analysis (Olist)

End-to-end **Business Operations Data Analytics** portfolio project built around the [Brazilian E-Commerce Public Dataset by Olist (Kaggle)](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).

> **Data Source Notice:** This repository ships with a **synthetic demo data generator** (`scripts/01_generate_sample_data.py`) that mimics all 9 Olist CSV tables so the entire pipeline runs immediately without waiting for a Kaggle download. Every output clearly displays whether it used `SYNTHETIC_DEMO` or `REAL_OLIST_KAGGLE` data. See **Switch to Real Kaggle Olist Data** below to regenerate all outputs on the real 100k-order dataset in one command.

---

## Business Problem & Questions Investigated

Management faces complaints about late deliveries, cancellations, and churn without knowing which operational failures drive revenue loss. This project answers all 6 core questions:

1. **Which cities and states have the highest delivery delays?** (with volume thresholds & national benchmark variance)
2. **Do late deliveries lead to lower customer ratings?** (review score drop & 1-star review spike by delay bucket)
3. **Which sellers or delivery partners cause the most delays?** (seller dispatch handling vs. inter-state carrier transit decomposition)
4. **What percentage of customers place repeat orders?** (computed via `customer_unique_id` + first-order delivery impact on retention)
5. **Which customer segments are at risk of leaving?** (RFM + delivery-experience churn risk segmentation & cohort matrix)
6. **How much revenue is associated with delayed or cancelled orders?** (direct late/cancelled GMV + projected repeat-churn loss)

---

## Tech Stack

- **Python** (`pandas`, `numpy`, `matplotlib`) — Data cleaning, quality audit, ETL, RFM & cohort modeling, 8 publication-grade charts
- **SQL / SQLite** — Normalized 9-table schema, fan-out-safe analytical view (`vw_order_master`), CTEs, subqueries, `RANK()`, `ROW_NUMBER()`, `NTILE(5)`, and `LAG()` window functions
- **Excel** — Multi-sheet initial data validation & SLA ROI workbook (`.xlsx`) with live formulas, conditional styling, frozen headers, and auto-filters
- **Power BI** — Star schema modeling blueprint, copy-paste DAX measures library, custom JSON theme, **plus** a self-contained interactive 4-page HTML dashboard preview

---

## Project Structure

```text
olist-delivery-retention-analysis/
├── run_all.py                                # One-command end-to-end pipeline
├── requirements.txt
├── data/
│   ├── raw/                                  # Drop real Kaggle Olist CSVs here (or auto-generated demo)
│   └── processed/
│       ├── olist.db                          # Normalized SQLite database + vw_order_master view
│       ├── orders_clean.csv                  # 1 row per order (Power BI fact table)
│       ├── customer_rfm.csv                  # Customer RFM & churn risk segments
│       ├── seller_performance.csv            # Seller handling vs transit scorecards
│       ├── city_delays.csv                   # High-risk cities (min 30 orders)
│       ├── state_delays.csv                  # State SLA variance & risk tiers
│       ├── shipping_lanes.csv                # Inter-state carrier lane proxy
│       ├── monthly_trend.csv                 # Monthly GMV, late rate & MoM delta
│       ├── monthly_cohort_retention.csv      # Cohort retention matrix (M+0 to M+11)
│       ├── priority_retention_list.csv       # Actionable win-back / service recovery target list
│       ├── data_quality_audit.csv            # Table-level QA audit log
│       └── summary_metrics.json              # Machine-readable KPI summary
├── sql/
│   ├── 01_schema_and_indexes.sql             # 9-table schema, indexes & vw_order_master view
│   └── 02_business_analysis_queries.sql      # Portfolio SQL queries (Q0–Q7)
├── scripts/
│   ├── 01_generate_sample_data.py            # Synthetic Olist-schema demo generator
│   ├── 02_clean_and_build_db.py              # Validation, cleaning, SQLite ETL & CSV exports
│   ├── 03_eda_and_visuals.py                 # Generates 8 executive matplotlib charts
│   ├── 04_build_excel_validation.py          # Builds multi-sheet .xlsx with live Excel formulas
│   ├── 05_build_dashboard_html.py            # Builds interactive offline 4-page HTML dashboard
│   └── 06_generate_executive_report.py       # Populates EXECUTIVE_REPORT.md dynamically
├── powerbi/
│   ├── POWERBI_DASHBOARD_GUIDE.md            # Star schema & 4-page layout blueprint
│   ├── dax_measures.dax                      # Ready-to-paste DAX measures
│   └── olist_theme.json                      # Custom corporate Power BI theme
└── reports/
    ├── EXECUTIVE_REPORT.md                   # Complete findings & business recommendations
    ├── olist_initial_data_validation.xlsx    # 7-sheet Excel workbook with live formulas
    ├── olist_management_dashboard.html       # Interactive 4-page browser dashboard
    └── figures/                              # 8 high-resolution PNG charts
```

---

## Quick Start

### 1. Run the Full Pipeline (Demo Mode)
```powershell
python run_all.py
```

### 2. Switch to Real Kaggle Olist Data
1. Download the 9 CSV files from [Kaggle — Brazilian E-Commerce Public Dataset (Olist)](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
2. Extract all 9 CSVs into `data/raw/` (replacing the synthetic files).
3. Delete `data/raw/DATA_SOURCE.txt`.
4. Re-run:
```powershell
python run_all.py
```
Every SQL table, CSV export, chart, Excel workbook formula, HTML dashboard, and executive report automatically refreshes with the **real Olist numbers** and flips its badge from `SYNTHETIC_DEMO` to `REAL_OLIST_KAGGLE`.

---

## Key Real-World Analyst Nuances Built In

1. **`customer_unique_id` vs. `customer_id`:** In Olist, `customer_id` is regenerated for every order. Grouping by `customer_id` erroneously reports a 0% repeat rate. This project strictly tracks `customer_unique_id`.
2. **Preventing Join Fan-Out:** Joining `orders` directly to `order_items`, `order_payments`, and `order_reviews` multiplies rows and inflates GMV. `vw_order_master` pre-aggregates items and payments and selects the latest review via `ROW_NUMBER()` so the fact table stays strictly **1 row per order**.
3. **No Explicit `carrier_id`:** Because Olist omits carrier identifiers, we decompose delay into **Seller Handling** (`delivered_carrier - approved_at` & `shipping_limit_date` breaches) vs. **Carrier Transit** (`delivered_customer - delivered_carrier`) by `seller_state -> customer_state` shipping lane.
4. **Volume Thresholding:** City, seller, and lane rankings enforce minimum order thresholds (`>=30`, `>=15`, `>=50`) so 1-order outliers don't distort management priorities.
