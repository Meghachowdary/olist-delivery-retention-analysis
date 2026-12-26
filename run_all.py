"""
run_all.py
----------
One-command end-to-end pipeline runner for the Olist E-Commerce Delivery
Performance & Customer Retention Analysis project.

Behavior:
  - If real Kaggle Olist CSVs are present in data/raw/, uses them directly.
  - Otherwise generates a synthetic Olist-schema demo dataset (clearly flagged
    as SYNTHETIC_DEMO) so every script, SQL view, Excel workbook, chart, HTML
    dashboard, and executive report executes cleanly right out of the box.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPTS = [
    "scripts/01_generate_sample_data.py",
    "scripts/02_clean_and_build_db.py",
    "scripts/03_eda_and_visuals.py",
    "scripts/04_build_excel_validation.py",
    "scripts/05_build_dashboard_html.py",
    "scripts/06_generate_executive_report.py",
]


def main() -> None:
    print("=" * 72)
    print(" Olist Delivery Performance & Customer Retention Analysis Pipeline")
    print("=" * 72)
    for rel_path in SCRIPTS:
        script = ROOT / rel_path
        print(f"\n>>> Running {rel_path}")
        res = subprocess.run([sys.executable, str(script)], cwd=ROOT)
        if res.returncode != 0:
            raise SystemExit(f"Pipeline halted: {rel_path} exited with code {res.returncode}")
    print("\n" + "=" * 72)
    print(" PIPELINE COMPLETE! Key Outputs:")
    print("  - SQLite Database   : data/processed/olist.db")
    print("  - Power BI CSVs     : data/processed/*.csv")
    print("  - Excel Validation  : reports/olist_initial_data_validation.xlsx")
    print("  - EDA Charts (8 PNG): reports/figures/")
    print("  - HTML Dashboard    : reports/olist_management_dashboard.html")
    print("  - Executive Report  : reports/EXECUTIVE_REPORT.md")
    print("=" * 72)


if __name__ == "__main__":
    main()
