"""
01_generate_sample_data.py
--------------------------
Generates a realistic, statistically calibrated synthetic dataset matching the
exact 9-table schema of the Kaggle Brazilian E-commerce Public Dataset (Olist).

Purpose:
  - Enables immediate end-to-end testing of the Excel validation, Python ETL,
    SQLite SQL queries, matplotlib visualizations, and Power BI/HTML dashboards.
  - Automatically skips generation if real Olist CSV files are already detected
    in data/raw/ (unless --force is passed).

IMPORTANT: Synthetic data is strictly flagged via data/raw/DATA_SOURCE.txt so
every report and chart clearly labels whether metrics come from SYNTHETIC_DEMO
or REAL_OLIST_KAGGLE.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"

EXPECTED_FILES = [
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_products_dataset.csv",
    "olist_geolocation_dataset.csv",
    "product_category_name_translation.csv",
]

# State profiles: (state, weight, avg_transit_days, est_buffer_days, lat, lng, cities)
STATE_PROFILES = [
    ("SP", 0.360,  5.2,  9.5, -23.55, -46.63, ["sao paulo", "campinas", "santos", "guarulhos", "ribeirao preto"]),
    ("RJ", 0.130, 10.5, 11.2, -22.91, -43.17, ["rio de janeiro", "niteroi", "duque de caxias", "nova iguacu"]),
    ("MG", 0.115,  8.6, 11.8, -19.92, -43.94, ["belo horizonte", "uberlandia", "contagem", "juiz de fora"]),
    ("RS", 0.055, 11.4, 13.5, -30.03, -51.23, ["porto alegre", "caxias do sul", "canoas"]),
    ("PR", 0.052,  8.8, 12.2, -25.43, -49.27, ["curitiba", "londrina", "maringa"]),
    ("SC", 0.038, 10.2, 12.6, -27.59, -48.55, ["florianopolis", "joinville", "blumenau"]),
    ("BA", 0.042, 15.8, 14.5, -12.97, -38.50, ["salvador", "feira de santana", "vitoria da conquista"]),
    ("CE", 0.025, 17.5, 15.2,  -3.73, -38.53, ["fortaleza", "juazeiro do norte", "sobral"]),
    ("PE", 0.028, 15.2, 14.8,  -8.05, -34.88, ["recife", "jaboatao dos guararapes", "olinda"]),
    ("GO", 0.024, 11.8, 13.5, -16.69, -49.26, ["goiania", "aparecida de goiania", "anapolis"]),
    ("DF", 0.026,  9.6, 12.5, -15.79, -47.88, ["brasilia"]),
    ("ES", 0.025, 12.6, 12.0, -20.32, -40.34, ["vitoria", "vila velha", "serra"]),
    ("MA", 0.026, 19.8, 15.0,  -2.53, -44.30, ["sao luis", "imperatriz"]),
    ("PA", 0.028, 21.5, 16.0,  -1.46, -48.49, ["belem", "ananindeua", "santarem"]),
    ("AL", 0.026, 19.2, 14.2,  -9.65, -35.71, ["maceio", "arapiraca"]),
]

CATEGORIES = [
    ("cama_mesa_banho", "bed_bath_table", 105, 0.11),
    ("beleza_saude", "health_beauty", 130, 0.10),
    ("esporte_lazer", "sports_leisure", 120, 0.09),
    ("informatica_acessorios", "computers_accessories", 160, 0.08),
    ("moveis_decoracao", "furniture_decor", 145, 0.09),
    ("utilidades_domesticas", "housewares", 95, 0.07),
    ("relogios_presentes", "watches_gifts", 210, 0.07),
    ("telefonia", "telephony", 115, 0.06),
    ("automotivo", "auto", 175, 0.06),
    ("brinquedos", "toys", 110, 0.06),
    ("ferramentas_jardim", "garden_tools", 150, 0.05),
    ("eletronicos", "electronics", 240, 0.05),
    ("perfumaria", "perfumery", 125, 0.04),
    ("bebes", "baby", 135, 0.04),
    ("fashion_bolsas_e_acessorios", "fashion_bags_accessories", 95, 0.03),
]

PAYMENT_TYPES = ["credit_card", "boleto", "voucher", "debit_card"]
PAYMENT_WEIGHTS = [0.73, 0.19, 0.055, 0.025]

COMMENT_BAD = [
    "Entrega muito atrasada, fiquei muito decepcionado.",
    "Produto nao chegou no prazo estimado.",
    "Pessima experiencia com a entrega, demorou demais.",
    "Atraso grande e sem atualizacao de rastreio.",
]
COMMENT_GOOD = [
    "Chegou antes do prazo, produto excelente!",
    "Otima compra, entrega rapida e bem embalada.",
    "Recomendo! Tudo conforme o anunciado.",
]


def _make_hex_id(prefix: str, idx: int) -> str:
    return hashlib.md5(f"{prefix}_{idx}".encode("utf-8")).hexdigest()


def is_real_data_present() -> bool:
    marker = RAW_DIR / "DATA_SOURCE.txt"
    if marker.exists() and "SYNTHETIC_DEMO" in marker.read_text(encoding="utf-8"):
        return False
    return all((RAW_DIR / f).exists() for f in EXPECTED_FILES)


def generate(n_orders: int = 24000, seed: int = 42, force: bool = False) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    if not force and is_real_data_present():
        print("[SKIP] Real Olist CSV files detected in data/raw/. Use --force to overwrite.")
        return

    rng = np.random.default_rng(seed)
    print(f"[INFO] Generating synthetic Olist-schema sample dataset ({n_orders:,} orders)...")

    # ---- 1. Product Category Translation ----
    df_cat = pd.DataFrame(
        [(pt, en) for pt, en, _, _ in CATEGORIES],
        columns=["product_category_name", "product_category_name_english"],
    )

    # ---- 2. Products ----
    n_products = 800
    cat_probs = np.array([c[3] for c in CATEGORIES])
    cat_probs /= cat_probs.sum()
    cat_idx = rng.choice(len(CATEGORIES), size=n_products, p=cat_probs)
    product_ids = [_make_hex_id("prod", i) for i in range(n_products)]
    product_base_prices = np.array([CATEGORIES[i][2] for i in cat_idx], dtype=float)
    df_products = pd.DataFrame({
        "product_id": product_ids,
        "product_category_name": [CATEGORIES[i][0] for i in cat_idx],
        "product_name_lenght": rng.integers(25, 65, size=n_products),
        "product_description_lenght": rng.integers(200, 1800, size=n_products),
        "product_photos_qty": rng.integers(1, 6, size=n_products),
        "product_weight_g": np.round(rng.lognormal(mean=6.8, sigma=0.9, size=n_products), 0),
        "product_length_cm": rng.integers(16, 70, size=n_products),
        "product_height_cm": rng.integers(4, 40, size=n_products),
        "product_width_cm": rng.integers(12, 50, size=n_products),
    })
    # Inject small realistic missing values in products
    miss_idx = rng.choice(n_products, size=14, replace=False)
    df_products.loc[miss_idx, "product_category_name"] = np.nan

    # ---- 3. Sellers ----
    n_sellers = 140
    seller_states_pool = ["SP", "MG", "PR", "RJ", "SC", "RS", "BA", "GO", "ES", "PE"]
    seller_state_w = [0.55, 0.10, 0.09, 0.08, 0.05, 0.04, 0.03, 0.025, 0.02, 0.015]
    state_map = {s[0]: s for s in STATE_PROFILES}
    seller_ids = [_make_hex_id("sell", i) for i in range(n_sellers)]
    seller_states = rng.choice(seller_states_pool, size=n_sellers, p=seller_state_w)
    seller_cities = [
        rng.choice(state_map[st][6]) if st in state_map else "sao paulo"
        for st in seller_states
    ]
    seller_zips = [f"{rng.integers(1000, 99999):05d}" for _ in range(n_sellers)]
    # Give ~15% of sellers chronic dispatch delays (operational bottleneck)
    seller_handling_base = rng.lognormal(mean=0.65, sigma=0.45, size=n_sellers)
    slow_sellers = rng.choice(n_sellers, size=int(n_sellers * 0.16), replace=False)
    seller_handling_base[slow_sellers] += rng.uniform(3.2, 6.8, size=len(slow_sellers))
    seller_reliability_penalty = np.zeros(n_sellers)
    seller_reliability_penalty[slow_sellers] = 1.0

    df_sellers = pd.DataFrame({
        "seller_id": seller_ids,
        "seller_zip_code_prefix": seller_zips,
        "seller_city": seller_cities,
        "seller_state": seller_states,
    })

    # ---- 4. Customers & Repeat Purchase Logic ----
    # Create a pool of unique customer profiles first; order loop assigns repeat orders
    state_names = [s[0] for s in STATE_PROFILES]
    state_weights = np.array([s[1] for s in STATE_PROFILES])
    state_weights /= state_weights.sum()

    # In real Olist, ~3.0-3.2% of unique customers place repeat orders.
    # For realistic analytical visibility (while staying close to Olist), use ~6% repeat tendency
    # modulated strongly by first-order delivery experience!
    n_unique_customers = int(n_orders * 0.90)
    uniq_ids = [_make_hex_id("cuniq", i) for i in range(n_unique_customers)]
    uniq_states = rng.choice(state_names, size=n_unique_customers, p=state_weights)
    uniq_cities = [rng.choice(state_map[st][6]) for st in uniq_states]
    uniq_zips = [f"{rng.integers(1000, 99999):05d}" for _ in range(n_unique_customers)]

    # Inject a few uppercase/inconsistent city names to validate cleaning
    dirty_city_idx = rng.choice(n_unique_customers, size=120, replace=False)
    for idx in dirty_city_idx:
        uniq_cities[idx] = uniq_cities[idx].upper() + " "

    # ---- 5. Purchase Timestamps (Jan 2017 - Aug 2018 with Black Friday & growth trend) ----
    all_days = pd.date_range("2017-01-01", "2018-08-29", freq="D")
    day_weights = np.linspace(0.55, 1.85, len(all_days))
    # Nov 2017 Black Friday surge
    bf_mask = (all_days >= "2017-11-20") & (all_days <= "2017-11-30")
    day_weights[bf_mask] *= 2.6
    # Dec 2017 holiday bump
    dec_mask = (all_days >= "2017-12-01") & (all_days <= "2017-12-18")
    day_weights[dec_mask] *= 1.35
    day_weights /= day_weights.sum()

    # Build orders: first assign 1 order to each unique customer, then repeat orders
    base_dates = rng.choice(all_days, size=n_unique_customers, p=day_weights)
    base_order_idx = np.argsort(base_dates)

    # Order records storage
    order_ids = []
    cust_ids = []
    cust_rows = []
    order_statuses = []
    purchase_ts_list = []
    approved_ts_list = []
    carrier_ts_list = []
    delivered_ts_list = []
    est_ts_list = []

    item_rows = []
    payment_rows = []
    review_rows = []

    # Seller popularity (zipf-like skew so top sellers handle more volume)
    seller_weights = rng.lognormal(mean=0.0, sigma=0.85, size=n_sellers)
    seller_weights /= seller_weights.sum()

    # Track order index counter
    ord_counter = 0

    def _emit_order(c_idx: int, p_date: pd.Timestamp, is_repeat: bool = False) -> tuple[bool, int]:
        nonlocal ord_counter
        o_id = _make_hex_id("ord", ord_counter)
        c_id = _make_hex_id("cust", ord_counter)
        ord_counter += 1

        st = uniq_states[c_idx]
        st_prof = state_map[st]
        city = uniq_cities[c_idx]
        zcode = uniq_zips[c_idx]

        cust_rows.append((c_id, uniq_ids[c_idx], zcode, city, st))
        order_ids.append(o_id)
        cust_ids.append(c_id)

        # Random time of day
        p_ts = p_date + pd.Timedelta(hours=int(rng.integers(7, 23)), minutes=int(rng.integers(0, 60)))
        purchase_ts_list.append(p_ts)

        # Pick seller & items (1 to 3 items; mostly 1)
        s_idx = int(rng.choice(n_sellers, p=seller_weights))
        s_state = seller_states[s_idx]
        n_items = int(rng.choice([1, 2, 3], p=[0.88, 0.09, 0.03]))

        # Status probabilities (slightly higher cancel in Black Friday / Feb-Mar crunch)
        ym = p_ts.strftime("%Y-%m")
        cancel_p = 0.011 if ym in ("2017-11", "2018-02", "2018-03") else 0.007
        if p_ts >= pd.Timestamp("2018-08-22"):
            status = rng.choice(
                ["delivered", "shipped", "processing", "canceled", "unavailable"],
                p=[0.62, 0.24, 0.09, 0.03, 0.02],
            )
        else:
            status = rng.choice(
                ["delivered", "canceled", "unavailable", "shipped", "invoiced"],
                p=[0.974, cancel_p, 0.006, 0.019 - cancel_p, 0.001],
            )
        order_statuses.append(status)

        # Approval timestamp
        app_delay_hrs = float(rng.exponential(scale=7.5))
        app_ts = p_ts + pd.Timedelta(hours=round(app_delay_hrs, 2))
        if status == "unavailable" and rng.random() < 0.65:
            approved_ts_list.append(pd.NaT)
        else:
            approved_ts_list.append(app_ts)

        # Shipping limit date (typically 4-6 days after approval)
        ship_limit = app_ts + pd.Timedelta(days=int(rng.choice([4, 5, 6], p=[0.35, 0.45, 0.20])))

        # Estimated delivery date (calibrated like real Olist: conservative buffer
        # in core South/SE states -> ~5-8% late; tighter/noisier in remote North/NE -> ~20-32% late)
        is_remote = st in ("PA", "MA", "AL", "CE", "BA", "PE")
        buffer = 7.5 if is_remote else 11.2
        est_days = max(9.0, float(st_prof[2] * 1.15 + buffer + rng.normal(0, 2.0)))
        est_ts = (p_ts + pd.Timedelta(days=round(est_days, 0))).normalize()
        est_ts_list.append(est_ts)

        # Handling & Transit simulation
        seasonal_mult = 1.0
        if ym == "2017-11":
            seasonal_mult = 1.28   # Black Friday carrier overload
        elif ym in ("2018-02", "2018-03"):
            seasonal_mult = 1.35   # Regional carrier strike / backlog
        elif ym == "2017-12":
            seasonal_mult = 1.14

        handling_days = max(0.3, float(seller_handling_base[s_idx] + rng.gamma(shape=1.4, scale=0.65)))
        inter_state_add = 0.0 if s_state == st else 2.2
        transit_mean = (st_prof[2] + inter_state_add) * seasonal_mult
        transit_days = max(1.0, float(rng.gamma(shape=4.2, scale=transit_mean / 4.2)))

        del_ts = pd.NaT
        if status == "delivered":
            car_ts = app_ts + pd.Timedelta(days=round(handling_days, 2))
            del_ts = car_ts + pd.Timedelta(days=round(transit_days, 2))
            carrier_ts_list.append(car_ts)
            delivered_ts_list.append(del_ts)
            is_late = del_ts > est_ts
            delay_days = (del_ts - est_ts).total_seconds() / 86400.0
        elif status == "shipped":
            car_ts = app_ts + pd.Timedelta(days=round(handling_days, 2))
            carrier_ts_list.append(car_ts)
            delivered_ts_list.append(pd.NaT)
            is_late = False
            delay_days = -3.0
        else:
            carrier_ts_list.append(pd.NaT)
            delivered_ts_list.append(pd.NaT)
            is_late = False
            delay_days = 0.0

        # Emit items
        order_total = 0.0
        for item_no in range(1, n_items + 1):
            p_idx = int(rng.integers(0, n_products))
            base_p = product_base_prices[p_idx]
            price = round(max(15.0, float(base_p * rng.lognormal(mean=0.0, sigma=0.38))), 2)
            # Freight higher for remote states
            freight = round(max(8.5, float(st_prof[2] * 1.45 + rng.normal(7.0, 3.8))), 2)
            order_total += price + freight
            item_rows.append((
                o_id, item_no, product_ids[p_idx], seller_ids[s_idx],
                ship_limit.strftime("%Y-%m-%d %H:%M:%S"), price, freight,
            ))

        # Emit payments (92% single payment, 8% split voucher/card)
        if rng.random() < 0.92:
            p_type = rng.choice(PAYMENT_TYPES, p=PAYMENT_WEIGHTS)
            inst = int(rng.choice([1, 2, 3, 4, 6, 8, 10], p=[0.46, 0.12, 0.11, 0.08, 0.09, 0.06, 0.08])) if p_type == "credit_card" else 1
            payment_rows.append((o_id, 1, p_type, inst, round(order_total, 2)))
        else:
            v_amt = round(order_total * rng.uniform(0.15, 0.45), 2)
            c_amt = round(order_total - v_amt, 2)
            payment_rows.append((o_id, 1, "voucher", 1, v_amt))
            payment_rows.append((o_id, 2, "credit_card", int(rng.integers(1, 6)), c_amt))

        # Emit review score strongly linked to delivery delay & cancellation
        if status in ("canceled", "unavailable"):
            score = int(rng.choice([1, 2, 3], p=[0.74, 0.16, 0.10]))
        elif status != "delivered":
            score = int(rng.choice([1, 2, 3, 4, 5], p=[0.30, 0.15, 0.20, 0.18, 0.17]))
        elif delay_days <= -4:
            score = int(rng.choice([1, 2, 3, 4, 5], p=[0.02, 0.02, 0.06, 0.20, 0.70]))
        elif delay_days <= 0:
            score = int(rng.choice([1, 2, 3, 4, 5], p=[0.04, 0.04, 0.10, 0.24, 0.58]))
        elif delay_days <= 3:
            score = int(rng.choice([1, 2, 3, 4, 5], p=[0.18, 0.14, 0.21, 0.23, 0.24]))
        elif delay_days <= 7:
            score = int(rng.choice([1, 2, 3, 4, 5], p=[0.42, 0.19, 0.18, 0.12, 0.09]))
        elif delay_days <= 14:
            score = int(rng.choice([1, 2, 3, 4, 5], p=[0.62, 0.17, 0.11, 0.06, 0.04]))
        else:
            score = int(rng.choice([1, 2, 3, 4, 5], p=[0.78, 0.12, 0.06, 0.03, 0.01]))

        if score <= 2 and rng.random() < 0.62:
            comment = str(rng.choice(COMMENT_BAD))
            title = "Atraso na entrega"
        elif score >= 4 and rng.random() < 0.35:
            comment = str(rng.choice(COMMENT_GOOD))
            title = "Excelente"
        else:
            comment = None
            title = None

        rev_base = del_ts if pd.notna(del_ts) else p_ts + pd.Timedelta(days=12)
        rev_c = rev_base + pd.Timedelta(days=int(rng.integers(0, 4)))
        rev_a = rev_c + pd.Timedelta(hours=int(rng.integers(4, 72)))
        review_rows.append((
            _make_hex_id("rev", ord_counter),
            o_id, score, title, comment,
            rev_c.strftime("%Y-%m-%d %H:%M:%S"),
            rev_a.strftime("%Y-%m-%d %H:%M:%S"),
        ))

        return bool(is_late), score

    # Pass 1: First order for every unique customer
    first_order_info = []
    for c_idx in base_order_idx:
        p_date = pd.Timestamp(base_dates[c_idx])
        is_late, score = _emit_order(int(c_idx), p_date, is_repeat=False)
        first_order_info.append((int(c_idx), p_date, is_late, score))

    # Pass 2: Repeat orders until we hit n_orders
    # Customers whose first order was ON-TIME & rated >= 4 are ~3.5x more likely to reorder!
    max_date = pd.Timestamp("2018-08-29")
    eligible_idx = []
    eligible_w = []
    for c_idx, p_date, is_late, score in first_order_info:
        if p_date > pd.Timestamp("2018-07-15"):
            continue
        w = 1.0
        if is_late:
            w = 0.28
        elif score >= 4:
            w = 1.55
        if score == 1:
            w *= 0.35
        eligible_idx.append((c_idx, p_date))
        eligible_w.append(w)

    eligible_w = np.array(eligible_w, dtype=float)
    eligible_w /= eligible_w.sum()

    n_repeats_needed = max(0, n_orders - ord_counter)
    chosen = rng.choice(len(eligible_idx), size=n_repeats_needed, replace=True, p=eligible_w)
    for pick in chosen:
        c_idx, first_dt = eligible_idx[int(pick)]
        max_gap = max(14, (max_date - first_dt).days)
        gap_days = int(min(max_gap, rng.integers(10, min(260, max_gap + 1))))
        rep_date = first_dt + pd.Timedelta(days=gap_days)
        if rep_date > max_date:
            rep_date = max_date - pd.Timedelta(days=int(rng.integers(1, 10)))
        _emit_order(c_idx, rep_date, is_repeat=True)

    # Build DataFrames
    df_customers = pd.DataFrame(
        cust_rows,
        columns=["customer_id", "customer_unique_id", "customer_zip_code_prefix", "customer_city", "customer_state"],
    )
    df_orders = pd.DataFrame({
        "order_id": order_ids,
        "customer_id": cust_ids,
        "order_status": order_statuses,
        "order_purchase_timestamp": [t.strftime("%Y-%m-%d %H:%M:%S") for t in purchase_ts_list],
        "order_approved_at": [t.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(t) else "" for t in approved_ts_list],
        "order_delivered_carrier_date": [t.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(t) else "" for t in carrier_ts_list],
        "order_delivered_customer_date": [t.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(t) else "" for t in delivered_ts_list],
        "order_estimated_delivery_date": [t.strftime("%Y-%m-%d %H:%M:%S") for t in est_ts_list],
    })
    df_items = pd.DataFrame(
        item_rows,
        columns=["order_id", "order_item_id", "product_id", "seller_id", "shipping_limit_date", "price", "freight_value"],
    )
    df_payments = pd.DataFrame(
        payment_rows,
        columns=["order_id", "payment_sequential", "payment_type", "payment_installments", "payment_value"],
    )
    df_reviews = pd.DataFrame(
        review_rows,
        columns=[
            "review_id", "order_id", "review_score", "review_comment_title",
            "review_comment_message", "review_creation_date", "review_answer_timestamp",
        ],
    )
    # Inject ~60 duplicate reviews on same orders (mimics real Olist!)
    dup_revs = df_reviews.sample(n=60, random_state=seed).copy()
    dup_revs["review_id"] = [_make_hex_id("duprev", i) for i in range(60)]
    df_reviews = pd.concat([df_reviews, dup_revs], ignore_index=True)

    # Geolocation (intentionally include duplicate zip rows like real Olist)
    geo_rows = []
    seen_zips = set(df_customers["customer_zip_code_prefix"].tolist()[:2500]) | set(df_sellers["seller_zip_code_prefix"].tolist())
    for z in sorted(seen_zips):
        st_idx = int(rng.integers(0, len(STATE_PROFILES)))
        st, _, _, _, lat, lng, cities = STATE_PROFILES[st_idx]
        city = str(rng.choice(cities))
        # Add 1-2 jittered entries for ~25% of zip prefixes
        reps = 2 if rng.random() < 0.25 else 1
        for _ in range(reps):
            geo_rows.append((z, round(lat + rng.normal(0, 0.08), 5), round(lng + rng.normal(0, 0.08), 5), city, st))
    df_geo = pd.DataFrame(
        geo_rows,
        columns=["geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng", "geolocation_city", "geolocation_state"],
    )

    # Save all 9 CSV files
    df_orders.to_csv(RAW_DIR / "olist_orders_dataset.csv", index=False)
    df_items.to_csv(RAW_DIR / "olist_order_items_dataset.csv", index=False)
    df_payments.to_csv(RAW_DIR / "olist_order_payments_dataset.csv", index=False)
    df_reviews.to_csv(RAW_DIR / "olist_order_reviews_dataset.csv", index=False)
    df_customers.to_csv(RAW_DIR / "olist_customers_dataset.csv", index=False)
    df_sellers.to_csv(RAW_DIR / "olist_sellers_dataset.csv", index=False)
    df_products.to_csv(RAW_DIR / "olist_products_dataset.csv", index=False)
    df_geo.to_csv(RAW_DIR / "olist_geolocation_dataset.csv", index=False)
    df_cat.to_csv(RAW_DIR / "product_category_name_translation.csv", index=False)

    (RAW_DIR / "DATA_SOURCE.txt").write_text(
        "SYNTHETIC_DEMO\n"
        "Generated by scripts/01_generate_sample_data.py mirroring the exact 9-table Kaggle Olist schema.\n"
        "To use real data, download the 9 CSVs from https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce\n"
        "into data/raw/ and delete this DATA_SOURCE.txt file, then run: python run_all.py\n",
        encoding="utf-8",
    )

    print(f"[DONE] Saved 9 synthetic CSV files to {RAW_DIR}")
    print(f"       Orders: {len(df_orders):,} | Unique Customers: {df_customers['customer_unique_id'].nunique():,} | Sellers: {len(df_sellers):,}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--orders", type=int, default=24000, help="Number of synthetic orders to generate")
    parser.add_argument("--force", action="store_true", help="Overwrite existing files")
    args = parser.parse_args()
    generate(n_orders=args.orders, force=args.force)
