# Executive Report: E-Commerce Delivery Performance & Customer Retention Analysis

> [!WARNING]
> **Data Source Disclosure:** The metrics below were computed on the **synthetic demo dataset** (`SYNTHETIC_DEMO`, mirroring the exact 9-table Kaggle Olist schema) for immediate end-to-end verification.
> To replace these figures with real historical Olist marketplace numbers, download the 9 CSVs from [Kaggle: Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), place them in `data/raw/`, delete `data/raw/DATA_SOURCE.txt`, and run `python run_all.py`.


**Role:** Business Operations Data Analyst  
**Period Analyzed:** `2017-01-01` to `2018-08-29`  
**Tech Stack:** Excel (initial validation), Python (ETL/EDA/visuals), SQLite/SQL (CTEs, window functions, star schema view), Power BI (DAX + 4-page management blueprint)

---

## 1. Executive KPI Scorecard

| Metric | Value | Business Interpretation |
|---|---:|---|
| **Total Orders** | 24,000 | 23,195 delivered; 371 cancelled/unavailable (1.55%) |
| **Unique Customers (`customer_unique_id`)** | 21,600 | Distinct individuals (vs. 24,000 order-level `customer_id`s) |
| **Total GMV** | BRL 4,690,007.86 | Avg Order Value: BRL 195.42 |
| **Late Delivery Rate** | **21.06%** | 4,885 orders delivered after SLA promise (avg +6.47d late) |
| **Avg Actual vs. Estimated Delivery** | 16.35d vs. 21.01d | Handling: 4.0d; Carrier transit: 12.04d |
| **Review Rating Penalty (Late vs. On-Time)** | **-2.04 stars** | On-time: 4.49 vs. Late: 2.44 |
| **1-Star Review Rate (Late vs. On-Time)** | **40.2% vs. 2.33%** | Massive spike in extreme dissatisfaction on delayed deliveries |
| **Repeat Customer Rate** | **10.09%** | 2,110 repeat buyers out of 20,919 delivered customers |
| **Direct Revenue at Risk** | **BRL 1,049,924.42** | **22.39% of total GMV** (Delayed: BRL 975,775.90 + Cancelled: BRL 74,148.52) |
| **Est. Future Churn Revenue Loss** | **BRL 100,835.17** | ~516 lost repeat orders from first-order late deliveries |

---

## 2. Key Findings Across All 6 Business Questions

### Q1. Which cities and states have the highest delivery delays?
- Highest-risk states: **PE** (38.6%), **PA** (38.0%), **MA** (37.5%), **BA** (37.1%). By contrast, **SP** achieved only **11.67%** late deliveries.
- North & Northeast inter-state destinations consistently suffer the widest gap between promised SLA and actual transit time.

| City (State) | Orders | Late Orders | Late Rate | Avg Delivery | Avg Rating | Late GMV |
|---|---:|---:|---:|---:|---:|---:|
| Ananindeua (PA) | 215 | 86 | 40.0% | 30.1d | 3.63 | BRL 17,979.54 |
| Jaboatao Dos Guararapes (PE) | 225 | 89 | 39.6% | 23.4d | 3.57 | BRL 19,421.01 |
| Salvador (BA) | 321 | 125 | 38.9% | 24.4d | 3.54 | BRL 25,598.20 |
| Maceio (AL) | 297 | 115 | 38.7% | 28.0d | 3.49 | BRL 23,018.78 |
| Fortaleza (CE) | 176 | 68 | 38.6% | 25.3d | 3.56 | BRL 13,346.42 |
| Recife (PE) | 211 | 81 | 38.4% | 22.3d | 3.66 | BRL 16,047.68 |
| Imperatriz (MA) | 313 | 120 | 38.3% | 27.7d | 3.60 | BRL 25,099.46 |
| Santarem (PA) | 191 | 73 | 38.2% | 29.5d | 3.66 | BRL 16,566.31 |

![State and City Delays](figures/02_state_and_city_delays.png)

---

### Q2. Do late deliveries lead to lower customer ratings?
- **Yes — strongly.** On-time deliveries average **4.49 stars**, while late deliveries collapse to **2.44 stars** (a **-2.04 star drop**).
- Extreme dissatisfaction explodes: **40.2%** of late deliveries receive a **1-star review**, compared to just **2.33%** of on-time orders.

| Delivery Bucket | Reviewed Orders | Share | Avg Score | % 1-Star | % 5-Star |
|---|---:|---:|---:|---:|---:|
| 1. Very Early (7+d early) | 9,847 | 42.5% | 4.55 | 2.0% | 70.9% |
| 2. Early (1-6d early) | 7,625 | 32.9% | 4.43 | 2.8% | 65.1% |
| 3. On Time (same day) | 843 | 3.6% | 4.25 | 2.5% | 55.2% |
| 4. Slightly Late (1-3d) | 1,890 | 8.2% | 3.21 | 18.6% | 25.2% |
| 5. Moderately Late (4-7d) | 1,414 | 6.1% | 2.33 | 40.4% | 10.5% |
| 6. Very Late (8-14d) | 1,025 | 4.4% | 1.77 | 59.9% | 4.7% |
| 7. Severely Late (15+d) | 551 | 2.4% | 1.34 | 77.5% | 0.5% |

![Delay Impact on Ratings](figures/03_delay_impact_on_ratings.png)

---

### Q3. Which sellers or delivery partners cause the most delays?
> **Dataset Note (Real-World Caveat):** The Olist schema does **not** include an explicit `carrier_id`. To isolate seller vs. logistics responsibility rigorously, we decompose total delivery time into:
> 1. **Seller Handling Time:** `order_delivered_carrier_date - order_approved_at` (and `shipping_limit_date` breaches)
> 2. **Carrier Transit Time:** `order_delivered_customer_date - order_delivered_carrier_date` across `seller_state -> customer_state` lanes.

- Out of **140 sellers** (≥15 delivered orders), **14 sellers** were flagged specifically as **Seller Dispatch Bottlenecks**.

| Seller (prefix) | State | Orders | Late % | Avg Handling | Missed Ship Limit | Avg Transit | Primary Delay Driver |
|---|---|---:|---:|---:|---:|---:|---|
| `cc53224136` | SP | 50 | 56.0% | 10.9d | 100.0% | 11.2d | Seller Dispatch Bottleneck |
| `703c94201d` | SP | 118 | 55.1% | 10.1d | 100.0% | 12.7d | Both Seller & Carrier |
| `6f94ba3697` | RJ | 62 | 54.8% | 9.3d | 100.0% | 13.6d | Both Seller & Carrier |
| `4ccae63ac7` | SC | 92 | 54.4% | 9.6d | 100.0% | 12.5d | Both Seller & Carrier |
| `3bd69bdbd3` | SP | 228 | 54.0% | 11.0d | 100.0% | 11.1d | Seller Dispatch Bottleneck |
| `f3f399f522` | RJ | 140 | 51.4% | 9.6d | 100.0% | 13.0d | Both Seller & Carrier |
| `eeb44f734a` | MG | 118 | 49.1% | 9.2d | 100.0% | 13.0d | Both Seller & Carrier |
| `85af8164e8` | GO | 61 | 47.5% | 8.5d | 100.0% | 15.4d | Both Seller & Carrier |

**Worst Inter-State Shipping Lanes (Carrier Proxy):**

| Shipping Lane | Type | Orders | Late % | Avg Transit | Avg Rating |
|---|---|---:|---:|---:|---:|
| RJ -> BA | Inter-State | 60 | 45.0% | 18.8d | 3.53 |
| PR -> PE | Inter-State | 67 | 41.8% | 20.1d | 3.46 |
| MG -> MA | Inter-State | 53 | 41.5% | 24.9d | 3.43 |
| RJ -> RS | Inter-State | 100 | 40.0% | 15.3d | 3.50 |
| SP -> CE | Inter-State | 349 | 39.8% | 21.7d | 3.50 |
| MG -> PA | Inter-State | 61 | 39.3% | 26.1d | 3.41 |
| SP -> AL | Inter-State | 380 | 39.2% | 24.0d | 3.49 |
| MG -> PE | Inter-State | 54 | 38.9% | 19.8d | 3.72 |

![Seller vs Carrier Root Cause](figures/04_seller_vs_carrier_root_cause.png)

---

### Q4. What percentage of customers place repeat orders?
- Overall repeat customer rate is **10.09%** (`customer_unique_id` level — avoiding the classic Olist trap of grouping by per-order `customer_id`).
- **First-order delivery experience is decisive:** Customers whose first order arrived **on-time** reordered at **12.33%**, whereas those hit by a **late first order** reordered at only **1.76%**.

![Repeat Rate and First-Order Impact](figures/05_repeat_rate_and_first_order_impact.png)
![Cohort Retention Heatmap](figures/06_cohort_retention_heatmap.png)

---

### Q5. Which customer segments are at risk of leaving?
- Combining **RFM scores** (Recency, Frequency, Monetary via SQL `NTILE(5)`) with **delivery failure exposure** identifies **2,939 priority at-risk customers** representing **BRL 688,961.39** in historical spend (`data/processed/priority_retention_list.csv`).

| Customer Segment | Customers | Total Revenue | Avg Recency | % Hit by Late Delivery | Avg Review |
|---|---:|---:|---:|---:|---:|
| Hibernating / Lost | 6,916 | BRL 1,357,569.97 | 412d | 11.3% | 4.41 |
| Need Attention / New | 7,717 | BRL 1,334,854.90 | 146d | 12.6% | 4.40 |
| Promising High-Value | 2,113 | BRL 655,668.16 | 79d | 12.2% | 4.41 |
| High Churn Risk (Service Burned) | 2,455 | BRL 493,928.45 | 246d | 100.0% | 1.28 |
| Champions / Loyal | 1,234 | BRL 490,979.07 | 71d | 22.9% | 4.33 |
| At Risk (Repeat Buyer) | 484 | BRL 195,032.94 | 377d | 23.8% | 4.31 |

![RFM Segments and Churn Risk](figures/07_rfm_segments_and_churn_risk.png)

---

### Q6. How much revenue is associated with delayed or cancelled orders?
- **Direct Delayed Delivered Revenue:** BRL 975,775.90
- **Direct Cancelled / Unavailable Revenue:** BRL 74,148.52
- **Total Direct Revenue at Risk:** **BRL 1,049,924.42** (**22.39%** of GMV)
- **Estimated Future Churn Loss:** **BRL 100,835.17** (calculated as `late_orders × repeat_rate_gap × AOV`)
- **Total Combined Exposure (Direct + Projected Churn):** **BRL 1,150,759.59**

**Top Product Categories by Revenue at Risk:**

| Category | Orders | Late % | Avg Rating | Revenue at Risk |
|---|---:|---:|---:|---:|
| Health Beauty | 2,723 | 20.8% | 3.99 | BRL 109,206.86 |
| Watches Gifts | 1,602 | 20.5% | 3.97 | BRL 95,855.15 |
| Computers Accessories | 1,881 | 21.6% | 3.94 | BRL 94,997.04 |
| Furniture Decor | 2,054 | 22.0% | 3.96 | BRL 93,949.74 |
| Bed Bath Table | 2,674 | 20.8% | 4.01 | BRL 93,319.98 |
| Electronics | 1,117 | 21.1% | 3.99 | BRL 76,612.87 |
| Sports Leisure | 1,836 | 20.5% | 3.97 | BRL 69,105.41 |
| Auto | 1,307 | 21.9% | 3.96 | BRL 67,496.11 |

![Monthly GMV and Late Rate](figures/01_monthly_gmv_and_late_rate.png)
![Revenue at Risk Breakdown](figures/08_revenue_at_risk_breakdown.png)

---

## 3. Data Quality & Engineering Controls
- **Avoided Join Fan-Out:** Pre-aggregated `order_items`, `order_payments`, and ranked latest `order_reviews` inside SQL view `vw_order_master` (strictly 1 row per `order_id`).
- **Resolved Olist Identifier Trap:** Computed retention strictly using `customer_unique_id`, never `customer_id`.
- **Standardized Messy Fields:** Normalized **138** inconsistent city strings; collapsed **658** duplicate zip prefix geolocation records.
- **Timestamp Sanity Check:** Flagged **0** rows with delivery timestamps earlier than purchase timestamp.

---

## 4. Recommended Action Plan & Business Impact

1. **Dynamic Lane-Level SLA Buffers (Quick Win — 30 Days)**
   - Stop quoting under-buffered dates on long-haul lanes to ****PE** (38.6%), **PA** (38.0%), **MA** (37.5%), **BA** (37.1%)**. Adding +3 to +5 days on high-variance routes aligns customer expectations and cuts avoidable 1-star reviews.
2. **Seller Dispatch SLA Enforcement (60 Days)**
   - Target the **14 Seller Dispatch Bottleneck** merchants with a strict 48-hour carrier handoff SLA, automated breach alerts, and temporary Buy-Box demotion above 25% missed ship limits.
3. **Regional Cross-Dock / 3PL Partnerships (90–180 Days)**
   - Forward-stock top-selling SKUs in high-risk categories (see table above) closer to Northeast/North demand clusters to shorten carrier transit time.
4. **Automated Service Recovery & Win-Back Campaigns (Immediate)**
   - Deploy `data/processed/priority_retention_list.csv` (and Excel sheet `Retention_Campaign_List`):
     - **P1 Immediate / At-Risk Repeat Buyers:** 15% win-back voucher + free express shipping.
     - **Service-Burned (Late + 1–2★):** Automated apology within 24h of >3d delay + BRL 25 credit + SLA guarantee.

*(Dynamic ROI sensitivity model available in `reports/olist_initial_data_validation.xlsx` -> sheet `SLA_Recommendations`.)*
