"""
05_build_dashboard_html.py
--------------------------
Generates a self-contained, interactive 4-page HTML Management Dashboard
mirroring the Power BI Desktop blueprint (Executive Overview, Geographic
Hotspots, Seller & Lane Root Cause, Customer Retention & Churn Risk).
Works completely offline in any browser with zero external CDN dependencies!

Output: reports/olist_management_dashboard.html
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROC_DIR = ROOT / "data" / "processed"
OUT_HTML = ROOT / "reports" / "olist_management_dashboard.html"


def main() -> None:
    summary = json.loads((PROC_DIR / "summary_metrics.json").read_text(encoding="utf-8"))
    monthly = pd.read_csv(PROC_DIR / "monthly_trend.csv").fillna(0)
    states = pd.read_csv(PROC_DIR / "state_delays.csv").fillna(0)
    cities = pd.read_csv(PROC_DIR / "city_delays.csv").head(25).fillna(0)
    delay_rat = pd.read_csv(PROC_DIR / "delay_vs_ratings.csv").fillna(0)
    sellers = pd.read_csv(PROC_DIR / "seller_performance.csv").head(30).fillna(0)
    lanes = pd.read_csv(PROC_DIR / "shipping_lanes.csv").head(15).fillna(0)
    cats = pd.read_csv(PROC_DIR / "category_risk.csv").head(10).fillna(0)
    rfm = pd.read_csv(PROC_DIR / "customer_rfm.csv")
    first_exp = pd.read_csv(PROC_DIR / "first_order_repeat_impact.csv").fillna(0)
    campaign = pd.read_csv(PROC_DIR / "priority_retention_list.csv").head(50).fillna("")

    seg_agg = (
        rfm.groupby("customer_segment", as_index=False)
        .agg(
            customers=("customer_unique_id", "count"),
            revenue=("monetary", "sum"),
            pct_late=("late_order_count", lambda s: round(100.0 * (s >= 1).mean(), 1)),
            avg_review=("avg_review_score", lambda s: round(s.mean(), 2)),
        )
        .sort_values("revenue", ascending=False)
    )
    seg_agg["revenue"] = seg_agg["revenue"].round(2)

    sellers_short = sellers.copy()
    sellers_short["seller_short"] = sellers_short["seller_id"].str[:10]
    campaign_short = campaign.copy()
    campaign_short["cust_short"] = campaign_short["customer_unique_id"].str[:12]

    payload = {
        "summary": summary,
        "monthly": monthly.to_dict(orient="records"),
        "states": states.to_dict(orient="records"),
        "cities": cities.to_dict(orient="records"),
        "delay_ratings": delay_rat.to_dict(orient="records"),
        "sellers": sellers_short[["seller_short", "seller_state", "delivered_orders", "late_orders", "late_rate_pct", "avg_seller_handling_days", "pct_missed_ship_limit", "avg_carrier_transit_days", "avg_review_score", "late_gmv", "primary_delay_driver"]].to_dict(orient="records"),
        "lanes": lanes.to_dict(orient="records"),
        "categories": cats.to_dict(orient="records"),
        "segments": seg_agg.to_dict(orient="records"),
        "first_exp": first_exp.to_dict(orient="records"),
        "campaign": campaign_short[["cust_short", "customer_state", "customer_city", "customer_segment", "priority", "recency_days", "frequency", "monetary", "late_order_count", "avg_review_score", "recommended_action"]].to_dict(orient="records"),
    }

    source_banner = (
        'SYNTHETIC DEMO DATA (Olist 9-table schema) &mdash; Drop real Kaggle Olist CSVs in <code>data/raw/</code> and re-run <code>python run_all.py</code>'
        if summary["data_source"] == "SYNTHETIC_DEMO"
        else 'REAL OLIST KAGGLE DATASET &mdash; Brazilian E-Commerce Public Dataset'
    )

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Olist Delivery Performance & Customer Retention Dashboard</title>
<style>
  :root {{
    --navy: #0F4C81;
    --coral: #E05263;
    --amber: #F4A261;
    --teal: #2A9D8F;
    --slate: #457B9D;
    --purple: #6D597A;
    --bg: #F4F7FB;
    --card: #FFFFFF;
    --ink: #1B263B;
    --muted: #64748B;
    --line: #E2E8F0;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
    background: var(--bg); color: var(--ink);
  }}
  header {{
    background: linear-gradient(120deg, #0B355B, var(--navy) 65%, #1D6FA5);
    color: #fff; padding: 18px 28px; display: flex; justify-content: space-between;
    align-items: center; flex-wrap: wrap; gap: 12px;
  }}
  header h1 {{ margin: 0; font-size: 20px; font-weight: 700; letter-spacing: -0.2px; }}
  header p {{ margin: 4px 0 0; font-size: 12px; opacity: 0.88; }}
  .badge {{
    background: rgba(244, 162, 97, 0.22); border: 1px solid var(--amber);
    color: #FFE8CC; padding: 5px 10px; border-radius: 999px; font-size: 11px; font-weight: 600;
  }}
  nav {{
    background: #fff; border-bottom: 1px solid var(--line);
    padding: 0 28px; display: flex; gap: 6px; overflow-x: auto;
  }}
  .tab {{
    border: none; background: transparent; padding: 13px 16px; cursor: pointer;
    font-size: 13px; font-weight: 600; color: var(--muted); border-bottom: 3px solid transparent;
    transition: 0.15s;
  }}
  .tab:hover {{ color: var(--navy); }}
  .tab.active {{ color: var(--navy); border-bottom-color: var(--navy); }}
  main {{ max-width: 1340px; margin: 20px auto; padding: 0 22px 40px; }}
  .page {{ display: none; }}
  .page.active {{ display: block; }}
  .kpis {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
    gap: 14px; margin-bottom: 18px;
  }}
  .kpi {{
    background: var(--card); border: 1px solid var(--line); border-radius: 10px;
    padding: 15px 16px; box-shadow: 0 2px 6px rgba(15, 76, 129, 0.04);
    border-top: 4px solid var(--navy);
  }}
  .kpi.danger {{ border-top-color: var(--coral); }}
  .kpi.warn {{ border-top-color: var(--amber); }}
  .kpi.good {{ border-top-color: var(--teal); }}
  .kpi .lbl {{ font-size: 11.5px; color: var(--muted); font-weight: 600; text-transform: uppercase; letter-spacing: 0.4px; }}
  .kpi .val {{ font-size: 24px; font-weight: 700; margin: 6px 0 3px; color: var(--ink); }}
  .kpi .sub {{ font-size: 11.5px; color: var(--muted); }}
  .grid-2 {{ display: grid; grid-template-columns: 1.25fr 1fr; gap: 16px; margin-bottom: 16px; }}
  .grid-eq {{ display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px; }}
  @media (max-width: 960px) {{ .grid-2, .grid-eq {{ grid-template-columns: 1fr; }} }}
  .card {{
    background: var(--card); border: 1px solid var(--line); border-radius: 10px;
    padding: 16px 18px; box-shadow: 0 2px 6px rgba(15, 76, 129, 0.04); margin-bottom: 16px;
  }}
  .card h3 {{ margin: 0 0 12px; font-size: 14px; color: var(--ink); display: flex; justify-content: space-between; align-items: center; }}
  .card h3 span {{ font-size: 11px; color: var(--muted); font-weight: 500; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
  th {{
    background: #F1F5F9; text-align: left; padding: 8px 9px; font-weight: 600;
    border-bottom: 2px solid var(--line); color: #334155; cursor: pointer; user-select: none;
  }}
  td {{ padding: 7px 9px; border-bottom: 1px solid #EEF2F6; }}
  tr:hover td {{ background: #F8FAFC; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .pill {{
    display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 10.5px; font-weight: 600;
  }}
  .pill.crit {{ background: #FCE8EA; color: #9B2226; }}
  .pill.mod {{ background: #FFF3CD; color: #9A5B13; }}
  .pill.low {{ background: #E4F5EE; color: #1B6B4F; }}
  .pill.info {{ background: #E6F0F8; color: var(--navy); }}
  .bar-wrap {{ display: flex; align-items: center; gap: 8px; margin-bottom: 8px; font-size: 12px; }}
  .bar-lbl {{ width: 155px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .bar-track {{ flex: 1; height: 15px; background: #EDF2F7; border-radius: 4px; overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 4px; }}
  .bar-val {{ width: 105px; text-align: right; font-variant-numeric: tabular-nums; font-size: 11.5px; font-weight: 600; }}
  .search-row {{ display: flex; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }}
  input[type="search"], select {{
    padding: 6px 10px; border: 1px solid var(--line); border-radius: 6px; font-size: 12px;
  }}
  .table-scroll {{ max-height: 360px; overflow: auto; }}
  svg text {{ font-family: "Segoe UI", sans-serif; }}
</style>
</head>
<body>
<header>
  <div>
    <h1>E-Commerce Delivery Performance &amp; Customer Retention Dashboard</h1>
    <p>Olist Marketplace Analytics &bull; Period: {summary['date_range_start']} to {summary['date_range_end']} &bull; Interactive Management Preview (Power BI Blueprint)</p>
  </div>
  <div class="badge">{source_banner}</div>
</header>
<nav>
  <button class="tab active" onclick="showTab('p1', this)">1. Executive Overview</button>
  <button class="tab" onclick="showTab('p2', this)">2. Geographic Hotspots</button>
  <button class="tab" onclick="showTab('p3', this)">3. Seller &amp; Lane Root Cause</button>
  <button class="tab" onclick="showTab('p4', this)">4. Retention &amp; Churn Risk</button>
</nav>

<main>
  <!-- PAGE 1 -->
  <section id="p1" class="page active">
    <div class="kpis" id="kpi-p1"></div>
    <div class="grid-2">
      <div class="card">
        <h3>Monthly GMV vs. Late Delivery Rate <span>Bars = GMV (BRL '000) | Red = At Risk | Line = Late %</span></h3>
        <div id="chart-monthly"></div>
      </div>
      <div class="card">
        <h3>Delivery Delay Impact on Review Scores <span>Avg Stars &amp; % 1-Star Spike</span></h3>
        <div id="chart-delay-rating"></div>
      </div>
    </div>
    <div class="card">
      <h3>Top 10 Product Categories by Revenue at Risk <span>Delayed + Cancelled Order GMV</span></h3>
      <div id="chart-categories"></div>
    </div>
  </section>

  <!-- PAGE 2 -->
  <section id="p2" class="page">
    <div class="kpis" id="kpi-p2"></div>
    <div class="grid-eq">
      <div class="card">
        <h3>Late Delivery Rate by State <span>vs National Average ({summary['late_delivery_rate_pct']}%)</span></h3>
        <div id="chart-states"></div>
      </div>
      <div class="card">
        <h3>Top Delay Cities (min 30 delivered orders) <span>Search or filter by state</span></h3>
        <div class="search-row">
          <input type="search" id="city-search" placeholder="Search city..." oninput="renderCities()" />
          <select id="city-state" onchange="renderCities()"><option value="">All States</option></select>
        </div>
        <div class="table-scroll"><table id="tbl-cities"></table></div>
      </div>
    </div>
  </section>

  <!-- PAGE 3 -->
  <section id="p3" class="page">
    <div class="kpis" id="kpi-p3"></div>
    <div class="grid-eq">
      <div class="card">
        <h3>Top 15 High-Risk Shipping Lanes <span>Seller State &rarr; Customer State</span></h3>
        <div class="table-scroll"><table id="tbl-lanes"></table></div>
      </div>
      <div class="card">
        <h3>Root-Cause Breakdown (Top Risk Sellers) <span>Handling vs Transit Bottlenecks</span></h3>
        <div id="chart-sellers"></div>
      </div>
    </div>
    <div class="card">
      <h3>Actionable Seller Delay Scorecard (Top 30) <span>Filter by primary delay driver</span></h3>
      <div class="search-row">
        <select id="driver-filter" onchange="renderSellers()">
          <option value="">All Drivers</option>
          <option value="Seller Dispatch Bottleneck">Seller Dispatch Bottleneck</option>
          <option value="Carrier Transit Bottleneck">Carrier Transit Bottleneck</option>
          <option value="Both Seller & Carrier">Both Seller &amp; Carrier</option>
          <option value="SLA Too Tight / Normal">SLA Too Tight / Normal</option>
        </select>
      </div>
      <div class="table-scroll"><table id="tbl-sellers"></table></div>
    </div>
  </section>

  <!-- PAGE 4 -->
  <section id="p4" class="page">
    <div class="kpis" id="kpi-p4"></div>
    <div class="grid-eq">
      <div class="card">
        <h3>First-Order Delivery Experience &rarr; Repeat Rate <span>Customer Unique ID</span></h3>
        <div id="chart-first-exp"></div>
      </div>
      <div class="card">
        <h3>RFM Customer Segments &amp; Late Exposure <span>Historical Revenue (BRL '000)</span></h3>
        <div id="chart-segments"></div>
      </div>
    </div>
    <div class="card">
      <h3>Priority Retention Campaign List (Top 50) <span>P1 Immediate &amp; Service Recovery Targets</span></h3>
      <div class="search-row">
        <select id="prio-filter" onchange="renderCampaign()">
          <option value="">All Priorities</option>
          <option value="P1 - Immediate">P1 - Immediate</option>
          <option value="P2 - Standard">P2 - Standard</option>
        </select>
        <input type="search" id="camp-search" placeholder="Search city / state..." oninput="renderCampaign()" />
      </div>
      <div class="table-scroll"><table id="tbl-campaign"></table></div>
    </div>
  </section>
</main>

<script>
const D = {json.dumps(payload)};
const S = D.summary;
const fmtMoney = v => 'BRL ' + Number(v).toLocaleString('en-US', {{maximumFractionDigits: 0}});
const fmtNum = v => Number(v).toLocaleString('en-US');

function showTab(id, btn) {{
  document.querySelectorAll('.page').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  document.getElementById(id).classList.add('active');
  btn.classList.add('active');
}}

function kpiCard(cls, lbl, val, sub) {{
  return `<div class="kpi ${{cls}}"><div class="lbl">${{lbl}}</div><div class="val">${{val}}</div><div class="sub">${{sub}}</div></div>`;
}}

function renderKPIs() {{
  document.getElementById('kpi-p1').innerHTML =
    kpiCard('', 'Total GMV', fmtMoney(S.total_gmv), `${{fmtNum(S.total_orders)}} orders | AOV ${{fmtMoney(S.avg_order_value)}}`) +
    kpiCard('danger', 'Late Delivery Rate', S.late_delivery_rate_pct + '%', `${{fmtNum(S.late_orders)}} late of ${{fmtNum(S.delivered_orders)}} delivered`) +
    kpiCard('warn', 'Direct Revenue at Risk', fmtMoney(S.total_revenue_at_risk), `${{S.gmv_at_risk_pct}}% of total GMV (Late + Cancelled)`) +
    kpiCard('danger', 'Rating Drop (Late)', S.rating_drop_late + ' ★', `On-Time ${{S.avg_review_ontime}} vs Late ${{S.avg_review_late}}`) +
    kpiCard('good', 'Repeat Customer Rate', S.repeat_customer_rate_pct + '%', `${{fmtNum(S.repeat_customers)}} of ${{fmtNum(S.unique_delivered_customers)}} unique buyers`);

  document.getElementById('kpi-p2').innerHTML =
    kpiCard('danger', 'Highest-Delay State', S.worst_state + ' (' + S.worst_state_late_pct + '%)', `Best: ${{S.best_state}} (${{S.best_state_late_pct}}%)`) +
    kpiCard('danger', 'Highest-Delay City', S.worst_city, `Late Rate: ${{S.worst_city_late_pct}}% (min 30 orders)`) +
    kpiCard('warn', 'Avg Actual vs Est Days', `${{S.avg_actual_delivery_days}}d / ${{S.avg_estimated_delivery_days}}d`, `Avg late severity: +${{S.avg_days_late_when_delayed}}d`) +
    kpiCard('', 'Avg Carrier Transit', S.avg_carrier_transit_days + ' days', 'Carrier handoff to customer delivery');

  document.getElementById('kpi-p3').innerHTML =
    kpiCard('', 'Sellers Analyzed', S.sellers_analyzed, 'Minimum 15 delivered orders') +
    kpiCard('danger', 'Dispatch Bottlenecks', S.sellers_dispatch_bottleneck, 'Chronic late handoff sellers') +
    kpiCard('warn', 'Avg Seller Handling', S.avg_seller_handling_days + ' days', 'Order approval to carrier handoff') +
    kpiCard('warn', 'Avg Carrier Transit', S.avg_carrier_transit_days + ' days', 'Primary driver for North/NE delays');

  document.getElementById('kpi-p4').innerHTML =
    kpiCard('', 'Unique Customers', fmtNum(S.unique_delivered_customers), 'Distinct customer_unique_id') +
    kpiCard('good', 'Repeat (1st On-Time)', S.repeat_rate_first_ontime_pct + '%', 'Cohort repeat purchase rate') +
    kpiCard('danger', 'Repeat (1st Late)', S.repeat_rate_first_late_pct + '%', 'Retention hit from late first order') +
    kpiCard('warn', 'At-Risk Customers', fmtNum(S.at_risk_customers_total), `Hist. value ${{fmtMoney(S.at_risk_historical_revenue)}}`) +
    kpiCard('danger', 'Est. Churn Rev. Loss', fmtMoney(S.est_future_churn_revenue_loss), `~${{fmtNum(S.est_lost_repeat_orders)}} lost repeat orders`);
}}

function renderMonthlySVG() {{
  const data = D.monthly;
  const W = 680, H = 260, pL = 48, pR = 44, pT = 18, pB = 46;
  const maxGmv = Math.max(...data.map(d => d.total_gmv / 1000)) * 1.1;
  const maxLate = Math.max(...data.map(d => d.late_rate_pct), 10) * 1.2;
  const bw = (W - pL - pR) / data.length;
  let svg = `<svg viewBox="0 0 ${{W}} ${{H}}" style="width:100%;height:auto">`;
  for (let i = 0; i <= 4; i++) {{
    const y = pT + (H - pT - pB) * (i / 4);
    const val = Math.round(maxGmv * (1 - i / 4));
    svg += `<line x1="${{pL}}" y1="${{y}}" x2="${{W-pR}}" y2="${{y}}" stroke="#EEF2F6"/>`;
    svg += `<text x="${{pL-6}}" y="${{y+4}}" text-anchor="end" font-size="9" fill="#64748B">${{val}}</text>`;
    const lv = Math.round(maxLate * (1 - i / 4));
    svg += `<text x="${{W-pR+6}}" y="${{y+4}}" font-size="9" fill="#0F4C81">${{lv}}%</text>`;
  }}
  let pts = [];
  data.forEach((d, i) => {{
    const x = pL + i * bw + bw * 0.14;
    const w = bw * 0.72;
    const h = (d.total_gmv / 1000 / maxGmv) * (H - pT - pB);
    const hr = (d.revenue_at_risk / 1000 / maxGmv) * (H - pT - pB);
    svg += `<rect x="${{x}}" y="${{H-pB-h}}" width="${{w}}" height="${{h}}" fill="#BFD7EA" rx="2"><title>${{d.order_month}}: GMV ${{fmtMoney(d.total_gmv)}} | Late ${{d.late_rate_pct}}%</title></rect>`;
    svg += `<rect x="${{x}}" y="${{H-pB-hr}}" width="${{w}}" height="${{hr}}" fill="#E05263" rx="2" opacity="0.88"><title>At Risk: ${{fmtMoney(d.revenue_at_risk)}}</title></rect>`;
    const cx = pL + i * bw + bw * 0.5;
    const cy = H - pB - (d.late_rate_pct / maxLate) * (H - pT - pB);
    pts.push(`${{cx}},${{cy}}`);
    if (i % 2 === 0 || i === data.length - 1) {{
      svg += `<text x="${{cx}}" y="${{H-pB+14}}" text-anchor="end" font-size="8.5" fill="#475569" transform="rotate(-35 ${{cx}} ${{H-pB+14}})">${{d.order_month}}</text>`;
    }}
  }});
  svg += `<polyline fill="none" stroke="#0F4C81" stroke-width="2.2" points="${{pts.join(' ')}}"/>`;
  pts.forEach((pt, i) => {{
    const [cx, cy] = pt.split(',');
    svg += `<circle cx="${{cx}}" cy="${{cy}}" r="3" fill="#0F4C81"><title>${{data[i].order_month}}: ${{data[i].late_rate_pct}}% late</title></circle>`;
  }});
  svg += `</svg>`;
  document.getElementById('chart-monthly').innerHTML = svg;
}}

function renderBars(elId, rows, labelKey, valKey, maxVal, colorFn, textFn) {{
  document.getElementById(elId).innerHTML = rows.map(r => {{
    const pct = Math.min(100, (r[valKey] / maxVal) * 100);
    return `<div class="bar-wrap">
      <div class="bar-lbl" title="${{r[labelKey]}}">${{r[labelKey]}}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${{pct}}%;background:${{colorFn(r)}}"></div></div>
      <div class="bar-val">${{textFn(r)}}</div>
    </div>`;
  }}).join('');
}}

function renderCities() {{
  const q = document.getElementById('city-search').value.toLowerCase();
  const st = document.getElementById('city-state').value;
  const rows = D.cities.filter(c => (!st || c.customer_state === st) && c.customer_city.toLowerCase().includes(q));
  document.getElementById('tbl-cities').innerHTML =
    `<thead><tr><th>City</th><th>ST</th><th class="num">Orders</th><th class="num">Late %</th><th class="num">Avg ★</th><th class="num">Late GMV</th></tr></thead><tbody>` +
    rows.map(c => `<tr><td style="text-transform:capitalize">${{c.customer_city}}</td><td>${{c.customer_state}}</td><td class="num">${{c.delivered_orders}}</td><td class="num"><span class="pill ${{c.late_rate_pct>=30?'crit':(c.late_rate_pct>=18?'mod':'low')}}">${{c.late_rate_pct}}%</span></td><td class="num">${{c.avg_review_score}}</td><td class="num">${{fmtMoney(c.late_revenue)}}</td></tr>`).join('') + `</tbody>`;
}}

function renderSellers() {{
  const drv = document.getElementById('driver-filter').value;
  const rows = D.sellers.filter(s => !drv || s.primary_delay_driver === drv);
  document.getElementById('tbl-sellers').innerHTML =
    `<thead><tr><th>Seller</th><th>ST</th><th class="num">Orders</th><th class="num">Late %</th><th class="num">Handle (d)</th><th class="num">Missed Limit %</th><th class="num">Transit (d)</th><th class="num">Avg ★</th><th>Primary Driver</th><th class="num">Late GMV</th></tr></thead><tbody>` +
    rows.map(s => {{
      const pcls = s.primary_delay_driver.includes('Seller') ? 'crit' : (s.primary_delay_driver.includes('Carrier') ? 'mod' : 'info');
      return `<tr><td><code>${{s.seller_short}}</code></td><td>${{s.seller_state}}</td><td class="num">${{s.delivered_orders}}</td><td class="num">${{s.late_rate_pct}}%</td><td class="num">${{s.avg_seller_handling_days}}</td><td class="num">${{s.pct_missed_ship_limit}}%</td><td class="num">${{s.avg_carrier_transit_days}}</td><td class="num">${{s.avg_review_score}}</td><td><span class="pill ${{pcls}}">${{s.primary_delay_driver}}</span></td><td class="num">${{fmtMoney(s.late_gmv)}}</td></tr>`;
    }}).join('') + `</tbody>`;
}}

function renderCampaign() {{
  const prio = document.getElementById('prio-filter').value;
  const q = document.getElementById('camp-search').value.toLowerCase();
  const rows = D.campaign.filter(c => (!prio || c.priority === prio) && (c.customer_city.toLowerCase().includes(q) || c.customer_state.toLowerCase().includes(q)));
  document.getElementById('tbl-campaign').innerHTML =
    `<thead><tr><th>Customer</th><th>Loc</th><th>Segment</th><th>Priority</th><th class="num">Recency</th><th class="num">Spend</th><th class="num">Late</th><th>Action</th></tr></thead><tbody>` +
    rows.map(c => `<tr><td><code>${{c.cust_short}}</code></td><td style="text-transform:capitalize">${{c.customer_city}}, ${{c.customer_state}}</td><td>${{c.customer_segment}}</td><td><span class="pill ${{c.priority.includes('P1')?'crit':'mod'}}">${{c.priority}}</span></td><td class="num">${{c.recency_days}}d</td><td class="num">${{fmtMoney(c.monetary)}}</td><td class="num">${{c.late_order_count}}</td><td>${{c.recommended_action}}</td></tr>`).join('') + `</tbody>`;
}}

// Init
renderKPIs();
renderMonthlySVG();
renderBars('chart-delay-rating', D.delay_ratings, 'delivery_bucket', 'avg_review_score', 5,
  r => r.avg_review_score >= 4 ? '#2A9D8F' : (r.avg_review_score >= 3 ? '#F4A261' : '#E05263'),
  r => `${{r.avg_review_score}}★ | ${{r.pct_1_star}}% 1★`);
renderBars('chart-categories', D.categories.map(c => ({{...c, label: c.product_category.replace(/_/g,' ')}})), 'label', 'revenue_at_risk', Math.max(...D.categories.map(c => c.revenue_at_risk)),
  () => '#E05263', r => `${{fmtMoney(r.revenue_at_risk)}} (${{r.late_rate_pct}}%)`);
renderBars('chart-states', D.states, 'customer_state', 'late_rate_pct', Math.max(...D.states.map(s => s.late_rate_pct)),
  r => r.late_rate_pct >= 30 ? '#E05263' : (r.late_rate_pct >= 18 ? '#F4A261' : (r.late_rate_pct >= 10 ? '#457B9D' : '#2A9D8F')),
  r => `${{r.late_rate_pct}}% (n=${{r.delivered_orders}})`);

const stSel = document.getElementById('city-state');
[...new Set(D.cities.map(c => c.customer_state))].sort().forEach(st => {{
  const opt = document.createElement('option'); opt.value = st; opt.textContent = st; stSel.appendChild(opt);
}});
renderCities();

document.getElementById('tbl-lanes').innerHTML =
  `<thead><tr><th>Lane</th><th>Type</th><th class="num">Orders</th><th class="num">Late %</th><th class="num">Transit (d)</th><th class="num">Avg ★</th></tr></thead><tbody>` +
  D.lanes.map(l => `<tr><td><strong>${{l.shipping_lane}}</strong></td><td>${{l.lane_type}}</td><td class="num">${{l.delivered_orders}}</td><td class="num"><span class="pill ${{l.late_rate_pct>=30?'crit':(l.late_rate_pct>=18?'mod':'low')}}">${{l.late_rate_pct}}%</span></td><td class="num">${{l.avg_carrier_transit_days}}</td><td class="num">${{l.avg_review_score}}</td></tr>`).join('') + `</tbody>`;

const drvCounts = {{}};
D.sellers.forEach(s => drvCounts[s.primary_delay_driver] = (drvCounts[s.primary_delay_driver] || 0) + 1);
const drvRows = Object.entries(drvCounts).map(([k, v]) => ({{label: k, count: v}}));
renderBars('chart-sellers', drvRows, 'label', 'count', Math.max(...drvRows.map(d => d.count)),
  r => r.label.includes('Seller') ? '#E05263' : (r.label.includes('Carrier') ? '#F4A261' : '#0F4C81'),
  r => `${{r.count}} sellers`);
renderSellers();

renderBars('chart-first-exp', D.first_exp, 'first_exp', 'repeat_rate_pct', Math.max(...D.first_exp.map(f => f.repeat_rate_pct)),
  r => r.first_exp.includes('Late') ? '#E05263' : '#2A9D8F',
  r => `${{r.repeat_rate_pct}}% (★ ${{r.avg_first_rating}})`);
renderBars('chart-segments', D.segments, 'customer_segment', 'revenue', Math.max(...D.segments.map(s => s.revenue)),
  r => r.customer_segment.includes('Churn') ? '#E05263' : (r.customer_segment.includes('At Risk') ? '#F4A261' : (r.customer_segment.includes('Champ') ? '#2A9D8F' : '#457B9D')),
  r => `${{fmtMoney(r.revenue)}} (${{r.pct_late}}% late)`);
renderCampaign();
</script>
</body>
</html>
"""
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"[DONE] Interactive management dashboard saved at {OUT_HTML}")


if __name__ == "__main__":
    main()
