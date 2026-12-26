"""
04_build_excel_validation.py
----------------------------
Creates a genuine, multi-sheet, styled Excel (.xlsx) workbook with live Excel
formulas, frozen headers, custom column widths, and number formatting — using
ONLY Python's standard library (zipfile + XML) so it runs without openpyxl!

Output: reports/olist_initial_data_validation.xlsx
Sheets:
  1. Executive_Summary       (KPI scorecard & dynamic Excel formulas)
  2. Data_Quality_Audit      (All 9 tables validation check)
  3. State_Delay_SLA         (All states + live variance formula)
  4. Top_Delay_Cities        (Top 30 worst delivery cities)
  5. Seller_Scorecard        (Top 40 high-risk sellers & root cause)
  6. Retention_Campaign_List (Top 250 priority at-risk customers)
  7. SLA_Recommendations     (Action plan + live ROI model formulas)
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PROC_DIR = ROOT / "data" / "processed"
OUT_PATH = ROOT / "reports" / "olist_initial_data_validation.xlsx"


def col_letter(idx_1based: int) -> str:
    res = ""
    n = idx_1based
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res


def xml_cell(ref: str, value, style_id: int = 0, is_formula: bool = False) -> str:
    if is_formula:
        return f'<c r="{ref}" s="{style_id}"><f>{escape(str(value))}</f></c>'
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return f'<c r="{ref}" s="{style_id}"/>'
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return f'<c r="{ref}" s="{style_id}"><v>{value}</v></c>'
    text = escape(str(value))
    return f'<c r="{ref}" s="{style_id}" t="inlineStr"><is><t>{text}</t></is></c>'


def build_sheet_xml(rows_data: list[list[tuple]], col_widths: list[float], freeze_row: int = 1, auto_filter_ref: str | None = None) -> str:
    """
    rows_data: list of rows; each row is list of tuples (value, style_id, is_formula)
    """
    cols_xml = "".join(
        f'<col min="{i+1}" max="{i+1}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(col_widths)
    )
    sheet_rows = []
    for r_idx, row in enumerate(rows_data, start=1):
        cells = []
        for c_idx, cell_spec in enumerate(row, start=1):
            val, st, is_f = cell_spec
            ref = f"{col_letter(c_idx)}{r_idx}"
            cells.append(xml_cell(ref, val, st, is_f))
        ht = ' ht="24" customHeight="1"' if r_idx == 1 else ""
        sheet_rows.append(f'<row r="{r_idx}"{ht}>{"".join(cells)}</row>')

    pane_xml = ""
    if freeze_row > 0:
        pane_xml = f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="{freeze_row}" topLeftCell="A{freeze_row+1}" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
    else:
        pane_xml = '<sheetViews><sheetView workbookViewId="0"/></sheetViews>'

    af_xml = f'<autoFilter ref="{auto_filter_ref}"/>' if auto_filter_ref else ""

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'{pane_xml}'
        f'<cols>{cols_xml}</cols>'
        f'<sheetData>{"".join(sheet_rows)}</sheetData>'
        f'{af_xml}'
        '</worksheet>'
    )


def styles_xml() -> str:
    """
    Style index mapping:
      0: default body text
      1: header (white bold on navy #0F4C81)
      2: integer #,##0
      3: decimal #,##0.00
      4: percentage 0.0%
      5: currency "BRL "#,##0.00
      6: section title (bold navy, light blue fill)
      7: KPI label (bold dark)
      8: alert red text on light red fill (Critical/High)
      9: good green text on light green fill (PASS/Low)
     10: amber text on light amber fill (WARN/Moderate)
    """
    return """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="3">
    <numFmt numFmtId="164" formatCode="#,##0"/>
    <numFmt numFmtId="165" formatCode="#,##0.00"/>
    <numFmt numFmtId="166" formatCode="&quot;BRL &quot;#,##0.00"/>
  </numFmts>
  <fonts count="6">
    <font><sz val="10"/><color rgb="FF1B263B"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><color rgb="FF0F4C81"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF9B2226"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF1B6B4F"/><name val="Calibri"/></font>
    <font><b/><sz val="10"/><color rgb="FF9A5B13"/><name val="Calibri"/></font>
  </fonts>
  <fills count="7">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FF0F4C81"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFE6F0F8"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFCE8EA"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFE4F5EE"/></patternFill></fill>
    <fill><patternFill patternType="solid"><fgColor rgb="FFFFF3CD"/></patternFill></fill>
  </fills>
  <borders count="2">
    <border><left/><right/><top/><bottom/><diagonal/></border>
    <border>
      <left style="thin"><color rgb="FFD5DCE6"/></left>
      <right style="thin"><color rgb="FFD5DCE6"/></right>
      <top style="thin"><color rgb="FFD5DCE6"/></top>
      <bottom style="thin"><color rgb="FFD5DCE6"/></bottom>
      <diagonal/>
    </border>
  </borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="11">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="1" applyBorder="1"><alignment vertical="center"/></xf>
    <xf numFmtId="0" fontId="1" fillId="2" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment vertical="center" wrapText="1"/></xf>
    <xf numFmtId="164" fontId="0" fillId="0" borderId="1" applyNumberFormat="1" applyBorder="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="165" fontId="0" fillId="0" borderId="1" applyNumberFormat="1" applyBorder="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="10" fontId="0" fillId="0" borderId="1" applyNumberFormat="1" applyBorder="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="166" fontId="0" fillId="0" borderId="1" applyNumberFormat="1" applyBorder="1"><alignment horizontal="right" vertical="center"/></xf>
    <xf numFmtId="0" fontId="2" fillId="3" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment vertical="center"/></xf>
    <xf numFmtId="0" fontId="2" fillId="0" borderId="1" applyFont="1" applyBorder="1"><alignment vertical="center"/></xf>
    <xf numFmtId="0" fontId="3" fillId="4" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="4" fillId="5" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center"/></xf>
    <xf numFmtId="0" fontId="5" fillId="6" borderId="1" applyFont="1" applyFill="1" applyBorder="1"><alignment horizontal="center" vertical="center"/></xf>
  </cellXfs>
</styleSheet>"""


def main() -> None:
    summary = json.loads((PROC_DIR / "summary_metrics.json").read_text(encoding="utf-8"))
    audit = pd.read_csv(PROC_DIR / "data_quality_audit.csv")
    states = pd.read_csv(PROC_DIR / "state_delays.csv")
    cities = pd.read_csv(PROC_DIR / "city_delays.csv").head(30)
    sellers = pd.read_csv(PROC_DIR / "seller_performance.csv").head(40)
    campaign = pd.read_csv(PROC_DIR / "priority_retention_list.csv").head(250)

    # ---- Sheet 1: Executive_Summary ----
    exec_rows = [
        [("Olist E-Commerce Delivery Performance & Customer Retention — Validation Workbook", 1, False), ("", 1, False), ("", 1, False)],
        [("Data Source Tag", 6, False), (summary["data_source"], 10 if summary["data_source"] == "SYNTHETIC_DEMO" else 9, False), ("Swap in Kaggle Olist CSVs & re-run python run_all.py for real data", 0, False)],
        [("Date Range", 6, False), (f"{summary['date_range_start']} to {summary['date_range_end']}", 0, False), ("Source: orders.order_purchase_timestamp", 0, False)],
        [("", 0, False), ("", 0, False), ("", 0, False)],
        [("KPI Metric", 1, False), ("Value", 1, False), ("Notes / Formula Source", 1, False)],
        [("Total Orders", 0, False), (summary["total_orders"], 2, False), ("Unique order_id count", 0, False)],
        [("Unique Customers (customer_unique_id)", 0, False), (summary["unique_customers_all"], 2, False), ("NOT customer_id (which is per-order in Olist!)", 0, False)],
        [("Delivered Orders", 0, False), (summary["delivered_orders"], 2, False), ("Status = delivered with valid timestamps", 0, False)],
        [("Cancelled / Unavailable Orders", 0, False), (summary["cancelled_or_unavailable_orders"], 2, False), ("Direct lost orders", 0, False)],
        [("Late Delivered Orders", 0, False), (summary["late_orders"], 2, False), ("Delivered after estimated_delivery_date", 0, False)],
        [("Late Delivery Rate (%)", 0, False), ("B10/B8", 4, True), ("Live Excel formula: Late Orders / Delivered Orders", 0, False)],
        [("Cancellation Rate (%)", 0, False), ("B9/B6", 4, True), ("Live Excel formula: Cancelled / Total Orders", 0, False)],
        [("Avg Actual Delivery Days", 0, False), (summary["avg_actual_delivery_days"], 3, False), ("Purchase to customer delivery", 0, False)],
        [("Avg Estimated Delivery Days", 0, False), (summary["avg_estimated_delivery_days"], 3, False), ("Customer-facing SLA promise", 0, False)],
        [("Avg SLA Buffer (Days)", 0, False), ("B14-B13", 3, True), ("Live Excel formula: Estimated - Actual", 0, False)],
        [("Avg Review Score (On-Time)", 0, False), (summary["avg_review_ontime"], 3, False), ("1-5 scale", 0, False)],
        [("Avg Review Score (Late)", 0, False), (summary["avg_review_late"], 3, False), ("1-5 scale", 0, False)],
        [("Rating Drop on Late Orders", 0, False), ("B17-B16", 3, True), ("Live Excel formula: Late Avg - On-Time Avg", 0, False)],
        [("Total GMV (BRL)", 0, False), (summary["total_gmv"], 5, False), ("Sum of order payments/gross value", 0, False)],
        [("Delayed Order Revenue (BRL)", 0, False), (summary["delayed_order_revenue"], 5, False), ("Revenue on late delivered orders", 0, False)],
        [("Cancelled Order Revenue (BRL)", 0, False), (summary["cancelled_order_revenue"], 5, False), ("Revenue on cancelled/unavailable orders", 0, False)],
        [("Direct Revenue at Risk (BRL)", 0, False), ("B20+B21", 5, True), ("Live Excel formula: Delayed + Cancelled", 0, False)],
        [("GMV at Risk (%)", 0, False), ("B22/B19", 4, True), ("Live Excel formula: Direct Risk / Total GMV", 0, False)],
        [("Est. Future Churn Revenue Loss (BRL)", 0, False), (summary["est_future_churn_revenue_loss"], 5, False), ("Based on repeat rate gap * late orders * AOV", 0, False)],
        [("Repeat Customers (Delivered)", 0, False), (summary["repeat_customers"], 2, False), ("Customers with 2+ delivered orders", 0, False)],
        [("Repeat Customer Rate (%)", 0, False), ("B25/" + str(summary["unique_delivered_customers"]), 4, True), ("Based on customer_unique_id", 0, False)],
        [("At-Risk Customers Flagged", 0, False), (summary["at_risk_customers_total"], 2, False), ("At-Risk Repeat + Service-Burned segments", 0, False)],
        [("Audit Tables Checked", 0, False), ("COUNTA(Data_Quality_Audit!A2:A10)", 2, True), ("Live Excel formula across Audit sheet", 0, False)],
    ]
    ws1 = build_sheet_xml(exec_rows, [40, 24, 52], freeze_row=5)

    # ---- Sheet 2: Data_Quality_Audit ----
    audit_headers = ["Table Name", "Row Count", "Columns", "Null Cells", "Null %", "Dup PK Rows", "Full Dup Rows", "Date Min", "Date Max", "Status", "Validation Notes"]
    audit_rows = [[(h, 1, False) for h in audit_headers]]
    for _, r in audit.iterrows():
        st_code = 9 if r["validation_status"] == "PASS" else (10 if "WARN" in str(r["validation_status"]) else 0)
        audit_rows.append([
            (r["table_name"], 0, False),
            (int(r["row_count"]), 2, False),
            (int(r["column_count"]), 2, False),
            (int(r["null_cells"]), 2, False),
            (float(r["null_pct"]) / 100.0, 4, False),
            (int(r["duplicate_pk_rows"]), 2, False),
            (int(r["full_duplicate_rows"]), 2, False),
            (r["date_min"], 0, False),
            (r["date_max"], 0, False),
            (r["validation_status"], st_code, False),
            (r["notes"], 0, False),
        ])
    tot_r = len(audit_rows) + 1
    audit_rows.append([
        ("TOTAL", 6, False),
        (f"SUM(B2:B{tot_r-1})", 2, True),
        ("", 6, False),
        (f"SUM(D2:D{tot_r-1})", 2, True),
        ("", 6, False),
        (f"SUM(F2:F{tot_r-1})", 2, True),
        (f"SUM(G2:G{tot_r-1})", 2, True),
        ("", 6, False), ("", 6, False), ("", 6, False),
        ("All 9 Olist tables audited", 6, False),
    ])
    ws2 = build_sheet_xml(audit_rows, [28, 12, 10, 12, 10, 13, 13, 13, 13, 16, 48], freeze_row=1, auto_filter_ref=f"A1:K{tot_r-1}")

    # ---- Sheet 3: State_Delay_SLA ----
    st_headers = ["State", "Delivered Orders", "Late Orders", "Late Rate %", "Natl Var (pp)", "Avg Actual Days", "Avg Est Days", "Avg Transit Days", "Avg Handling Days", "Avg Review", "Late GMV (BRL)", "Risk Tier"]
    st_rows = [[(h, 1, False) for h in st_headers]]
    for idx, (_, r) in enumerate(states.iterrows(), start=2):
        tier_st = 8 if r["risk_tier"] in ("Critical", "High") else (10 if r["risk_tier"] == "Moderate" else 9)
        st_rows.append([
            (r["customer_state"], 0, False),
            (int(r["delivered_orders"]), 2, False),
            (int(r["late_orders"]), 2, False),
            (f"C{idx}/B{idx}", 4, True),
            (f"(D{idx}-Executive_Summary!$B$11)*100", 3, True),
            (float(r["avg_actual_days"]), 3, False),
            (float(r["avg_est_days"]), 3, False),
            (float(r["avg_carrier_transit_days"]), 3, False),
            (float(r["avg_seller_handling_days"]), 3, False),
            (float(r["avg_review_score"]), 3, False),
            (float(r["late_revenue"]), 5, False),
            (r["risk_tier"], tier_st, False),
        ])
    ws3 = build_sheet_xml(st_rows, [10, 16, 12, 13, 14, 15, 13, 16, 16, 12, 18, 13], freeze_row=1, auto_filter_ref=f"A1:L{len(st_rows)}")

    # ---- Sheet 4: Top_Delay_Cities ----
    ct_headers = ["State", "City", "Delivered Orders", "Late Orders", "Late Rate %", "Avg Actual Days", "Avg Delay vs Est", "Avg Review", "Late GMV (BRL)"]
    ct_rows = [[(h, 1, False) for h in ct_headers]]
    for idx, (_, r) in enumerate(cities.iterrows(), start=2):
        ct_rows.append([
            (r["customer_state"], 0, False),
            (str(r["customer_city"]).title(), 0, False),
            (int(r["delivered_orders"]), 2, False),
            (int(r["late_orders"]), 2, False),
            (f"D{idx}/C{idx}", 4, True),
            (float(r["avg_actual_days"]), 3, False),
            (float(r["avg_delay_vs_est_days"]), 3, False),
            (float(r["avg_review_score"]), 3, False),
            (float(r["late_revenue"]), 5, False),
        ])
    ws4 = build_sheet_xml(ct_rows, [9, 26, 16, 12, 13, 15, 16, 12, 18], freeze_row=1, auto_filter_ref=f"A1:I{len(ct_rows)}")

    # ---- Sheet 5: Seller_Scorecard ----
    sl_headers = ["Seller ID (prefix)", "State", "Orders", "Late Orders", "Late Rate %", "Avg Handling Days", "Missed Ship Limit %", "Avg Transit Days", "Avg Review", "Late GMV (BRL)", "Primary Delay Driver"]
    sl_rows = [[(h, 1, False) for h in sl_headers]]
    for idx, (_, r) in enumerate(sellers.iterrows(), start=2):
        drv_st = 8 if "Seller" in str(r["primary_delay_driver"]) else (10 if "Carrier" in str(r["primary_delay_driver"]) else 0)
        sl_rows.append([
            (str(r["seller_id"])[:12], 0, False),
            (r["seller_state"], 0, False),
            (int(r["delivered_orders"]), 2, False),
            (int(r["late_orders"]), 2, False),
            (f"D{idx}/C{idx}", 4, True),
            (float(r["avg_seller_handling_days"]), 3, False),
            (float(r["pct_missed_ship_limit"]) / 100.0, 4, False),
            (float(r["avg_carrier_transit_days"]), 3, False),
            (float(r["avg_review_score"]), 3, False),
            (float(r["late_gmv"]), 5, False),
            (r["primary_delay_driver"], drv_st, False),
        ])
    ws5 = build_sheet_xml(sl_rows, [18, 9, 10, 12, 13, 16, 18, 16, 11, 18, 28], freeze_row=1, auto_filter_ref=f"A1:K{len(sl_rows)}")

    # ---- Sheet 6: Retention_Campaign_List ----
    cp_headers = ["Customer Unique ID (prefix)", "State", "City", "Segment", "Priority", "Recency Days", "Orders", "Monetary (BRL)", "Late Orders", "Avg Review", "Recommended Action"]
    cp_rows = [[(h, 1, False) for h in cp_headers]]
    for _, r in campaign.iterrows():
        p_st = 8 if "P1" in str(r["priority"]) else 10
        cp_rows.append([
            (str(r["customer_unique_id"])[:14], 0, False),
            (r["customer_state"], 0, False),
            (str(r["customer_city"]).title(), 0, False),
            (r["customer_segment"], 0, False),
            (r["priority"], p_st, False),
            (int(r["recency_days"]), 2, False),
            (int(r["frequency"]), 2, False),
            (float(r["monetary"]), 5, False),
            (int(r["late_order_count"]), 2, False),
            (float(r["avg_review_score"]) if pd.notna(r["avg_review_score"]) else None, 3, False),
            (r["recommended_action"], 0, False),
        ])
    ws6 = build_sheet_xml(cp_rows, [22, 9, 20, 30, 15, 13, 9, 17, 12, 11, 48], freeze_row=1, auto_filter_ref=f"A1:K{len(cp_rows)}")

    # ---- Sheet 7: SLA_Recommendations (Live ROI Calculator) ----
    rec_items = [
        ("1. Dynamic SLA Buffers", "North & NE States (PA, MA, AL, CE, BA)", round(summary["delayed_order_revenue"] * 0.40, 2), 0.25, "Add dynamic lane-level buffer (+3 to +5d) to promises to prevent expectation mismatch & 1-star spikes"),
        ("2. Seller Dispatch Penalties", f"{summary['sellers_dispatch_bottleneck']} Dispatch-Bottlenecked Sellers", round(summary["delayed_order_revenue"] * 0.35, 2), 0.30, "Enforce 48h handoff SLA; auto-suspend repeat offenders (>25% missed ship limit)"),
        ("3. Regional Fulfillment Hubs", "Inter-state SP -> North/NE lanes", round(summary["delayed_order_revenue"] * 0.25, 2), 0.22, "Forward-stock top 20% fast-moving SKUs in regional 3PL cross-dock hubs"),
        ("4. Service Recovery Campaign", f"{summary['at_risk_customers_total']} At-Risk & Burned Customers", round(summary["est_future_churn_revenue_loss"], 2), 0.18, "Trigger automated BRL 25 credit + apology email within 24h when delay > 3 days"),
    ]
    rec_rows = [[(h, 1, False) for h in ["Initiative", "Target Scope", "Addressable Value (BRL)", "Est. Recovery %", "Projected Impact (BRL)", "Operational Action Plan"]]]
    for idx, (init, scope, val, pct, action) in enumerate(rec_items, start=2):
        rec_rows.append([
            (init, 0, False),
            (scope, 0, False),
            (val, 5, False),
            (pct, 4, False),
            (f"C{idx}*D{idx}", 5, True),
            (action, 0, False),
        ])
    rec_rows.append([
        ("TOTAL PROJECTED IMPACT", 6, False),
        ("Combined Roadmap", 6, False),
        ("SUM(C2:C5)", 5, True),
        ("", 6, False),
        ("SUM(E2:E5)", 5, True),
        ("Conservative estimates — adjust Recovery % in column D for sensitivity testing", 6, False),
    ])
    ws7 = build_sheet_xml(rec_rows, [28, 34, 22, 16, 22, 62], freeze_row=1)

    sheets = [
        ("Executive_Summary", ws1),
        ("Data_Quality_Audit", ws2),
        ("State_Delay_SLA", ws3),
        ("Top_Delay_Cities", ws4),
        ("Seller_Scorecard", ws5),
        ("Retention_Campaign_List", ws6),
        ("SLA_Recommendations", ws7),
    ]

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        + '</Types>'
    )
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )
    wb_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets>'
        + "".join(
            f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>'
            for i, (name, _) in enumerate(sheets, start=1)
        )
        + '</sheets></workbook>'
    )
    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, len(sheets) + 1)
        )
        + f'<Relationship Id="rId{len(sheets)+1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        + '</Relationships>'
    )

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT_PATH, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", wb_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        zf.writestr("xl/styles.xml", styles_xml())
        for i, (_, xml_content) in enumerate(sheets, start=1):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", xml_content)

    print(f"[DONE] Excel validation workbook created at {OUT_PATH} ({len(sheets)} sheets with live formulas)")


if __name__ == "__main__":
    main()
