-- ============================================================================
-- Olist E-commerce Delivery Performance & Customer Retention Analysis
-- File: 02_business_analysis_queries.sql
-- Purpose: Portfolio-grade SQL queries demonstrating JOINs, CTEs, subqueries,
--          NTILE/RANK/LAG/ROW_NUMBER window functions, and cohort retention.
-- ============================================================================


-- ----------------------------------------------------------------------------
-- Q0: Executive KPI Summary
-- ----------------------------------------------------------------------------
WITH base AS (
    SELECT * FROM vw_order_master
)
SELECT
    COUNT(*) AS total_orders,
    COUNT(DISTINCT customer_unique_id) AS unique_customers,
    SUM(CASE WHEN order_status = 'delivered' THEN 1 ELSE 0 END) AS delivered_orders,
    SUM(CASE WHEN order_status IN ('canceled', 'unavailable') THEN 1 ELSE 0 END) AS cancelled_or_unavailable_orders,
    ROUND(100.0 * SUM(CASE WHEN is_late = 1 THEN 1 ELSE 0 END)
          / NULLIF(SUM(CASE WHEN is_late IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS late_delivery_rate_pct,
    ROUND(AVG(CASE WHEN is_late IS NOT NULL THEN actual_delivery_days END), 2) AS avg_actual_delivery_days,
    ROUND(AVG(CASE WHEN is_late IS NOT NULL THEN estimated_delivery_days END), 2) AS avg_estimated_delivery_days,
    ROUND(AVG(CASE WHEN is_late = 1 THEN delay_days END), 2) AS avg_days_late_when_delayed,
    ROUND(AVG(review_score), 2) AS avg_review_score,
    ROUND(SUM(order_revenue), 2) AS total_gmv,
    ROUND(SUM(CASE WHEN is_late = 1 THEN order_revenue ELSE 0 END), 2) AS revenue_on_late_orders,
    ROUND(SUM(CASE WHEN order_status IN ('canceled', 'unavailable') THEN order_revenue ELSE 0 END), 2) AS revenue_on_cancelled_orders
FROM base;


-- ----------------------------------------------------------------------------
-- Q1: Which cities and states have the highest delivery delays?
-- Techniques: CTE, GROUP BY, HAVING volume threshold, RANK() window function
-- ----------------------------------------------------------------------------
WITH city_stats AS (
    SELECT
        customer_state,
        customer_city,
        COUNT(*) AS delivered_orders,
        SUM(is_late) AS late_orders,
        ROUND(100.0 * SUM(is_late) / COUNT(*), 2) AS late_rate_pct,
        ROUND(AVG(actual_delivery_days), 2) AS avg_delivery_days,
        ROUND(AVG(delay_days), 2) AS avg_delay_vs_est_days,
        ROUND(AVG(CASE WHEN is_late = 1 THEN delay_days END), 2) AS avg_days_late_when_delayed,
        ROUND(AVG(review_score), 2) AS avg_review_score,
        ROUND(SUM(CASE WHEN is_late = 1 THEN order_revenue ELSE 0 END), 2) AS late_revenue
    FROM vw_order_master
    WHERE is_late IS NOT NULL
    GROUP BY customer_state, customer_city
    HAVING COUNT(*) >= 30   -- minimum order threshold avoids small-sample noise
)
SELECT
    RANK() OVER (ORDER BY late_rate_pct DESC, late_orders DESC) AS delay_risk_rank,
    customer_state,
    customer_city,
    delivered_orders,
    late_orders,
    late_rate_pct,
    avg_delivery_days,
    avg_delay_vs_est_days,
    avg_days_late_when_delayed,
    avg_review_score,
    late_revenue
FROM city_stats
ORDER BY delay_risk_rank
LIMIT 20;


-- ----------------------------------------------------------------------------
-- Q1b: State-level Delivery Performance vs National Average (Subquery)
-- ----------------------------------------------------------------------------
SELECT
    customer_state,
    COUNT(*) AS delivered_orders,
    ROUND(100.0 * SUM(is_late) / COUNT(*), 2) AS late_rate_pct,
    ROUND(100.0 * SUM(is_late) / COUNT(*) - (
        SELECT 100.0 * AVG(is_late)
        FROM vw_order_master
        WHERE is_late IS NOT NULL
    ), 2) AS variance_vs_national_pp,
    ROUND(AVG(actual_delivery_days), 2) AS avg_actual_days,
    ROUND(AVG(estimated_delivery_days), 2) AS avg_est_days,
    ROUND(AVG(review_score), 2) AS avg_review_score
FROM vw_order_master
WHERE is_late IS NOT NULL
GROUP BY customer_state
HAVING COUNT(*) >= 20
ORDER BY late_rate_pct DESC;


-- ----------------------------------------------------------------------------
-- Q2: Do late deliveries lead to lower customer ratings?
-- Techniques: CASE bucketing, conditional aggregation, window % share
-- ----------------------------------------------------------------------------
WITH delay_buckets AS (
    SELECT
        order_id,
        review_score,
        delay_days,
        CASE
            WHEN delay_days <= -7 THEN '1. Very Early (7+ days early)'
            WHEN delay_days <= -1 THEN '2. Early (1-6 days early)'
            WHEN delay_days <= 0  THEN '3. On Time (same day)'
            WHEN delay_days <= 3  THEN '4. Slightly Late (1-3 days)'
            WHEN delay_days <= 7  THEN '5. Moderately Late (4-7 days)'
            WHEN delay_days <= 14 THEN '6. Very Late (8-14 days)'
            ELSE                       '7. Severely Late (15+ days)'
        END AS delivery_bucket
    FROM vw_order_master
    WHERE is_late IS NOT NULL
      AND review_score IS NOT NULL
)
SELECT
    delivery_bucket,
    COUNT(*) AS reviewed_orders,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_of_orders_pct,
    ROUND(AVG(review_score), 2) AS avg_review_score,
    ROUND(100.0 * SUM(CASE WHEN review_score = 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_1_star,
    ROUND(100.0 * SUM(CASE WHEN review_score <= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_low_rating_1_2,
    ROUND(100.0 * SUM(CASE WHEN review_score = 5 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_5_star
FROM delay_buckets
GROUP BY delivery_bucket
ORDER BY delivery_bucket;


-- ----------------------------------------------------------------------------
-- Q3: Which sellers & shipping lanes cause the most delays?
-- Note: Olist lacks carrier_id; we separate Seller Handling vs Carrier Transit
-- ----------------------------------------------------------------------------
WITH seller_perf AS (
    SELECT
        primary_seller_id AS seller_id,
        seller_state,
        seller_city,
        COUNT(*) AS delivered_orders,
        SUM(is_late) AS late_orders,
        ROUND(100.0 * SUM(is_late) / COUNT(*), 2) AS late_rate_pct,
        ROUND(AVG(seller_handling_days), 2) AS avg_seller_handling_days,
        ROUND(100.0 * SUM(CASE WHEN seller_dispatch_vs_limit_days > 0 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_missed_ship_limit,
        ROUND(AVG(carrier_transit_days), 2) AS avg_carrier_transit_days,
        ROUND(AVG(review_score), 2) AS avg_review_score,
        ROUND(SUM(order_revenue), 2) AS seller_gmv,
        ROUND(SUM(CASE WHEN is_late = 1 THEN order_revenue ELSE 0 END), 2) AS late_gmv
    FROM vw_order_master
    WHERE is_late IS NOT NULL
      AND primary_seller_id IS NOT NULL
    GROUP BY primary_seller_id, seller_state, seller_city
    HAVING COUNT(*) >= 15
)
SELECT
    ROW_NUMBER() OVER (ORDER BY late_rate_pct DESC, late_orders DESC) AS worst_seller_rank,
    seller_id,
    seller_state,
    delivered_orders,
    late_orders,
    late_rate_pct,
    avg_seller_handling_days,
    pct_missed_ship_limit,
    avg_carrier_transit_days,
    CASE
        WHEN pct_missed_ship_limit >= 35 AND avg_carrier_transit_days < 12 THEN 'Seller Dispatch Bottleneck'
        WHEN avg_carrier_transit_days >= 12 AND pct_missed_ship_limit < 25 THEN 'Carrier Transit Bottleneck'
        WHEN pct_missed_ship_limit >= 25 AND avg_carrier_transit_days >= 10 THEN 'Both Seller & Carrier'
        ELSE 'Mixed / SLA Too Tight'
    END AS primary_delay_driver,
    avg_review_score,
    late_gmv
FROM seller_perf
ORDER BY worst_seller_rank
LIMIT 20;


-- Q3b: Inter-state Shipping Lane Delay Analysis (Proxy for Carrier Performance)
SELECT
    seller_state || ' -> ' || customer_state AS shipping_lane,
    CASE WHEN seller_state = customer_state THEN 'Intra-State' ELSE 'Inter-State' END AS lane_type,
    COUNT(*) AS delivered_orders,
    ROUND(100.0 * SUM(is_late) / COUNT(*), 2) AS late_rate_pct,
    ROUND(AVG(carrier_transit_days), 2) AS avg_carrier_transit_days,
    ROUND(AVG(delay_days), 2) AS avg_delay_vs_est_days,
    ROUND(AVG(review_score), 2) AS avg_review_score
FROM vw_order_master
WHERE is_late IS NOT NULL
  AND seller_state IS NOT NULL
GROUP BY seller_state, customer_state
HAVING COUNT(*) >= 50
ORDER BY late_rate_pct DESC, avg_carrier_transit_days DESC
LIMIT 20;


-- ----------------------------------------------------------------------------
-- Q4: What percentage of customers place repeat orders?
-- Uses customer_unique_id (NOT customer_id, which is unique per order in Olist)
-- ----------------------------------------------------------------------------
WITH customer_orders AS (
    SELECT
        customer_unique_id,
        COUNT(DISTINCT order_id) AS order_count,
        MIN(order_purchase_timestamp) AS first_order_date,
        MAX(order_purchase_timestamp) AS last_order_date,
        SUM(order_revenue) AS lifetime_value,
        MAX(COALESCE(is_late, 0)) AS ever_experienced_late
    FROM vw_order_master
    WHERE order_status NOT IN ('canceled', 'unavailable')
    GROUP BY customer_unique_id
),
order_freq_summary AS (
    SELECT
        CASE
            WHEN order_count = 1 THEN '1 order (One-time)'
            WHEN order_count = 2 THEN '2 orders'
            WHEN order_count = 3 THEN '3 orders'
            ELSE '4+ orders'
        END AS frequency_bucket,
        COUNT(*) AS customer_count,
        ROUND(AVG(lifetime_value), 2) AS avg_ltv,
        ROUND(100.0 * AVG(ever_experienced_late), 2) AS pct_experienced_late
    FROM customer_orders
    GROUP BY frequency_bucket
)
SELECT
    frequency_bucket,
    customer_count,
    ROUND(100.0 * customer_count / SUM(customer_count) OVER (), 2) AS pct_of_customers,
    avg_ltv,
    pct_experienced_late
FROM order_freq_summary
ORDER BY frequency_bucket;


-- Q4b: Impact of First-Order Delivery Experience on Repeat Purchase Rate
WITH first_order_ranked AS (
    SELECT
        customer_unique_id,
        order_id,
        is_late,
        review_score,
        COUNT(*) OVER (PARTITION BY customer_unique_id) AS total_customer_orders,
        ROW_NUMBER() OVER (PARTITION BY customer_unique_id ORDER BY order_purchase_timestamp ASC) AS order_seq
    FROM vw_order_master
    WHERE order_status = 'delivered'
      AND is_late IS NOT NULL
)
SELECT
    CASE WHEN is_late = 1 THEN 'First Order Late' ELSE 'First Order On-Time' END AS first_order_experience,
    COUNT(*) AS customers,
    SUM(CASE WHEN total_customer_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    ROUND(100.0 * SUM(CASE WHEN total_customer_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct,
    ROUND(AVG(review_score), 2) AS avg_first_order_rating
FROM first_order_ranked
WHERE order_seq = 1
GROUP BY first_order_experience;


-- ----------------------------------------------------------------------------
-- Q5: Customer RFM Segmentation & Churn Risk (NTILE Window Functions)
-- Reference date = max(order_purchase_timestamp) + 1 day in dataset
-- ----------------------------------------------------------------------------
WITH ref AS (
    SELECT DATE(MAX(order_purchase_timestamp), '+1 day') AS ref_date
    FROM vw_order_master
),
cust_metrics AS (
    SELECT
        m.customer_unique_id,
        CAST(JULIANDAY(r.ref_date) - JULIANDAY(MAX(m.order_purchase_timestamp)) AS INTEGER) AS recency_days,
        COUNT(DISTINCT m.order_id) AS frequency,
        ROUND(SUM(m.order_revenue), 2) AS monetary,
        SUM(COALESCE(m.is_late, 0)) AS late_order_count,
        ROUND(AVG(m.review_score), 2) AS avg_review_score
    FROM vw_order_master m
    CROSS JOIN ref r
    WHERE m.order_status = 'delivered'
    GROUP BY m.customer_unique_id, r.ref_date
),
rfm_scores AS (
    SELECT
        *,
        NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,   -- 5 = most recent
        CASE
            WHEN frequency >= 4 THEN 5
            WHEN frequency = 3  THEN 4
            WHEN frequency = 2  THEN 3
            ELSE 1
        END AS f_score,
        NTILE(5) OVER (ORDER BY monetary ASC) AS m_score        -- 5 = highest spend
    FROM cust_metrics
),
segmented AS (
    SELECT
        *,
        CASE
            WHEN r_score >= 4 AND f_score >= 3 THEN 'Champions / Loyal'
            WHEN f_score >= 3 AND r_score <= 2 THEN 'At Risk (Repeat Buyer)'
            WHEN late_order_count >= 1 AND avg_review_score <= 2 THEN 'High Churn Risk (Service Burned)'
            WHEN r_score >= 4 AND m_score >= 4 THEN 'Promising High-Value'
            WHEN r_score >= 3 THEN 'Need Attention / New'
            ELSE 'Hibernating / Lost'
        END AS customer_segment
    FROM rfm_scores
)
SELECT
    customer_segment,
    COUNT(*) AS customers,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_customers,
    ROUND(AVG(recency_days), 1) AS avg_recency_days,
    ROUND(AVG(frequency), 2) AS avg_frequency,
    ROUND(AVG(monetary), 2) AS avg_monetary,
    ROUND(SUM(monetary), 2) AS segment_total_revenue,
    ROUND(AVG(avg_review_score), 2) AS avg_review_score,
    ROUND(100.0 * SUM(CASE WHEN late_order_count >= 1 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_hit_by_late_delivery
FROM segmented
GROUP BY customer_segment
ORDER BY segment_total_revenue DESC;


-- ----------------------------------------------------------------------------
-- Q6: Revenue Associated with Delayed or Cancelled Orders (Monthly Trend + MoM)
-- Techniques: Conditional aggregation, LAG() window function
-- ----------------------------------------------------------------------------
WITH monthly AS (
    SELECT
        order_month,
        COUNT(*) AS total_orders,
        ROUND(SUM(order_revenue), 2) AS total_gmv,
        ROUND(SUM(CASE WHEN order_status IN ('canceled', 'unavailable') THEN order_revenue ELSE 0 END), 2) AS cancelled_revenue,
        ROUND(SUM(CASE WHEN is_late = 1 THEN order_revenue ELSE 0 END), 2) AS delayed_revenue,
        ROUND(100.0 * SUM(CASE WHEN is_late = 1 THEN 1 ELSE 0 END)
              / NULLIF(SUM(CASE WHEN is_late IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS late_rate_pct
    FROM vw_order_master
    WHERE order_month IS NOT NULL
    GROUP BY order_month
)
SELECT
    order_month,
    total_orders,
    total_gmv,
    cancelled_revenue,
    delayed_revenue,
    ROUND(cancelled_revenue + delayed_revenue, 2) AS total_revenue_at_risk,
    ROUND(100.0 * (cancelled_revenue + delayed_revenue) / NULLIF(total_gmv, 0), 2) AS pct_gmv_at_risk,
    late_rate_pct,
    ROUND(late_rate_pct - LAG(late_rate_pct) OVER (ORDER BY order_month), 2) AS late_rate_mom_pp
FROM monthly
ORDER BY order_month;


-- ----------------------------------------------------------------------------
-- Q7: Product Categories Driving Highest Delay Rate & Revenue at Risk
-- ----------------------------------------------------------------------------
SELECT
    product_category,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN is_late = 1 THEN 1 ELSE 0 END) AS late_orders,
    ROUND(100.0 * SUM(CASE WHEN is_late = 1 THEN 1 ELSE 0 END)
          / NULLIF(SUM(CASE WHEN is_late IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS late_rate_pct,
    ROUND(AVG(review_score), 2) AS avg_review_score,
    ROUND(SUM(CASE WHEN is_late = 1 OR order_status IN ('canceled', 'unavailable') THEN order_revenue ELSE 0 END), 2) AS revenue_at_risk
FROM vw_order_master
GROUP BY product_category
HAVING COUNT(*) >= 40
ORDER BY revenue_at_risk DESC
LIMIT 15;
