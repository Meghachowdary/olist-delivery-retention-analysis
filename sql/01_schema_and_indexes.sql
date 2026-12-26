-- ============================================================================
-- Olist E-commerce Delivery Performance & Customer Retention Analysis
-- File: 01_schema_and_indexes.sql
-- Purpose: Normalized SQLite schema mirroring all 9 Olist CSV tables,
--          plus analytical views and performance indexes.
-- Compatible with: SQLite 3.35+ (window functions & CTEs supported)
-- ============================================================================

PRAGMA foreign_keys = OFF;

DROP VIEW IF EXISTS vw_order_master;
DROP TABLE IF EXISTS order_items;
DROP TABLE IF EXISTS order_payments;
DROP TABLE IF EXISTS order_reviews;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS sellers;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS geolocation;
DROP TABLE IF EXISTS product_category_translation;

-- 1. Customers (NOTE: customer_id is per-order; customer_unique_id identifies the person)
CREATE TABLE customers (
    customer_id               TEXT PRIMARY KEY,
    customer_unique_id        TEXT NOT NULL,
    customer_zip_code_prefix  TEXT,
    customer_city             TEXT,
    customer_state            TEXT
);

-- 2. Sellers
CREATE TABLE sellers (
    seller_id                 TEXT PRIMARY KEY,
    seller_zip_code_prefix    TEXT,
    seller_city               TEXT,
    seller_state              TEXT
);

-- 3. Products
CREATE TABLE products (
    product_id                  TEXT PRIMARY KEY,
    product_category_name       TEXT,
    product_name_lenght         REAL,
    product_description_lenght  REAL,
    product_photos_qty          REAL,
    product_weight_g            REAL,
    product_length_cm           REAL,
    product_height_cm           REAL,
    product_width_cm            REAL
);

-- 4. Product Category Translation (Portuguese -> English)
CREATE TABLE product_category_translation (
    product_category_name          TEXT PRIMARY KEY,
    product_category_name_english  TEXT
);

-- 5. Geolocation (deduplicated mean lat/lng per zip prefix during ETL)
CREATE TABLE geolocation (
    geolocation_zip_code_prefix  TEXT PRIMARY KEY,
    geolocation_lat              REAL,
    geolocation_lng              REAL,
    geolocation_city             TEXT,
    geolocation_state            TEXT
);

-- 6. Orders
CREATE TABLE orders (
    order_id                       TEXT PRIMARY KEY,
    customer_id                    TEXT NOT NULL,
    order_status                   TEXT NOT NULL,
    order_purchase_timestamp       TEXT,
    order_approved_at              TEXT,
    order_delivered_carrier_date   TEXT,
    order_delivered_customer_date  TEXT,
    order_estimated_delivery_date  TEXT,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

-- 7. Order Items
CREATE TABLE order_items (
    order_id             TEXT NOT NULL,
    order_item_id        INTEGER NOT NULL,
    product_id           TEXT,
    seller_id            TEXT,
    shipping_limit_date  TEXT,
    price                REAL,
    freight_value        REAL,
    PRIMARY KEY (order_id, order_item_id),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id),
    FOREIGN KEY (seller_id) REFERENCES sellers(seller_id)
);

-- 8. Order Payments
CREATE TABLE order_payments (
    order_id              TEXT NOT NULL,
    payment_sequential    INTEGER NOT NULL,
    payment_type          TEXT,
    payment_installments  INTEGER,
    payment_value         REAL,
    PRIMARY KEY (order_id, payment_sequential),
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);

-- 9. Order Reviews
CREATE TABLE order_reviews (
    review_id                TEXT NOT NULL,
    order_id                 TEXT NOT NULL,
    review_score             INTEGER,
    review_comment_title     TEXT,
    review_comment_message   TEXT,
    review_creation_date     TEXT,
    review_answer_timestamp  TEXT,
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);

-- Analytical Indexes
CREATE INDEX idx_customers_unique   ON customers(customer_unique_id);
CREATE INDEX idx_customers_geo      ON customers(customer_state, customer_city);
CREATE INDEX idx_orders_customer    ON orders(customer_id);
CREATE INDEX idx_orders_status      ON orders(order_status);
CREATE INDEX idx_orders_purchase    ON orders(order_purchase_timestamp);
CREATE INDEX idx_items_seller       ON order_items(seller_id);
CREATE INDEX idx_items_product      ON order_items(product_id);
CREATE INDEX idx_payments_order     ON order_payments(order_id);
CREATE INDEX idx_reviews_order      ON order_reviews(order_id);

-- ============================================================================
-- Analytical Master View (1 row per order — avoids join fan-out!)
-- Pre-aggregates payments, items, primary seller, and latest review per order.
-- ============================================================================
CREATE VIEW vw_order_master AS
WITH item_agg AS (
    SELECT
        oi.order_id,
        COUNT(*) AS item_count,
        SUM(oi.price) AS items_price,
        SUM(oi.freight_value) AS total_freight,
        SUM(oi.price + oi.freight_value) AS gross_order_value,
        MAX(oi.shipping_limit_date) AS max_shipping_limit_date,
        COUNT(DISTINCT oi.seller_id) AS seller_count,
        MIN(oi.seller_id) AS primary_seller_id,
        MIN(oi.product_id) AS primary_product_id
    FROM order_items oi
    GROUP BY oi.order_id
),
pay_agg AS (
    SELECT
        op.order_id,
        SUM(op.payment_value) AS total_payment_value,
        MAX(op.payment_installments) AS max_installments,
        GROUP_CONCAT(DISTINCT op.payment_type) AS payment_types
    FROM order_payments op
    GROUP BY op.order_id
),
rev_ranked AS (
    SELECT
        r.order_id,
        r.review_score,
        r.review_comment_message,
        ROW_NUMBER() OVER (
            PARTITION BY r.order_id
            ORDER BY COALESCE(r.review_answer_timestamp, r.review_creation_date) DESC,
                     r.review_id DESC
        ) AS rn
    FROM order_reviews r
)
SELECT
    o.order_id,
    o.customer_id,
    c.customer_unique_id,
    c.customer_city,
    c.customer_state,
    c.customer_zip_code_prefix,
    o.order_status,
    o.order_purchase_timestamp,
    o.order_approved_at,
    o.order_delivered_carrier_date,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    STRFTIME('%Y-%m', o.order_purchase_timestamp) AS order_month,
    COALESCE(ia.item_count, 0) AS item_count,
    COALESCE(ia.items_price, 0.0) AS items_price,
    COALESCE(ia.total_freight, 0.0) AS total_freight,
    COALESCE(pa.total_payment_value, ia.gross_order_value, 0.0) AS order_revenue,
    COALESCE(pa.max_installments, 0) AS max_installments,
    COALESCE(pa.payment_types, 'unknown') AS payment_types,
    ia.primary_seller_id,
    ia.max_shipping_limit_date,
    s.seller_city,
    s.seller_state,
    COALESCE(pct.product_category_name_english, p.product_category_name, 'unknown') AS product_category,
    rr.review_score,
    CASE
        WHEN o.order_delivered_customer_date IS NOT NULL
         AND o.order_purchase_timestamp IS NOT NULL
        THEN ROUND(JULIANDAY(o.order_delivered_customer_date) - JULIANDAY(o.order_purchase_timestamp), 2)
    END AS actual_delivery_days,
    CASE
        WHEN o.order_estimated_delivery_date IS NOT NULL
         AND o.order_purchase_timestamp IS NOT NULL
        THEN ROUND(JULIANDAY(o.order_estimated_delivery_date) - JULIANDAY(o.order_purchase_timestamp), 2)
    END AS estimated_delivery_days,
    CASE
        WHEN o.order_delivered_customer_date IS NOT NULL
         AND o.order_estimated_delivery_date IS NOT NULL
        THEN ROUND(JULIANDAY(o.order_delivered_customer_date) - JULIANDAY(o.order_estimated_delivery_date), 2)
    END AS delay_days,
    CASE
        WHEN o.order_delivered_carrier_date IS NOT NULL
         AND o.order_approved_at IS NOT NULL
        THEN ROUND(JULIANDAY(o.order_delivered_carrier_date) - JULIANDAY(o.order_approved_at), 2)
    END AS seller_handling_days,
    CASE
        WHEN o.order_delivered_carrier_date IS NOT NULL
         AND ia.max_shipping_limit_date IS NOT NULL
        THEN ROUND(JULIANDAY(o.order_delivered_carrier_date) - JULIANDAY(ia.max_shipping_limit_date), 2)
    END AS seller_dispatch_vs_limit_days,
    CASE
        WHEN o.order_delivered_customer_date IS NOT NULL
         AND o.order_delivered_carrier_date IS NOT NULL
        THEN ROUND(JULIANDAY(o.order_delivered_customer_date) - JULIANDAY(o.order_delivered_carrier_date), 2)
    END AS carrier_transit_days,
    CASE
        WHEN o.order_status = 'delivered'
         AND o.order_delivered_customer_date IS NOT NULL
         AND o.order_estimated_delivery_date IS NOT NULL
         AND JULIANDAY(o.order_delivered_customer_date) > JULIANDAY(o.order_estimated_delivery_date)
        THEN 1
        WHEN o.order_status = 'delivered'
         AND o.order_delivered_customer_date IS NOT NULL
         AND o.order_estimated_delivery_date IS NOT NULL
        THEN 0
    END AS is_late
FROM orders o
JOIN customers c
    ON o.customer_id = c.customer_id
LEFT JOIN item_agg ia
    ON o.order_id = ia.order_id
LEFT JOIN pay_agg pa
    ON o.order_id = pa.order_id
LEFT JOIN sellers s
    ON ia.primary_seller_id = s.seller_id
LEFT JOIN products p
    ON ia.primary_product_id = p.product_id
LEFT JOIN product_category_translation pct
    ON p.product_category_name = pct.product_category_name
LEFT JOIN rev_ranked rr
    ON o.order_id = rr.order_id AND rr.rn = 1;
