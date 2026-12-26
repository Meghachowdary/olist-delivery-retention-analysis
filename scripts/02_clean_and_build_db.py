"""
02_clean_and_build_db.py
------------------------
1. Loads all 9 Olist CSV tables (works identically for REAL Kaggle Olist CSVs
   and the synthetic demo dataset).
2. Runs initial data quality validation checks and exports data_quality_audit.csv.
3. Cleans text casing, trims whitespace, enforces numeric/date integrity,
   deduplicates geolocation by zip prefix, and loads into SQLite using
   sql/01_schema_and_indexes.sql.
4. Executes analytical aggregations (mirroring sql/02_business_analysis_queries.sql)
   and exports Power BI-ready flat CSV tables + summary_metrics.json into
   data/processed/.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
PROC_DIR = ROOT / "data" / "processed"
SCHEMA_SQL = ROOT / "sql" / "01_schema_and_indexes.sql"
DB_PATH = PROC_DIR / "olist.db"


def detect_data_source() -> str:
    marker = RAW_DIR / "DATA_SOURCE.txt"
    if marker.exists() and "SYNTHETIC_DEMO" in marker.read_text(encoding="utf-8"):
        return "SYNTHETIC_DEMO"
    return "REAL_OLIST_KAGGLE"


def clean_city_series(s: pd.Series) -> pd.Series:
    return (
        s.astype(str)
        .str.strip()
        .str.lower()
        .str.replace(r"\s+", " ", regex=True)
        .replace({"nan": np.nan, "": np.nan})
    )


def clean_state_series(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.upper().replace({"NAN": np.nan, "": np.nan})


def normalize_zip(s: pd.Series) -> pd.Series:
    return s.astype(str).str.replace(r"\.0$", "", regex=True).str.strip().str.zfill(5)


def audit_table(name: str, df: pd.DataFrame, pk_cols: list[str], date_col: str | None = None) -> dict:
    total_rows = len(df)
    total_cells = max(1, df.shape[0] * df.shape[1])
    null_cells = int(df.isna().sum().sum())
    dup_pk = int(df.duplicated(subset=pk_cols).sum()) if all(c in df.columns for c in pk_cols) else 0
    full_dups = int(df.duplicated().sum())
    date_min = date_max = "N/A"
    if date_col and date_col in df.columns:
        dt = pd.to_datetime(df[date_col], errors="coerce").dropna()
        if len(dt) > 0:
            date_min = dt.min().strftime("%Y-%m-%d")
            date_max = dt.max().strftime("%Y-%m-%d")

    status = "PASS"
    notes = []
    if dup_pk > 0:
        status = "WARN (Handled)"
        notes.append(f"{dup_pk:,} duplicate keys deduplicated/ranked in ETL")
    if null_cells / total_cells > 0.05:
        if status == "PASS":
            status = "INFO"
        notes.append(f"{100 * null_cells / total_cells:.1f}% null cells (expected for comments/undelivered)")
    if not notes:
        notes.append("Clean — no anomalies detected")

    return {
        "table_name": name,
        "row_count": total_rows,
        "column_count": df.shape[1],
        "null_cells": null_cells,
        "null_pct": round(100.0 * null_cells / total_cells, 2),
        "duplicate_pk_rows": dup_pk,
        "full_duplicate_rows": full_dups,
        "date_min": date_min,
        "date_max": date_max,
        "validation_status": status,
        "notes": "; ".join(notes),
    }


def main() -> None:
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    data_source = detect_data_source()
    print(f"[INFO] Starting ETL pipeline (Data source: {data_source})")

    # ---- Load raw CSVs ----
    orders = pd.read_csv(RAW_DIR / "olist_orders_dataset.csv")
    items = pd.read_csv(RAW_DIR / "olist_order_items_dataset.csv")
    payments = pd.read_csv(RAW_DIR / "olist_order_payments_dataset.csv")
    reviews = pd.read_csv(RAW_DIR / "olist_order_reviews_dataset.csv")
    customers = pd.read_csv(RAW_DIR / "olist_customers_dataset.csv", dtype={"customer_zip_code_prefix": str})
    sellers = pd.read_csv(RAW_DIR / "olist_sellers_dataset.csv", dtype={"seller_zip_code_prefix": str})
    products = pd.read_csv(RAW_DIR / "olist_products_dataset.csv")
    geo = pd.read_csv(RAW_DIR / "olist_geolocation_dataset.csv", dtype={"geolocation_zip_code_prefix": str})
    cat_trans = pd.read_csv(RAW_DIR / "product_category_name_translation.csv")

    # ---- Pre-clean audit ----
    audit_rows = [
        audit_table("orders", orders, ["order_id"], "order_purchase_timestamp"),
        audit_table("order_items", items, ["order_id", "order_item_id"], "shipping_limit_date"),
        audit_table("order_payments", payments, ["order_id", "payment_sequential"]),
        audit_table("order_reviews", reviews, ["order_id"], "review_creation_date"),
        audit_table("customers", customers, ["customer_id"]),
        audit_table("sellers", sellers, ["seller_id"]),
        audit_table("products", products, ["product_id"]),
        audit_table("geolocation", geo, ["geolocation_zip_code_prefix"]),
        audit_table("product_category_translation", cat_trans, ["product_category_name"]),
    ]
    df_audit = pd.DataFrame(audit_rows)

    # Extra business validation checks
    customer_id_unique = customers["customer_id"].nunique()
    customer_person_unique = customers["customer_unique_id"].nunique()
    city_dirty_fixed = int((customers["customer_city"].astype(str) != clean_city_series(customers["customer_city"]).astype(str)).sum())

    # ---- Clean tables ----
    customers["customer_city"] = clean_city_series(customers["customer_city"])
    customers["customer_state"] = clean_state_series(customers["customer_state"])
    customers["customer_zip_code_prefix"] = normalize_zip(customers["customer_zip_code_prefix"])

    sellers["seller_city"] = clean_city_series(sellers["seller_city"])
    sellers["seller_state"] = clean_state_series(sellers["seller_state"])
    sellers["seller_zip_code_prefix"] = normalize_zip(sellers["seller_zip_code_prefix"])

    geo["geolocation_zip_code_prefix"] = normalize_zip(geo["geolocation_zip_code_prefix"])
    geo["geolocation_city"] = clean_city_series(geo["geolocation_city"])
    geo["geolocation_state"] = clean_state_series(geo["geolocation_state"])
    geo_raw_rows = len(geo)
    geo_clean = (
        geo.groupby("geolocation_zip_code_prefix", as_index=False)
        .agg({
            "geolocation_lat": "mean",
            "geolocation_lng": "mean",
            "geolocation_city": "first",
            "geolocation_state": "first",
        })
    )
    geo_dups_removed = geo_raw_rows - len(geo_clean)

    # Ensure positive prices / non-negative freight
    items["price"] = pd.to_numeric(items["price"], errors="coerce").clip(lower=0)
    items["freight_value"] = pd.to_numeric(items["freight_value"], errors="coerce").clip(lower=0)
    payments["payment_value"] = pd.to_numeric(payments["payment_value"], errors="coerce").clip(lower=0)
    reviews["review_score"] = pd.to_numeric(reviews["review_score"], errors="coerce")

    # Normalize timestamp columns to ISO strings or NULL
    ts_cols = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    for col in ts_cols:
        parsed = pd.to_datetime(orders[col], errors="coerce")
        orders[col] = parsed.dt.strftime("%Y-%m-%d %H:%M:%S")
        orders.loc[parsed.isna(), col] = None

    # Validate timestamp order anomalies (delivered before purchase)
    p_dt = pd.to_datetime(orders["order_purchase_timestamp"], errors="coerce")
    d_dt = pd.to_datetime(orders["order_delivered_customer_date"], errors="coerce")
    invalid_ts_rows = int((d_dt < p_dt).sum())

    # ---- Build SQLite database ----
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    schema_script = SCHEMA_SQL.read_text(encoding="utf-8")
    conn.executescript(schema_script)

    customers.to_sql("customers", conn, if_exists="append", index=False)
    sellers.to_sql("sellers", conn, if_exists="append", index=False)
    products.to_sql("products", conn, if_exists="append", index=False)
    cat_trans.drop_duplicates(subset=["product_category_name"]).to_sql(
        "product_category_translation", conn, if_exists="append", index=False
    )
    geo_clean.to_sql("geolocation", conn, if_exists="append", index=False)
    orders.to_sql("orders", conn, if_exists="append", index=False)
    items.to_sql("order_items", conn, if_exists="append", index=False)
    payments.to_sql("order_payments", conn, if_exists="append", index=False)
    reviews.to_sql("order_reviews", conn, if_exists="append", index=False)
    conn.commit()

    print(f"[INFO] SQLite DB built at {DB_PATH}")

    # ---- Extract Master Analytical Table via SQL View ----
    df_master = pd.read_sql_query("SELECT * FROM vw_order_master", conn)
    df_master["order_purchase_date"] = pd.to_datetime(df_master["order_purchase_timestamp"]).dt.strftime("%Y-%m-%d")

    # Save cleaned master CSV
    df_master.to_csv(PROC_DIR / "orders_clean.csv", index=False)
    df_audit.to_csv(PROC_DIR / "data_quality_audit.csv", index=False)

    # ---- Analytical Tables ----
    delivered = df_master[df_master["is_late"].notna()].copy()

    # 1. State delays
    nat_late_rate = 100.0 * delivered["is_late"].mean()
    state_delays = (
        delivered.groupby("customer_state", as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            late_orders=("is_late", "sum"),
            late_rate_pct=("is_late", lambda x: round(100.0 * x.mean(), 2)),
            avg_actual_days=("actual_delivery_days", "mean"),
            avg_est_days=("estimated_delivery_days", "mean"),
            avg_delay_vs_est_days=("delay_days", "mean"),
            avg_carrier_transit_days=("carrier_transit_days", "mean"),
            avg_seller_handling_days=("seller_handling_days", "mean"),
            avg_review_score=("review_score", "mean"),
            total_gmv=("order_revenue", "sum"),
            late_revenue=("order_revenue", lambda s: s[delivered.loc[s.index, "is_late"] == 1].sum()),
        )
    )
    state_delays["late_orders"] = state_delays["late_orders"].astype(int)
    state_delays["variance_vs_national_pp"] = (state_delays["late_rate_pct"] - nat_late_rate).round(2)
    state_delays["risk_tier"] = np.where(
        state_delays["late_rate_pct"] >= 30, "Critical",
        np.where(state_delays["late_rate_pct"] >= 18, "High",
                 np.where(state_delays["late_rate_pct"] >= 10, "Moderate", "Low"))
    )
    for c in ["avg_actual_days", "avg_est_days", "avg_delay_vs_est_days", "avg_carrier_transit_days", "avg_seller_handling_days", "avg_review_score", "total_gmv", "late_revenue"]:
        state_delays[c] = state_delays[c].round(2)
    state_delays = state_delays.sort_values("late_rate_pct", ascending=False).reset_index(drop=True)
    state_delays.to_csv(PROC_DIR / "state_delays.csv", index=False)

    # 2. City delays (min 30 orders)
    city_delays = (
        delivered.groupby(["customer_state", "customer_city"], as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            late_orders=("is_late", "sum"),
            late_rate_pct=("is_late", lambda x: round(100.0 * x.mean(), 2)),
            avg_actual_days=("actual_delivery_days", "mean"),
            avg_delay_vs_est_days=("delay_days", "mean"),
            avg_review_score=("review_score", "mean"),
            late_revenue=("order_revenue", lambda s: s[delivered.loc[s.index, "is_late"] == 1].sum()),
        )
    )
    city_delays = city_delays[city_delays["delivered_orders"] >= 30].copy()
    city_delays["late_orders"] = city_delays["late_orders"].astype(int)
    for c in ["avg_actual_days", "avg_delay_vs_est_days", "avg_review_score", "late_revenue"]:
        city_delays[c] = city_delays[c].round(2)
    city_delays = city_delays.sort_values(["late_rate_pct", "late_orders"], ascending=False).reset_index(drop=True)
    city_delays.to_csv(PROC_DIR / "city_delays.csv", index=False)

    # 3. Delay buckets vs ratings
    rev_del = delivered[delivered["review_score"].notna()].copy()
    def bucket_delay(d: float) -> str:
        if d <= -7: return "1. Very Early (7+d early)"
        if d <= -1: return "2. Early (1-6d early)"
        if d <= 0:  return "3. On Time (same day)"
        if d <= 3:  return "4. Slightly Late (1-3d)"
        if d <= 7:  return "5. Moderately Late (4-7d)"
        if d <= 14: return "6. Very Late (8-14d)"
        return "7. Severely Late (15+d)"
    rev_del["delivery_bucket"] = rev_del["delay_days"].apply(bucket_delay)
    delay_ratings = (
        rev_del.groupby("delivery_bucket", as_index=False)
        .agg(
            reviewed_orders=("order_id", "count"),
            avg_review_score=("review_score", "mean"),
            pct_1_star=("review_score", lambda s: 100.0 * (s == 1).mean()),
            pct_low_1_2=("review_score", lambda s: 100.0 * (s <= 2).mean()),
            pct_5_star=("review_score", lambda s: 100.0 * (s == 5).mean()),
        )
        .sort_values("delivery_bucket")
    )
    delay_ratings["share_pct"] = (100.0 * delay_ratings["reviewed_orders"] / delay_ratings["reviewed_orders"].sum()).round(2)
    for c in ["avg_review_score", "pct_1_star", "pct_low_1_2", "pct_5_star"]:
        delay_ratings[c] = delay_ratings[c].round(2)
    delay_ratings.to_csv(PROC_DIR / "delay_vs_ratings.csv", index=False)

    # 4. Seller performance
    seller_perf = (
        delivered.dropna(subset=["primary_seller_id"])
        .groupby(["primary_seller_id", "seller_state", "seller_city"], as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            late_orders=("is_late", "sum"),
            late_rate_pct=("is_late", lambda x: 100.0 * x.mean()),
            avg_seller_handling_days=("seller_handling_days", "mean"),
            pct_missed_ship_limit=("seller_dispatch_vs_limit_days", lambda s: 100.0 * (s > 0).mean()),
            avg_carrier_transit_days=("carrier_transit_days", "mean"),
            avg_review_score=("review_score", "mean"),
            seller_gmv=("order_revenue", "sum"),
            late_gmv=("order_revenue", lambda s: s[delivered.loc[s.index, "is_late"] == 1].sum()),
        )
        .rename(columns={"primary_seller_id": "seller_id"})
    )
    seller_perf = seller_perf[seller_perf["delivered_orders"] >= 15].copy()
    seller_perf["late_orders"] = seller_perf["late_orders"].astype(int)
    def classify_driver(row) -> str:
        if row["pct_missed_ship_limit"] >= 30 and row["avg_carrier_transit_days"] < 12:
            return "Seller Dispatch Bottleneck"
        if row["avg_carrier_transit_days"] >= 12 and row["pct_missed_ship_limit"] < 25:
            return "Carrier Transit Bottleneck"
        if row["pct_missed_ship_limit"] >= 25 and row["avg_carrier_transit_days"] >= 10:
            return "Both Seller & Carrier"
        return "SLA Too Tight / Normal"
    seller_perf["primary_delay_driver"] = seller_perf.apply(classify_driver, axis=1)
    for c in ["late_rate_pct", "avg_seller_handling_days", "pct_missed_ship_limit", "avg_carrier_transit_days", "avg_review_score", "seller_gmv", "late_gmv"]:
        seller_perf[c] = seller_perf[c].round(2)
    seller_perf = seller_perf.sort_values(["late_rate_pct", "late_orders"], ascending=False).reset_index(drop=True)
    seller_perf.to_csv(PROC_DIR / "seller_performance.csv", index=False)

    # 5. Shipping lanes
    lanes = (
        delivered.dropna(subset=["seller_state", "customer_state"])
        .groupby(["seller_state", "customer_state"], as_index=False)
        .agg(
            delivered_orders=("order_id", "count"),
            late_rate_pct=("is_late", lambda x: 100.0 * x.mean()),
            avg_carrier_transit_days=("carrier_transit_days", "mean"),
            avg_delay_vs_est_days=("delay_days", "mean"),
            avg_review_score=("review_score", "mean"),
            late_gmv=("order_revenue", lambda s: s[delivered.loc[s.index, "is_late"] == 1].sum()),
        )
    )
    lanes = lanes[lanes["delivered_orders"] >= 50].copy()
    lanes["shipping_lane"] = lanes["seller_state"] + " -> " + lanes["customer_state"]
    lanes["lane_type"] = np.where(lanes["seller_state"] == lanes["customer_state"], "Intra-State", "Inter-State")
    for c in ["late_rate_pct", "avg_carrier_transit_days", "avg_delay_vs_est_days", "avg_review_score", "late_gmv"]:
        lanes[c] = lanes[c].round(2)
    lanes = lanes.sort_values(["late_rate_pct", "avg_carrier_transit_days"], ascending=False).reset_index(drop=True)
    lanes.to_csv(PROC_DIR / "shipping_lanes.csv", index=False)

    # 6. Monthly Trend
    monthly = (
        df_master.groupby("order_month", as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            delivered_orders=("is_late", lambda s: s.notna().sum()),
            late_orders=("is_late", lambda s: (s == 1).sum()),
            cancelled_orders=("order_status", lambda s: s.isin(["canceled", "unavailable"]).sum()),
            total_gmv=("order_revenue", "sum"),
            delayed_revenue=("order_revenue", lambda s: s[df_master.loc[s.index, "is_late"] == 1].sum()),
            cancelled_revenue=("order_revenue", lambda s: s[df_master.loc[s.index, "order_status"].isin(["canceled", "unavailable"])].sum()),
            avg_review_score=("review_score", "mean"),
        )
        .sort_values("order_month")
    )
    monthly["late_rate_pct"] = (100.0 * monthly["late_orders"] / monthly["delivered_orders"].replace(0, np.nan)).round(2)
    monthly["revenue_at_risk"] = (monthly["delayed_revenue"] + monthly["cancelled_revenue"]).round(2)
    monthly["pct_gmv_at_risk"] = (100.0 * monthly["revenue_at_risk"] / monthly["total_gmv"].replace(0, np.nan)).round(2)
    monthly["late_rate_mom_pp"] = monthly["late_rate_pct"].diff().round(2)
    for c in ["total_gmv", "delayed_revenue", "cancelled_revenue", "avg_review_score"]:
        monthly[c] = monthly[c].round(2)
    monthly.to_csv(PROC_DIR / "monthly_trend.csv", index=False)

    # 7. Category risk
    cat_risk = (
        df_master.groupby("product_category", as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            delivered_orders=("is_late", lambda s: s.notna().sum()),
            late_orders=("is_late", lambda s: (s == 1).sum()),
            total_gmv=("order_revenue", "sum"),
            revenue_at_risk=("order_revenue", lambda s: s[
                (df_master.loc[s.index, "is_late"] == 1) |
                (df_master.loc[s.index, "order_status"].isin(["canceled", "unavailable"]))
            ].sum()),
            avg_review_score=("review_score", "mean"),
        )
    )
    cat_risk = cat_risk[cat_risk["total_orders"] >= 40].copy()
    cat_risk["late_rate_pct"] = (100.0 * cat_risk["late_orders"] / cat_risk["delivered_orders"].replace(0, np.nan)).round(2)
    cat_risk["total_gmv"] = cat_risk["total_gmv"].round(2)
    cat_risk["revenue_at_risk"] = cat_risk["revenue_at_risk"].round(2)
    cat_risk["avg_review_score"] = cat_risk["avg_review_score"].round(2)
    cat_risk = cat_risk.sort_values("revenue_at_risk", ascending=False).reset_index(drop=True)
    cat_risk.to_csv(PROC_DIR / "category_risk.csv", index=False)

    # 8. Customer RFM Segmentation & Retention
    del_orders = df_master[df_master["order_status"] == "delivered"].copy()
    del_orders["p_dt"] = pd.to_datetime(del_orders["order_purchase_timestamp"])
    ref_date = del_orders["p_dt"].max() + pd.Timedelta(days=1)

    cust_rfm = (
        del_orders.groupby("customer_unique_id", as_index=False)
        .agg(
            last_order_date=("p_dt", "max"),
            first_order_date=("p_dt", "min"),
            customer_state=("customer_state", "last"),
            customer_city=("customer_city", "last"),
            frequency=("order_id", "nunique"),
            monetary=("order_revenue", "sum"),
            late_order_count=("is_late", lambda s: int((s == 1).sum())),
            avg_review_score=("review_score", "mean"),
        )
    )
    cust_rfm["recency_days"] = (ref_date - cust_rfm["last_order_date"]).dt.days
    cust_rfm["monetary"] = cust_rfm["monetary"].round(2)
    cust_rfm["avg_review_score"] = cust_rfm["avg_review_score"].round(2)
    cust_rfm["r_score"] = pd.qcut(cust_rfm["recency_days"].rank(method="first", ascending=False), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    cust_rfm["f_score"] = np.select(
        [cust_rfm["frequency"] >= 4, cust_rfm["frequency"] == 3, cust_rfm["frequency"] == 2],
        [5, 4, 3],
        default=1,
    )
    cust_rfm["m_score"] = pd.qcut(cust_rfm["monetary"].rank(method="first", ascending=True), 5, labels=[1, 2, 3, 4, 5]).astype(int)

    def assign_segment(row) -> str:
        if row["r_score"] >= 4 and row["f_score"] >= 3:
            return "Champions / Loyal"
        if row["f_score"] >= 3 and row["r_score"] <= 2:
            return "At Risk (Repeat Buyer)"
        if row["late_order_count"] >= 1 and pd.notna(row["avg_review_score"]) and row["avg_review_score"] <= 2:
            return "High Churn Risk (Service Burned)"
        if row["r_score"] >= 4 and row["m_score"] >= 4:
            return "Promising High-Value"
        if row["r_score"] >= 3:
            return "Need Attention / New"
        return "Hibernating / Lost"

    cust_rfm["customer_segment"] = cust_rfm.apply(assign_segment, axis=1)
    cust_rfm["first_order_date"] = cust_rfm["first_order_date"].dt.strftime("%Y-%m-%d")
    cust_rfm["last_order_date"] = cust_rfm["last_order_date"].dt.strftime("%Y-%m-%d")
    cust_rfm.to_csv(PROC_DIR / "customer_rfm.csv", index=False)

    # Priority retention campaign export
    campaign_df = cust_rfm[
        cust_rfm["customer_segment"].isin(["At Risk (Repeat Buyer)", "High Churn Risk (Service Burned)"])
    ].copy()
    campaign_df["priority"] = np.where(
        (campaign_df["customer_segment"] == "At Risk (Repeat Buyer)") | (campaign_df["monetary"] >= campaign_df["monetary"].quantile(0.75)),
        "P1 - Immediate",
        "P2 - Standard",
    )
    campaign_df["recommended_action"] = np.where(
        campaign_df["customer_segment"] == "At Risk (Repeat Buyer)",
        "VIP Win-Back: 15% voucher + Free Express Shipping",
        "Service Recovery: Apology email + BRL 25 credit + SLA Guarantee",
    )
    campaign_df = campaign_df.sort_values(["priority", "monetary"], ascending=[True, False]).reset_index(drop=True)
    campaign_df.to_csv(PROC_DIR / "priority_retention_list.csv", index=False)

    # 9. Monthly Cohort Retention Matrix
    del_orders["order_period"] = del_orders["p_dt"].dt.to_period("M")
    cust_cohort = del_orders.groupby("customer_unique_id")["order_period"].min()
    del_orders["cohort_period"] = del_orders["customer_unique_id"].map(cust_cohort)
    del_orders["period_index"] = (del_orders["order_period"] - del_orders["cohort_period"]).apply(lambda x: x.n)

    cohort_counts = (
        del_orders.groupby(["cohort_period", "period_index"])["customer_unique_id"]
        .nunique()
        .reset_index()
    )
    cohort_pivot = cohort_counts.pivot(index="cohort_period", columns="period_index", values="customer_unique_id").fillna(0)
    cohort_sizes = cohort_pivot[0].replace(0, np.nan)
    cohort_pct = cohort_pivot.div(cohort_sizes, axis=0) * 100.0
    cohort_pct = cohort_pct.round(2)
    # Keep first 12 months offset (M0..M11) and cohorts with >= 200 customers
    keep_cols = [c for c in cohort_pct.columns if c <= 11]
    cohort_export = cohort_pct.loc[cohort_pivot[0] >= 200, keep_cols].copy()
    cohort_export.index = cohort_export.index.astype(str)
    cohort_export.insert(0, "cohort_size", cohort_pivot.loc[cohort_pivot[0] >= 200, 0].astype(int).values)
    cohort_export.to_csv(PROC_DIR / "monthly_cohort_retention.csv", index_label="cohort_month")

    # 10. First-order experience vs Repeat Rate
    first_ord = del_orders.sort_values("p_dt").groupby("customer_unique_id", as_index=False).first()
    ord_counts = del_orders.groupby("customer_unique_id")["order_id"].nunique()
    first_ord["total_orders"] = first_ord["customer_unique_id"].map(ord_counts)
    first_ord["is_repeat"] = (first_ord["total_orders"] >= 2).astype(int)
    first_ord["first_exp"] = np.where(first_ord["is_late"] == 1, "First Order Late", "First Order On-Time")
    first_exp_summary = (
        first_ord.groupby("first_exp", as_index=False)
        .agg(
            customers=("customer_unique_id", "count"),
            repeat_customers=("is_repeat", "sum"),
            repeat_rate_pct=("is_repeat", lambda s: round(100.0 * s.mean(), 2)),
            avg_first_rating=("review_score", lambda s: round(s.mean(), 2)),
        )
    )
    first_exp_summary.to_csv(PROC_DIR / "first_order_repeat_impact.csv", index=False)

    # ---- Summary JSON ----
    total_orders = len(df_master)
    delivered_orders = len(delivered)
    cancelled_mask = df_master["order_status"].isin(["canceled", "unavailable"])
    cancelled_orders = int(cancelled_mask.sum())
    late_orders = int((delivered["is_late"] == 1).sum())
    total_gmv = float(df_master["order_revenue"].sum())
    delayed_rev = float(delivered.loc[delivered["is_late"] == 1, "order_revenue"].sum())
    cancelled_rev = float(df_master.loc[cancelled_mask, "order_revenue"].sum())
    rev_at_risk = delayed_rev + cancelled_rev
    avg_review_ontime = float(delivered.loc[delivered["is_late"] == 0, "review_score"].mean())
    avg_review_late = float(delivered.loc[delivered["is_late"] == 1, "review_score"].mean())
    pct_1star_ontime = float(100.0 * (delivered.loc[delivered["is_late"] == 0, "review_score"] == 1).mean())
    pct_1star_late = float(100.0 * (delivered.loc[delivered["is_late"] == 1, "review_score"] == 1).mean())
    repeat_customers = int((cust_rfm["frequency"] >= 2).sum())
    unique_delivered_custs = len(cust_rfm)
    repeat_rate_pct = 100.0 * repeat_customers / max(1, unique_delivered_custs)

    # Projected churn loss estimate: avg LTV * excess churn risk from late orders
    avg_order_value = total_gmv / max(1, total_orders)
    ontime_rep = float(first_exp_summary.loc[first_exp_summary["first_exp"] == "First Order On-Time", "repeat_rate_pct"].values[0])
    late_rep = float(first_exp_summary.loc[first_exp_summary["first_exp"] == "First Order Late", "repeat_rate_pct"].values[0])
    lost_repeat_rate_pp = max(0.0, ontime_rep - late_rep)
    est_lost_repeat_orders = round(late_orders * (lost_repeat_rate_pp / 100.0), 0)
    est_churn_rev_loss = round(est_lost_repeat_orders * avg_order_value, 2)

    summary = {
        "data_source": data_source,
        "date_range_start": str(df_master["order_purchase_date"].min()),
        "date_range_end": str(df_master["order_purchase_date"].max()),
        "total_orders": total_orders,
        "unique_customers_all": int(customer_person_unique),
        "customer_ids_all": int(customer_id_unique),
        "delivered_orders": delivered_orders,
        "cancelled_or_unavailable_orders": cancelled_orders,
        "cancellation_rate_pct": round(100.0 * cancelled_orders / max(1, total_orders), 2),
        "late_orders": late_orders,
        "late_delivery_rate_pct": round(100.0 * late_orders / max(1, delivered_orders), 2),
        "avg_actual_delivery_days": round(float(delivered["actual_delivery_days"].mean()), 2),
        "avg_estimated_delivery_days": round(float(delivered["estimated_delivery_days"].mean()), 2),
        "avg_days_late_when_delayed": round(float(delivered.loc[delivered["is_late"] == 1, "delay_days"].mean()), 2),
        "avg_seller_handling_days": round(float(delivered["seller_handling_days"].mean()), 2),
        "avg_carrier_transit_days": round(float(delivered["carrier_transit_days"].mean()), 2),
        "avg_review_overall": round(float(df_master["review_score"].mean()), 2),
        "avg_review_ontime": round(avg_review_ontime, 2),
        "avg_review_late": round(avg_review_late, 2),
        "rating_drop_late": round(avg_review_late - avg_review_ontime, 2),
        "pct_1star_ontime": round(pct_1star_ontime, 2),
        "pct_1star_late": round(pct_1star_late, 2),
        "total_gmv": round(total_gmv, 2),
        "avg_order_value": round(avg_order_value, 2),
        "delayed_order_revenue": round(delayed_rev, 2),
        "cancelled_order_revenue": round(cancelled_rev, 2),
        "total_revenue_at_risk": round(rev_at_risk, 2),
        "gmv_at_risk_pct": round(100.0 * rev_at_risk / max(1, total_gmv), 2),
        "unique_delivered_customers": unique_delivered_custs,
        "repeat_customers": repeat_customers,
        "repeat_customer_rate_pct": round(repeat_rate_pct, 2),
        "repeat_rate_first_ontime_pct": round(ontime_rep, 2),
        "repeat_rate_first_late_pct": round(late_rep, 2),
        "est_lost_repeat_orders": int(est_lost_repeat_orders),
        "est_future_churn_revenue_loss": est_churn_rev_loss,
        "at_risk_customers_total": int(len(campaign_df)),
        "at_risk_historical_revenue": round(float(campaign_df["monetary"].sum()), 2),
        "sellers_analyzed": int(len(seller_perf)),
        "sellers_dispatch_bottleneck": int((seller_perf["primary_delay_driver"] == "Seller Dispatch Bottleneck").sum()),
        "geo_duplicates_removed": int(geo_dups_removed),
        "city_names_standardized": int(city_dirty_fixed),
        "invalid_timestamp_rows": int(invalid_ts_rows),
        "worst_state": str(state_delays.iloc[0]["customer_state"]),
        "worst_state_late_pct": float(state_delays.iloc[0]["late_rate_pct"]),
        "worst_city": f"{city_delays.iloc[0]['customer_city'].title()} ({city_delays.iloc[0]['customer_state']})",
        "worst_city_late_pct": float(city_delays.iloc[0]["late_rate_pct"]),
        "best_state": str(state_delays.iloc[-1]["customer_state"]),
        "best_state_late_pct": float(state_delays.iloc[-1]["late_rate_pct"]),
    }

    (PROC_DIR / "summary_metrics.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    # Quick SQL verification query directly against SQLite view
    q_check = pd.read_sql_query(
        "SELECT COUNT(*) AS n_orders, ROUND(SUM(order_revenue),2) AS gmv FROM vw_order_master",
        conn,
    )
    conn.close()

    print(f"[DONE] Processed tables exported to {PROC_DIR}")
    print(f"       SQLite check -> Orders: {q_check.iloc[0]['n_orders']:,} | GMV: BRL {q_check.iloc[0]['gmv']:,.2f}")
    print(f"       Late Rate: {summary['late_delivery_rate_pct']}% | Repeat Rate: {summary['repeat_customer_rate_pct']}% | Rating Drop: {summary['rating_drop_late']} stars")


if __name__ == "__main__":
    main()
