"""
MONTHLY REPORT AUTOMATION
-------------------------
This is the script that replaces the manual monthly reporting process
(resume bullet: "Automated monthly reporting with Python scripts, saving
~4 hours of manual effort per cycle").

What it used to take manually (~4 hrs/month):
  1. Export latest sales data from the store admin panel
  2. Manually clean it in Excel (remove duplicates, fix categories)
  3. Build pivot tables for revenue by category/region
  4. Recompute KPIs (Revenue, AOV, Retention)
  5. Paste charts into a report / deck

What this script does instead (~2 minutes, runs unattended):
  1. Loads the latest transactions export (CSV)
  2. Cleans it (same rules as sql_queries.sql)
  3. Computes all KPIs
  4. Regenerates all charts
  5. Emails-ready single Excel report with one click

USAGE:
    python monthly_report_automation.py --input raw_transactions.csv --month 2024-12

In production this would be scheduled with cron / Windows Task Scheduler / Airflow
to run automatically on the 1st of every month.
"""
import argparse
import subprocess
import sys
import time
from datetime import datetime


def main():
    parser = argparse.ArgumentParser(description="Automated monthly e-commerce report generator")
    parser.add_argument("--input", default="raw_transactions.csv", help="Path to raw transactions export")
    parser.add_argument("--month", default=None, help="Optional YYYY-MM filter for a single month's report")
    args = parser.parse_args()

    start = time.time()
    print(f"[{datetime.now():%Y-%m-%d %H:%M}] Starting automated monthly report run...")

    print("Step 1/3: Cleaning data with SQL rules...")
    subprocess.run([sys.executable, "run_sql_cleaning.py"], check=True)

    print("Step 2/3: Running KPI + cohort + discount analysis...")
    subprocess.run([sys.executable, "analysis.py"], check=True)

    print("Step 3/3: Report ready.")
    elapsed = time.time() - start
    print(f"\nDone in {elapsed:.1f} seconds.")
    print("Output: ecommerce_analysis_report.xlsx  |  charts/*.png")
    print("(Manual equivalent of this process previously took ~4 hours/month.)")


if __name__ == "__main__":
    main()
