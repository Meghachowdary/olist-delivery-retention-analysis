"""
03_eda_and_visuals.py
---------------------
Generates 8 publication-quality executive charts using pure matplotlib
(no seaborn dependency required) and saves them to reports/figures/.
Every chart displays a clear badge noting whether metrics come from
SYNTHETIC_DEMO or REAL_OLIST_KAGGLE.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MPL_DIR = ROOT / ".mpl_cache"
MPL_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(MPL_DIR))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
import pandas as pd

PROC_DIR = ROOT / "data" / "processed"
FIG_DIR = ROOT / "reports" / "figures"

# Executive palette matching powerbi/olist_theme.json
NAVY = "#0F4C81"
CORAL = "#E05263"
AMBER = "#F4A261"
TEAL = "#2A9D8F"
SLATE = "#457B9D"
PURPLE = "#6D597A"
MUTED = "#8D99AE"
BG = "#F7F9FC"
DARK = "#1B263B"

plt.rcParams.update({
    "figure.facecolor": "white",
    "axes.facecolor": "#FAFBFD",
    "axes.edgecolor": "#D5DCE6",
    "axes.labelcolor": DARK,
    "axes.titlecolor": DARK,
    "xtick.color": "#4A5568",
    "ytick.color": "#4A5568",
    "grid.color": "#E6ECF2",
    "grid.linewidth": 0.8,
    "font.family": "DejaVu Sans",
    "font.size": 10,
})


def add_source_footer(fig: plt.Figure, source_tag: str) -> None:
    label = (
        "Source: SYNTHETIC DEMO dataset (Olist 9-table schema) — swap in Kaggle Olist CSVs & re-run python run_all.py for real metrics"
        if source_tag == "SYNTHETIC_DEMO"
        else "Source: Brazilian E-Commerce Public Dataset by Olist (Kaggle)"
    )
    fig.text(0.015, 0.01, label, fontsize=8, color="#6B7280", style="italic")


def save_fig(fig: plt.Figure, filename: str, source_tag: str) -> None:
    add_source_footer(fig, source_tag)
    fig.tight_layout(rect=[0, 0.03, 1, 0.96])
    fig.savefig(FIG_DIR / filename, dpi=150)
    plt.close(fig)


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    summary = json.loads((PROC_DIR / "summary_metrics.json").read_text(encoding="utf-8"))
    source_tag = summary["data_source"]

    monthly = pd.read_csv(PROC_DIR / "monthly_trend.csv")
    states = pd.read_csv(PROC_DIR / "state_delays.csv")
    cities = pd.read_csv(PROC_DIR / "city_delays.csv")
    delay_rat = pd.read_csv(PROC_DIR / "delay_vs_ratings.csv")
    sellers = pd.read_csv(PROC_DIR / "seller_performance.csv")
    rfm = pd.read_csv(PROC_DIR / "customer_rfm.csv")
    first_exp = pd.read_csv(PROC_DIR / "first_order_repeat_impact.csv")
    cohort = pd.read_csv(PROC_DIR / "monthly_cohort_retention.csv")
    cats = pd.read_csv(PROC_DIR / "category_risk.csv")

    # ---- Chart 1: Monthly GMV vs Late Delivery Rate ----
    fig, ax1 = plt.subplots(figsize=(11.5, 5.4))
    x = np.arange(len(monthly))
    bars = ax1.bar(x, monthly["total_gmv"] / 1000.0, color="#BFD7EA", edgecolor=NAVY, linewidth=0.5, label="Total GMV (BRL '000)")
    ax1.bar(x, monthly["revenue_at_risk"] / 1000.0, color=CORAL, alpha=0.82, label="Revenue at Risk (Late + Cancelled)")
    ax1.set_ylabel("Revenue (BRL Thousands)", fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(monthly["order_month"], rotation=45, ha="right", fontsize=8.5)
    ax1.grid(axis="y", linestyle="--", alpha=0.7)
    ax1.set_axisbelow(True)

    ax2 = ax1.twinx()
    ax2.plot(x, monthly["late_rate_pct"], color=NAVY, linewidth=2.4, marker="o", markersize=5, label="Late Delivery Rate (%)")
    ax2.axhline(summary["late_delivery_rate_pct"], color=AMBER, linestyle="--", linewidth=1.4, label=f"Overall Avg ({summary['late_delivery_rate_pct']}%)")
    ax2.set_ylabel("Late Delivery Rate (%)", color=NAVY, fontweight="bold")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True, facecolor="white", fontsize=8.8)
    fig.suptitle("Monthly GMV, Revenue at Risk & Late Delivery Rate Trend", fontsize=13.5, fontweight="bold", color=DARK)
    save_fig(fig, "01_monthly_gmv_and_late_rate.png", source_tag)

    # ---- Chart 2: State & City Delivery Delay Hotspots ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.8))
    st_plot = states.sort_values("late_rate_pct", ascending=True)
    st_colors = [CORAL if v >= 30 else (AMBER if v >= 18 else (SLATE if v >= 10 else TEAL)) for v in st_plot["late_rate_pct"]]
    ax1.barh(st_plot["customer_state"], st_plot["late_rate_pct"], color=st_colors, height=0.72)
    ax1.axvline(summary["late_delivery_rate_pct"], color=DARK, linestyle="--", linewidth=1.3, label=f"Natl Avg ({summary['late_delivery_rate_pct']}%)")
    for i, (_, r) in enumerate(st_plot.iterrows()):
        ax1.text(r["late_rate_pct"] + 0.6, i, f"{r['late_rate_pct']:.1f}%", va="center", fontsize=8, color=DARK)
    ax1.set_title("Late Delivery Rate by State", fontweight="bold", pad=10)
    ax1.set_xlabel("Late Delivery Rate (%)")
    ax1.set_xlim(0, max(st_plot["late_rate_pct"]) * 1.18)
    ax1.legend(loc="lower right", fontsize=8.5)
    ax1.grid(axis="x", linestyle="--", alpha=0.6)

    top_cities = cities.head(12).copy()
    top_cities["label"] = top_cities["customer_city"].str.title() + " (" + top_cities["customer_state"] + ")"
    top_cities = top_cities.sort_values("late_rate_pct", ascending=True)
    ax2.barh(top_cities["label"], top_cities["late_rate_pct"], color=CORAL, alpha=0.88, height=0.7)
    for i, (_, r) in enumerate(top_cities.iterrows()):
        ax2.text(r["late_rate_pct"] + 0.6, i, f"{r['late_rate_pct']:.1f}% (n={int(r['delivered_orders'])})", va="center", fontsize=7.8, color=DARK)
    ax2.set_title("Top 12 Highest-Delay Cities (min 30 orders)", fontweight="bold", pad=10)
    ax2.set_xlabel("Late Delivery Rate (%)")
    ax2.set_xlim(0, max(top_cities["late_rate_pct"]) * 1.28)
    ax2.grid(axis="x", linestyle="--", alpha=0.6)

    fig.suptitle("Geographic Delivery Delay Hotspots: States & Priority Cities", fontsize=13.5, fontweight="bold", color=DARK)
    save_fig(fig, "02_state_and_city_delays.png", source_tag)

    # ---- Chart 3: Delay Buckets vs Customer Ratings ----
    fig, ax1 = plt.subplots(figsize=(11, 5.2))
    xb = np.arange(len(delay_rat))
    bar_colors = [TEAL, "#52B788", "#95D5B2", AMBER, "#F28482", CORAL, "#9B2226"]
    b1 = ax1.bar(xb, delay_rat["avg_review_score"], color=bar_colors[:len(xb)], width=0.6, label="Avg Review Score (1-5)")
    for xi, (rect, val) in enumerate(zip(b1, delay_rat["avg_review_score"])):
        pct_y_equiv = (delay_rat["pct_1_star"].iloc[xi] / 100.0) * 5.6
        # Avoid collision when the 1-star line crosses right near the top of the bar
        if abs(pct_y_equiv - val) < 0.55:
            ax1.text(rect.get_x() + rect.get_width() / 2, val - 0.25, f"{val:.2f}", ha="center", va="top", fontsize=9, fontweight="bold", color="white")
        else:
            ax1.text(rect.get_x() + rect.get_width() / 2, val + 0.08, f"{val:.2f}", ha="center", va="bottom", fontsize=9, fontweight="bold", color=DARK)
    ax1.set_ylim(0, 5.6)
    ax1.set_ylabel("Average Review Score (1 to 5 Stars)", fontweight="bold")
    ax1.set_xticks(xb)
    ax1.set_xticklabels(delay_rat["delivery_bucket"], rotation=22, ha="right", fontsize=8.8)
    ax1.grid(axis="y", linestyle="--", alpha=0.6)
    ax1.set_axisbelow(True)

    ax2 = ax1.twinx()
    ax2.plot(xb, delay_rat["pct_1_star"], color=DARK, marker="D", linewidth=2.2, label="% 1-Star Reviews")
    for xi, yv in zip(xb, delay_rat["pct_1_star"]):
        ax2.text(xi, yv + 3.0, f"{yv:.0f}%", ha="center", fontsize=8, fontweight="bold", color=DARK,
                 bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.75))
    ax2.set_ylim(0, 100)
    ax2.set_ylabel("% of Orders Rated 1 Star", fontweight="bold")
    ax2.yaxis.set_major_formatter(mtick.PercentFormatter(decimals=0))

    l1, lb1 = ax1.get_legend_handles_labels()
    l2, lb2 = ax2.get_legend_handles_labels()
    ax1.legend(l1 + l2, lb1 + lb2, loc="upper right", facecolor="white", fontsize=9)
    fig.suptitle(f"Late Deliveries Slash Ratings by {abs(summary['rating_drop_late']):.2f} Stars & Spike 1-Star Reviews", fontsize=13.5, fontweight="bold", color=DARK)
    save_fig(fig, "03_delay_impact_on_ratings.png", source_tag)

    # ---- Chart 4: Seller Handling vs Carrier Transit Quadrant ----
    fig, ax = plt.subplots(figsize=(10.5, 5.8))
    driver_palette = {
        "Seller Dispatch Bottleneck": CORAL,
        "Carrier Transit Bottleneck": AMBER,
        "Both Seller & Carrier": PURPLE,
        "SLA Too Tight / Normal": TEAL,
    }
    med_h = sellers["avg_seller_handling_days"].median()
    med_t = sellers["avg_carrier_transit_days"].median()
    ax.axvline(med_h, color=MUTED, linestyle="--", linewidth=1.2)
    ax.axhline(med_t, color=MUTED, linestyle="--", linewidth=1.2)

    for driver, grp in sellers.groupby("primary_delay_driver"):
        ax.scatter(
            grp["avg_seller_handling_days"],
            grp["avg_carrier_transit_days"],
            s=np.clip(grp["late_orders"] * 6.5, 35, 420),
            color=driver_palette.get(driver, SLATE),
            alpha=0.78,
            edgecolors="white",
            linewidth=0.7,
            label=f"{driver} ({len(grp)})",
        )
    ax.set_xlabel("Avg Seller Handling Days (Approval -> Carrier Handoff)", fontweight="bold")
    ax.set_ylabel("Avg Carrier Transit Days (Handoff -> Delivery)", fontweight="bold")
    ax.legend(title="Primary Delay Driver (size = late orders)", loc="upper right", fontsize=8.5, frameon=True, facecolor="white")
    ax.grid(True, linestyle="--", alpha=0.55)
    fig.suptitle("Seller Root-Cause Matrix: Dispatch Handling vs. Carrier Transit", fontsize=13.5, fontweight="bold", color=DARK)
    save_fig(fig, "04_seller_vs_carrier_root_cause.png", source_tag)

    # ---- Chart 5: Order Frequency & First-Order Impact on Repeat Rate ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5.0))
    freq_bucket = rfm["frequency"].apply(lambda f: "1 Order" if f == 1 else ("2 Orders" if f == 2 else ("3 Orders" if f == 3 else "4+ Orders")))
    fc = freq_bucket.value_counts().reindex(["1 Order", "2 Orders", "3 Orders", "4+ Orders"], fill_value=0)
    fp = 100.0 * fc / fc.sum()
    b_freq = ax1.bar(fc.index, fp.values, color=[SLATE, TEAL, NAVY, PURPLE], width=0.55)
    for rect, cnt, pct in zip(b_freq, fc.values, fp.values):
        ax1.text(rect.get_x() + rect.get_width() / 2, pct + 1.5, f"{pct:.1f}%\n({cnt:,})", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax1.set_ylim(0, max(fp.values) * 1.2)
    ax1.set_ylabel("% of Unique Customers")
    ax1.set_title("Customer Order Frequency Distribution", fontweight="bold", pad=10)
    ax1.grid(axis="y", linestyle="--", alpha=0.6)

    b_rep = ax2.bar(first_exp["first_exp"], first_exp["repeat_rate_pct"], color=[CORAL, TEAL], width=0.5)
    for rect, (_, r) in zip(b_rep, first_exp.iterrows()):
        ax2.text(
            rect.get_x() + rect.get_width() / 2,
            r["repeat_rate_pct"] + 0.35,
            f"{r['repeat_rate_pct']:.2f}%\n(Avg ★ {r['avg_first_rating']:.2f})",
            ha="center", va="bottom", fontsize=9, fontweight="bold",
        )
    ax2.set_ylim(0, max(first_exp["repeat_rate_pct"]) * 1.32)
    ax2.set_ylabel("Repeat Purchase Rate (%)")
    ax2.set_title("Repeat Rate by First-Order Delivery Experience", fontweight="bold", pad=10)
    ax2.grid(axis="y", linestyle="--", alpha=0.6)

    fig.suptitle(f"Repeat Purchase Analysis (Overall Repeat Rate: {summary['repeat_customer_rate_pct']}% via customer_unique_id)", fontsize=13.2, fontweight="bold", color=DARK)
    save_fig(fig, "05_repeat_rate_and_first_order_impact.png", source_tag)

    # ---- Chart 6: Cohort Retention Heatmap ----
    fig, ax = plt.subplots(figsize=(11.5, 6.2))
    month_cols = [c for c in cohort.columns if c not in ("cohort_month", "cohort_size")]
    data_mat = cohort[month_cols].values.astype(float)
    # Exclude M0=100% from color scaling so repeat months M1..M11 pop visually!
    display_mat = data_mat.copy()
    vmax = max(1.5, float(np.nanpercentile(data_mat[:, 1:], 98))) if data_mat.shape[1] > 1 else 10.0
    im = ax.imshow(display_mat, aspect="auto", cmap="YlGnBu", vmin=0, vmax=vmax)
    ax.set_xticks(np.arange(len(month_cols)))
    ax.set_xticklabels([f"M+{c}" for c in month_cols], fontsize=8.8)
    ax.set_yticks(np.arange(len(cohort)))
    ax.set_yticklabels([f"{r['cohort_month']} (n={int(r['cohort_size']):,})" for _, r in cohort.iterrows()], fontsize=8.2)
    for i in range(display_mat.shape[0]):
        for j in range(display_mat.shape[1]):
            val = display_mat[i, j]
            if np.isnan(val) or val == 0:
                continue
            txt_color = "white" if (j == 0 or val > vmax * 0.58) else DARK
            ax.text(j, i, f"{val:.1f}%", ha="center", va="center", fontsize=6.9, color=txt_color)
    cbar = fig.colorbar(im, ax=ax, fraction=0.028, pad=0.02)
    cbar.set_label("Retention % (scaled to M+1..M+11)")
    ax.set_xlabel("Months Since First Delivered Order")
    fig.suptitle("Monthly Customer Cohort Retention Matrix (% Returning)", fontsize=13.5, fontweight="bold", color=DARK)
    save_fig(fig, "06_cohort_retention_heatmap.png", source_tag)

    # ---- Chart 7: RFM Customer Segments & Churn Risk ----
    seg_summary = (
        rfm.groupby("customer_segment", as_index=False)
        .agg(
            customers=("customer_unique_id", "count"),
            revenue=("monetary", "sum"),
            pct_late=("late_order_count", lambda s: 100.0 * (s >= 1).mean()),
        )
        .sort_values("revenue", ascending=True)
    )
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.8, 5.2))
    seg_colors = [
        CORAL if "Churn" in s else (AMBER if "At Risk" in s else (TEAL if "Champ" in s else SLATE))
        for s in seg_summary["customer_segment"]
    ]
    ax1.barh(seg_summary["customer_segment"], seg_summary["revenue"] / 1000.0, color=seg_colors, height=0.65)
    for i, (_, r) in enumerate(seg_summary.iterrows()):
        ax1.text(r["revenue"] / 1000.0 + 12, i, f"BRL {r['revenue']/1000:,.0f}k ({int(r['customers']):,})", va="center", fontsize=8)
    ax1.set_xlim(0, max(seg_summary["revenue"] / 1000.0) * 1.32)
    ax1.set_xlabel("Segment Historical Revenue (BRL Thousands)")
    ax1.set_title("Historical Revenue & Headcount by Segment", fontweight="bold", pad=10)
    ax1.grid(axis="x", linestyle="--", alpha=0.6)

    ax2.barh(seg_summary["customer_segment"], seg_summary["pct_late"], color=seg_colors, height=0.65)
    for i, (_, r) in enumerate(seg_summary.iterrows()):
        ax2.text(r["pct_late"] + 1.0, i, f"{r['pct_late']:.1f}%", va="center", fontsize=8.5, fontweight="bold")
    ax2.set_xlim(0, 115)
    ax2.set_xlabel("% of Customers Hit by >=1 Late Delivery")
    ax2.set_title("Late-Delivery Exposure by Customer Segment", fontweight="bold", pad=10)
    ax2.grid(axis="x", linestyle="--", alpha=0.6)

    fig.suptitle("RFM & Delivery-Experience Churn Risk Segmentation", fontsize=13.5, fontweight="bold", color=DARK)
    save_fig(fig, "07_rfm_segments_and_churn_risk.png", source_tag)

    # ---- Chart 8: Revenue at Risk by Category & Total Exposure ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.4))
    top_cats = cats.head(10).sort_values("revenue_at_risk", ascending=True)
    ax1.barh(top_cats["product_category"].str.replace("_", " ").str.title(), top_cats["revenue_at_risk"] / 1000.0, color=CORAL, alpha=0.88, height=0.68)
    for i, (_, r) in enumerate(top_cats.iterrows()):
        ax1.text(r["revenue_at_risk"] / 1000.0 + 1.2, i, f"BRL {r['revenue_at_risk']/1000:,.1f}k ({r['late_rate_pct']:.1f}% late)", va="center", fontsize=7.8)
    ax1.set_xlim(0, max(top_cats["revenue_at_risk"] / 1000.0) * 1.38)
    ax1.set_xlabel("Revenue at Risk (BRL Thousands)")
    ax1.set_title("Top 10 Categories by Revenue at Risk", fontweight="bold", pad=10)
    ax1.grid(axis="x", linestyle="--", alpha=0.6)

    risk_labels = ["Delayed\nDelivered\nRevenue", "Cancelled /\nUnavailable\nRevenue", "Est. Future\nChurn Loss\n(Lost Repeats)", "Total Exposure\n(Direct + Churn)"]
    vals = [
        summary["delayed_order_revenue"] / 1000.0,
        summary["cancelled_order_revenue"] / 1000.0,
        summary["est_future_churn_revenue_loss"] / 1000.0,
        (summary["delayed_order_revenue"] + summary["cancelled_order_revenue"] + summary["est_future_churn_revenue_loss"]) / 1000.0,
    ]
    r_colors = [AMBER, CORAL, PURPLE, NAVY]
    rb = ax2.bar(risk_labels, vals, color=r_colors, width=0.58)
    for rect, v in zip(rb, vals):
        ax2.text(rect.get_x() + rect.get_width() / 2, v + max(vals) * 0.02, f"BRL {v:,.1f}k", ha="center", va="bottom", fontsize=9, fontweight="bold")
    ax2.set_ylim(0, max(vals) * 1.18)
    ax2.set_ylabel("BRL Thousands")
    ax2.set_title("Direct & Projected Revenue at Risk Breakdown", fontweight="bold", pad=10)
    ax2.grid(axis="y", linestyle="--", alpha=0.6)

    fig.suptitle(f"Revenue at Risk Summary: {summary['gmv_at_risk_pct']}% of Total GMV Directly Impacted", fontsize=13.5, fontweight="bold", color=DARK)
    save_fig(fig, "08_revenue_at_risk_breakdown.png", source_tag)

    print(f"[DONE] Generated 8 charts in {FIG_DIR}")


if __name__ == "__main__":
    main()
