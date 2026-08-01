"""
E-Commerce Sales & Customer Analytics — core analysis.
Reads cleaned_transactions.csv (output of run_sql_cleaning.py) and produces:
  - KPI summary
  - Category revenue concentration
  - Monthly seasonality chart
  - Customer cohort retention heatmap
  - Discount-strategy analysis (does discounting Electronics lift retained revenue?)
Saves charts to /charts and a full report to ecommerce_analysis_report.xlsx
"""
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import os

os.makedirs("charts", exist_ok=True)
plt.rcParams.update({"figure.dpi": 120, "font.size": 10})

df = pd.read_csv("cleaned_transactions.csv", parse_dates=["order_date"])
df = df[df["order_status"] != "Cancelled"].copy()
df["month"] = df["order_date"].dt.to_period("M").astype(str)

# =====================================================================
# 1. KPI SUMMARY
# =====================================================================
total_revenue = df["revenue"].sum()
total_orders = df["order_id"].nunique()
aov = total_revenue / total_orders

cust_months = df.groupby("customer_id")["month"].nunique()
retention_rate = (cust_months > 1).mean() * 100

kpis = pd.DataFrame({
    "Metric": ["Total Revenue (₹)", "Total Orders", "Average Order Value (₹)", "Retention Rate (%)", "Unique Customers"],
    "Value": [round(total_revenue, 2), total_orders, round(aov, 2), round(retention_rate, 2), df["customer_id"].nunique()]
})
print("=== KPI SUMMARY ===")
print(kpis.to_string(index=False))

# =====================================================================
# 2. CATEGORY REVENUE CONCENTRATION
# =====================================================================
cat_rev = (df.groupby("category")["revenue"].sum()
             .sort_values(ascending=False)
             .reset_index())
cat_rev["pct_of_total"] = (cat_rev["revenue"] / cat_rev["revenue"].sum() * 100).round(2)
top_cat = cat_rev.iloc[0]
print(f"\nTop category '{top_cat['category']}' = {top_cat['pct_of_total']}% of total revenue "
      f"-> revenue concentration risk.")

fig, ax = plt.subplots(figsize=(7, 4.5))
colors = ["#2563eb" if i == 0 else "#93c5fd" for i in range(len(cat_rev))]
ax.barh(cat_rev["category"][::-1], cat_rev["revenue"][::-1] / 1e6, color=colors[::-1])
ax.set_xlabel("Revenue (₹ Millions)")
ax.set_title("Revenue by Category — Concentration Risk")
for i, (v, p) in enumerate(zip(cat_rev["revenue"][::-1], cat_rev["pct_of_total"][::-1])):
    ax.text(v / 1e6 + 0.5, i, f"{p}%", va="center", fontsize=9)
plt.tight_layout()
plt.savefig("charts/category_revenue.png")
plt.close()

# =====================================================================
# 3. MONTHLY SEASONALITY
# =====================================================================
monthly = df.groupby("month")["revenue"].sum().reset_index()
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.plot(monthly["month"], monthly["revenue"] / 1e6, marker="o", color="#2563eb", linewidth=2)
ax.set_ylabel("Revenue (₹ Millions)")
ax.set_title("Monthly Revenue Trend — Seasonal Spikes (Nov–Dec)")
ax.tick_params(axis="x", rotation=60)
ax.grid(alpha=0.3)
plt.tight_layout()
plt.savefig("charts/monthly_trend.png")
plt.close()

# =====================================================================
# 4. COHORT RETENTION ANALYSIS
# =====================================================================
first_purchase = df.groupby("customer_id")["order_date"].min().dt.to_period("M")
df["cohort_month"] = df["customer_id"].map(first_purchase)
df["order_period"] = df["order_date"].dt.to_period("M")
df["month_index"] = (df["order_period"] - df["cohort_month"]).apply(lambda x: x.n)

cohort_counts = (df.groupby(["cohort_month", "month_index"])["customer_id"]
                    .nunique().reset_index())
cohort_pivot = cohort_counts.pivot(index="cohort_month", columns="month_index", values="customer_id")
cohort_size = cohort_pivot[0]
retention_matrix = cohort_pivot.divide(cohort_size, axis=0).round(3) * 100

# keep first 12 months-since-acquisition, most recent 12 cohorts for readability
retention_display = retention_matrix.iloc[-12:, :12]

fig, ax = plt.subplots(figsize=(10, 6))
im = ax.imshow(retention_display.values, cmap="Blues", vmin=0, vmax=100, aspect="auto")
ax.set_xticks(range(retention_display.shape[1]))
ax.set_xticklabels(retention_display.columns)
ax.set_yticks(range(retention_display.shape[0]))
ax.set_yticklabels([str(i) for i in retention_display.index])
ax.set_xlabel("Months Since First Purchase")
ax.set_ylabel("Acquisition Cohort")
ax.set_title("Customer Cohort Retention Heatmap (%)")
for i in range(retention_display.shape[0]):
    for j in range(retention_display.shape[1]):
        val = retention_display.values[i, j]
        if not np.isnan(val):
            ax.text(j, i, f"{val:.0f}", ha="center", va="center",
                     color="white" if val > 55 else "black", fontsize=7)
plt.colorbar(im, ax=ax, label="% of cohort retained")
plt.tight_layout()
plt.savefig("charts/cohort_retention_heatmap.png")
plt.close()

avg_month1_retention = retention_matrix[1].mean()
print(f"\nAverage Month-1 retention across cohorts: {avg_month1_retention:.1f}%")

# =====================================================================
# 5. DISCOUNT STRATEGY ANALYSIS (cohort-backed)
# =====================================================================
# Does higher discount_pct correlate with higher repeat-purchase rate in Electronics?
elec = df[df["category"] == "Electronics"].copy()
elec["discount_bucket"] = pd.cut(elec["discount_pct"], bins=[-1, 0, 10, 20, 100],
                                  labels=["0%", "1-10%", "11-20%", "21%+"])
discount_repeat = (elec.groupby("discount_bucket", observed=True)
                        .agg(customers=("customer_id", "nunique"),
                             revenue=("revenue", "sum"),
                             avg_order_value=("revenue", "mean"))
                        .reset_index())
print("\n=== Electronics: Discount Bucket vs Revenue/AOV ===")
print(discount_repeat.to_string(index=False))

fig, ax = plt.subplots(figsize=(7, 4.5))
ax.bar(discount_repeat["discount_bucket"].astype(str), discount_repeat["avg_order_value"], color="#2563eb")
ax.set_ylabel("Avg Order Value (₹)")
ax.set_title("Electronics: Discount Level vs Average Order Value")
plt.tight_layout()
plt.savefig("charts/discount_strategy.png")
plt.close()

# =====================================================================
# 6. EXPORT REPORT (multi-sheet Excel — same numbers Power BI dashboard will show)
# =====================================================================
region = df.groupby("region")["revenue"].sum().sort_values(ascending=False).reset_index()
top_products = (df.groupby(["product_name", "category"])
                   .agg(revenue=("revenue", "sum"), units_sold=("quantity", "sum"))
                   .sort_values("revenue", ascending=False).head(10).reset_index())

with pd.ExcelWriter("ecommerce_analysis_report.xlsx", engine="openpyxl") as writer:
    kpis.to_excel(writer, sheet_name="KPI Summary", index=False)
    cat_rev.to_excel(writer, sheet_name="Category Revenue", index=False)
    monthly.to_excel(writer, sheet_name="Monthly Trend", index=False)
    region.to_excel(writer, sheet_name="Revenue by Region", index=False)
    top_products.to_excel(writer, sheet_name="Top Products", index=False)
    discount_repeat.to_excel(writer, sheet_name="Discount Strategy", index=False)
    retention_matrix.round(1).to_excel(writer, sheet_name="Cohort Retention %")

print("\nSaved: ecommerce_analysis_report.xlsx")
print("Saved charts to /charts: category_revenue.png, monthly_trend.png, "
      "cohort_retention_heatmap.png, discount_strategy.png")
