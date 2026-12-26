"""
06_generate_executive_report.py
-------------------------------
Writes reports/EXECUTIVE_REPORT.md dynamically using the actual computed
results from data/processed/ so the executive report always stays 100% in sync
whether executed on the SYNTHETIC_DEMO dataset or the REAL_OLIST_KAGGLE data.
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROC_DIR = ROOT / "data" / "processed"
OUT_MD = ROOT / "reports" / "EXECUTIVE_REPORT.md"


def fmt_brl(val: float) -> str:
    return f"BRL {val:,.2f}"


def main() -> None:
    s = json.loads((PROC_DIR / "summary_metrics.json").read_text(encoding="utf-8"))
    states = pd.read_csv(PROC_DIR / "state_delays.csv")
    cities = pd.read_csv(PROC_DIR / "city_delays.csv").head(8)
    delay_rat = pd.read_csv(PROC_DIR / "delay_vs_ratings.csv")
    sellers = pd.read_csv(PROC_DIR / "seller_performance.csv").head(8)
    lanes = pd.read_csv(PROC_DIR / "shipping_lanes.csv").head(8)
    cats = pd.read_csv(PROC_DIR / "category_risk.csv").head(8)
    rfm = pd.read_csv(PROC_DIR / "customer_rfm.csv")

    seg_summary = (
        rfm.groupby("customer_segment", as_index=False)
        .agg(
            customers=("customer_unique_id", "count"),
            revenue=("monetary", "sum"),
            avg_recency=("recency_days", "mean"),
            pct_late=("late_order_count", lambda x: 100.0 * (x >= 1).mean()),
            avg_rev=("avg_review_score", "mean"),
        )
        .sort_values("revenue", ascending=False)
    )

    banner = (
        "> [!WARNING]\n"
        "> **Data Source Disclosure:** The metrics below were computed on the **synthetic demo dataset** "
        "(`SYNTHETIC_DEMO`, mirroring the exact 9-table Kaggle Olist schema) for immediate end-to-end verification.\n"
        "> To replace these figures with real historical Olist marketplace numbers, download the 9 CSVs from "
        "[Kaggle: Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), "
        "place them in `data/raw/`, delete `data/raw/DATA_SOURCE.txt`, and run `python run_all.py`.\n"
        if s["data_source"] == "SYNTHETIC_DEMO"
        else "> [!NOTE]\n"
        "> **Data Source:** Real historical marketplace data from the [Brazilian E-Commerce Public Dataset by Olist (Kaggle)](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).\n"
    )

    city_table = "\n".join(
        f"| {r['customer_city'].title()} ({r['customer_state']}) | {int(r['delivered_orders']):,} | {int(r['late_orders']):,} | {r['late_rate_pct']:.1f}% | {r['avg_actual_days']:.1f}d | {r['avg_review_score']:.2f} | {fmt_brl(r['late_revenue'])} |"
        for _, r in cities.iterrows()
    )

    delay_table = "\n".join(
        f"| {r['delivery_bucket']} | {int(r['reviewed_orders']):,} | {r['share_pct']:.1f}% | {r['avg_review_score']:.2f} | {r['pct_1_star']:.1f}% | {r['pct_5_star']:.1f}% |"
        for _, r in delay_rat.iterrows()
    )

    seller_table = "\n".join(
        f"| `{str(r['seller_id'])[:10]}` | {r['seller_state']} | {int(r['delivered_orders']):,} | {r['late_rate_pct']:.1f}% | {r['avg_seller_handling_days']:.1f}d | {r['pct_missed_ship_limit']:.1f}% | {r['avg_carrier_transit_days']:.1f}d | {r['primary_delay_driver']} |"
        for _, r in sellers.iterrows()
    )

    lane_table = "\n".join(
        f"| {r['shipping_lane']} | {r['lane_type']} | {int(r['delivered_orders']):,} | {r['late_rate_pct']:.1f}% | {r['avg_carrier_transit_days']:.1f}d | {r['avg_review_score']:.2f} |"
        for _, r in lanes.iterrows()
    )

    seg_table = "\n".join(
        f"| {r['customer_segment']} | {int(r['customers']):,} | {fmt_brl(r['revenue'])} | {r['avg_recency']:.0f}d | {r['pct_late']:.1f}% | {r['avg_rev']:.2f} |"
        for _, r in seg_summary.iterrows()
    )

    cat_table = "\n".join(
        f"| {r['product_category'].replace('_', ' ').title()} | {int(r['total_orders']):,} | {r['late_rate_pct']:.1f}% | {r['avg_review_score']:.2f} | {fmt_brl(r['revenue_at_risk'])} |"
        for _, r in cats.iterrows()
    )

    top_states_list = ", ".join(
        f"**{r['customer_state']}** ({r['late_rate_pct']:.1f}%)" for _, r in states.head(4).iterrows()
    )
    total_exposure = s["delayed_order_revenue"] + s["cancelled_order_revenue"] + s["est_future_churn_revenue_loss"]

    md = f"""# Executive Report: E-Commerce Delivery Performance & Customer Retention Analysis

{banner}

**Role:** Business Operations Data Analyst  
**Period Analyzed:** `{s['date_range_start']}` to `{s['date_range_end']}`  
**Tech Stack:** Excel (initial validation), Python (ETL/EDA/visuals), SQLite/SQL (CTEs, window functions, star schema view), Power BI (DAX + 4-page management blueprint)

---

## 1. Executive KPI Scorecard

| Metric | Value | Business Interpretation |
|---|---:|---|
| **Total Orders** | {s['total_orders']:,} | {s['delivered_orders']:,} delivered; {s['cancelled_or_unavailable_orders']:,} cancelled/unavailable ({s['cancellation_rate_pct']}%) |
| **Unique Customers (`customer_unique_id`)** | {s['unique_customers_all']:,} | Distinct individuals (vs. {s['customer_ids_all']:,} order-level `customer_id`s) |
| **Total GMV** | {fmt_brl(s['total_gmv'])} | Avg Order Value: {fmt_brl(s['avg_order_value'])} |
| **Late Delivery Rate** | **{s['late_delivery_rate_pct']}%** | {s['late_orders']:,} orders delivered after SLA promise (avg +{s['avg_days_late_when_delayed']}d late) |
| **Avg Actual vs. Estimated Delivery** | {s['avg_actual_delivery_days']}d vs. {s['avg_estimated_delivery_days']}d | Handling: {s['avg_seller_handling_days']}d; Carrier transit: {s['avg_carrier_transit_days']}d |
| **Review Rating Penalty (Late vs. On-Time)** | **{s['rating_drop_late']} stars** | On-time: {s['avg_review_ontime']} vs. Late: {s['avg_review_late']} |
| **1-Star Review Rate (Late vs. On-Time)** | **{s['pct_1star_late']}% vs. {s['pct_1star_ontime']}%** | Massive spike in extreme dissatisfaction on delayed deliveries |
| **Repeat Customer Rate** | **{s['repeat_customer_rate_pct']}%** | {s['repeat_customers']:,} repeat buyers out of {s['unique_delivered_customers']:,} delivered customers |
| **Direct Revenue at Risk** | **{fmt_brl(s['total_revenue_at_risk'])}** | **{s['gmv_at_risk_pct']}% of total GMV** (Delayed: {fmt_brl(s['delayed_order_revenue'])} + Cancelled: {fmt_brl(s['cancelled_order_revenue'])}) |
| **Est. Future Churn Revenue Loss** | **{fmt_brl(s['est_future_churn_revenue_loss'])}** | ~{s['est_lost_repeat_orders']:,} lost repeat orders from first-order late deliveries |

---

## 2. Key Findings Across All 6 Business Questions

### Q1. Which cities and states have the highest delivery delays?
- Highest-risk states: {top_states_list}. By contrast, **{s['best_state']}** achieved only **{s['best_state_late_pct']}%** late deliveries.
- North & Northeast inter-state destinations consistently suffer the widest gap between promised SLA and actual transit time.

| City (State) | Orders | Late Orders | Late Rate | Avg Delivery | Avg Rating | Late GMV |
|---|---:|---:|---:|---:|---:|---:|
{city_table}

![State and City Delays](figures/02_state_and_city_delays.png)

---

### Q2. Do late deliveries lead to lower customer ratings?
- **Yes — strongly.** On-time deliveries average **{s['avg_review_ontime']} stars**, while late deliveries collapse to **{s['avg_review_late']} stars** (a **{s['rating_drop_late']} star drop**).
- Extreme dissatisfaction explodes: **{s['pct_1star_late']}%** of late deliveries receive a **1-star review**, compared to just **{s['pct_1star_ontime']}%** of on-time orders.

| Delivery Bucket | Reviewed Orders | Share | Avg Score | % 1-Star | % 5-Star |
|---|---:|---:|---:|---:|---:|
{delay_table}

![Delay Impact on Ratings](figures/03_delay_impact_on_ratings.png)

---

### Q3. Which sellers or delivery partners cause the most delays?
> **Dataset Note (Real-World Caveat):** The Olist schema does **not** include an explicit `carrier_id`. To isolate seller vs. logistics responsibility rigorously, we decompose total delivery time into:
> 1. **Seller Handling Time:** `order_delivered_carrier_date - order_approved_at` (and `shipping_limit_date` breaches)
> 2. **Carrier Transit Time:** `order_delivered_customer_date - order_delivered_carrier_date` across `seller_state -> customer_state` lanes.

- Out of **{s['sellers_analyzed']} sellers** (≥15 delivered orders), **{s['sellers_dispatch_bottleneck']} sellers** were flagged specifically as **Seller Dispatch Bottlenecks**.

| Seller (prefix) | State | Orders | Late % | Avg Handling | Missed Ship Limit | Avg Transit | Primary Delay Driver |
|---|---|---:|---:|---:|---:|---:|---|
{seller_table}

**Worst Inter-State Shipping Lanes (Carrier Proxy):**

| Shipping Lane | Type | Orders | Late % | Avg Transit | Avg Rating |
|---|---|---:|---:|---:|---:|
{lane_table}

![Seller vs Carrier Root Cause](figures/04_seller_vs_carrier_root_cause.png)

---

### Q4. What percentage of customers place repeat orders?
- Overall repeat customer rate is **{s['repeat_customer_rate_pct']}%** (`customer_unique_id` level — avoiding the classic Olist trap of grouping by per-order `customer_id`).
- **First-order delivery experience is decisive:** Customers whose first order arrived **on-time** reordered at **{s['repeat_rate_first_ontime_pct']}%**, whereas those hit by a **late first order** reordered at only **{s['repeat_rate_first_late_pct']}%**.

![Repeat Rate and First-Order Impact](figures/05_repeat_rate_and_first_order_impact.png)
![Cohort Retention Heatmap](figures/06_cohort_retention_heatmap.png)

---

### Q5. Which customer segments are at risk of leaving?
- Combining **RFM scores** (Recency, Frequency, Monetary via SQL `NTILE(5)`) with **delivery failure exposure** identifies **{s['at_risk_customers_total']:,} priority at-risk customers** representing **{fmt_brl(s['at_risk_historical_revenue'])}** in historical spend (`data/processed/priority_retention_list.csv`).

| Customer Segment | Customers | Total Revenue | Avg Recency | % Hit by Late Delivery | Avg Review |
|---|---:|---:|---:|---:|---:|
{seg_table}

![RFM Segments and Churn Risk](figures/07_rfm_segments_and_churn_risk.png)

---

### Q6. How much revenue is associated with delayed or cancelled orders?
- **Direct Delayed Delivered Revenue:** {fmt_brl(s['delayed_order_revenue'])}
- **Direct Cancelled / Unavailable Revenue:** {fmt_brl(s['cancelled_order_revenue'])}
- **Total Direct Revenue at Risk:** **{fmt_brl(s['total_revenue_at_risk'])}** (**{s['gmv_at_risk_pct']}%** of GMV)
- **Estimated Future Churn Loss:** **{fmt_brl(s['est_future_churn_revenue_loss'])}** (calculated as `late_orders × repeat_rate_gap × AOV`)
- **Total Combined Exposure (Direct + Projected Churn):** **{fmt_brl(total_exposure)}**

**Top Product Categories by Revenue at Risk:**

| Category | Orders | Late % | Avg Rating | Revenue at Risk |
|---|---:|---:|---:|---:|
{cat_table}

![Monthly GMV and Late Rate](figures/01_monthly_gmv_and_late_rate.png)
![Revenue at Risk Breakdown](figures/08_revenue_at_risk_breakdown.png)

---

## 3. Data Quality & Engineering Controls
- **Avoided Join Fan-Out:** Pre-aggregated `order_items`, `order_payments`, and ranked latest `order_reviews` inside SQL view `vw_order_master` (strictly 1 row per `order_id`).
- **Resolved Olist Identifier Trap:** Computed retention strictly using `customer_unique_id`, never `customer_id`.
- **Standardized Messy Fields:** Normalized **{s['city_names_standardized']:,}** inconsistent city strings; collapsed **{s['geo_duplicates_removed']:,}** duplicate zip prefix geolocation records.
- **Timestamp Sanity Check:** Flagged **{s['invalid_timestamp_rows']}** rows with delivery timestamps earlier than purchase timestamp.

---

## 4. Recommended Action Plan & Business Impact

1. **Dynamic Lane-Level SLA Buffers (Quick Win — 30 Days)**
   - Stop quoting under-buffered dates on long-haul lanes to **{top_states_list}**. Adding +3 to +5 days on high-variance routes aligns customer expectations and cuts avoidable 1-star reviews.
2. **Seller Dispatch SLA Enforcement (60 Days)**
   - Target the **{s['sellers_dispatch_bottleneck']} Seller Dispatch Bottleneck** merchants with a strict 48-hour carrier handoff SLA, automated breach alerts, and temporary Buy-Box demotion above 25% missed ship limits.
3. **Regional Cross-Dock / 3PL Partnerships (90–180 Days)**
   - Forward-stock top-selling SKUs in high-risk categories (see table above) closer to Northeast/North demand clusters to shorten carrier transit time.
4. **Automated Service Recovery & Win-Back Campaigns (Immediate)**
   - Deploy `data/processed/priority_retention_list.csv` (and Excel sheet `Retention_Campaign_List`):
     - **P1 Immediate / At-Risk Repeat Buyers:** 15% win-back voucher + free express shipping.
     - **Service-Burned (Late + 1–2★):** Automated apology within 24h of >3d delay + BRL 25 credit + SLA guarantee.

*(Dynamic ROI sensitivity model available in `reports/olist_initial_data_validation.xlsx` -> sheet `SLA_Recommendations`.)*
"""
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(md, encoding="utf-8")
    print(f"[DONE] Executive report saved at {OUT_MD}")


if __name__ == "__main__":
    main()
