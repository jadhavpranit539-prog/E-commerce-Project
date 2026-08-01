"""
Generates a realistic, intentionally-messy e-commerce transactions dataset
(so the SQL/Python 'data cleaning' step in the project has real work to do).
"""
import numpy as np
import pandas as pd
from faker import Faker
import random

fake = Faker()
Faker.seed(42)
np.random.seed(42)
random.seed(42)

N_CUSTOMERS = 15000
N_ROWS = 52500  # a few % will be dropped/cleaned -> lands us at 50,000+ clean rows

# ---------------------------------------------------------------
# 1. Customers master (for cohort / retention analysis later)
# ---------------------------------------------------------------
segments = ["New", "Returning", "VIP"]
seg_weights = [0.45, 0.40, 0.15]

customers = pd.DataFrame({
    "customer_id": [f"CUST{i:05d}" for i in range(1, N_CUSTOMERS + 1)],
    "customer_name": [fake.name() for _ in range(N_CUSTOMERS)],
    "signup_date": pd.to_datetime(
        np.random.choice(pd.date_range("2022-01-01", "2024-10-01"), N_CUSTOMERS)
    ),
    "region": np.random.choice(
        ["North", "South", "East", "West", "Central"], N_CUSTOMERS,
        p=[0.24, 0.26, 0.18, 0.22, 0.10]
    ),
    "segment": np.random.choice(segments, N_CUSTOMERS, p=seg_weights),
})

# ---------------------------------------------------------------
# 2. Products (category revenue skewed so Electronics ~23% share)
# ---------------------------------------------------------------
categories = {
    "Electronics":      {"weight": 0.095, "price_range": (800, 16000)},
    "Fashion":          {"weight": 0.24, "price_range": (299, 4500)},
    "Home & Kitchen":   {"weight": 0.18, "price_range": (199, 9000)},
    "Beauty & Personal Care": {"weight": 0.16, "price_range": (99, 2500)},
    "Sports & Fitness": {"weight": 0.11, "price_range": (250, 8000)},
    "Books":            {"weight": 0.09, "price_range": (99, 1200)},
    "Grocery":          {"weight": 0.11, "price_range": (49, 2000)},
}
cat_names = list(categories.keys())
cat_weights = [categories[c]["weight"] for c in cat_names]

product_catalog = []
for cat, meta in categories.items():
    n_products = random.randint(15, 30)
    for i in range(n_products):
        lo, hi = meta["price_range"]
        product_catalog.append({
            "product_name": f"{cat.split(' ')[0]} Item {i+1}",
            "category": cat,
            "base_price": round(np.random.uniform(lo, hi), 2)
        })
product_catalog = pd.DataFrame(product_catalog)

# ---------------------------------------------------------------
# 3. Transactions with seasonality (festive/holiday spikes)
# ---------------------------------------------------------------
date_range = pd.date_range("2023-01-01", "2024-12-31")

# weight days: spikes around Nov (Diwali/Black Friday) and Dec (holiday), dip in Feb
day_weights = []
for d in date_range:
    w = 1.0
    if d.month == 11:
        w *= 2.4
    if d.month == 12:
        w *= 2.0
    if d.month == 2:
        w *= 0.7
    if d.weekday() >= 5:  # weekend bump
        w *= 1.3
    day_weights.append(w)
day_weights = np.array(day_weights) / sum(day_weights)

payment_methods = ["Credit Card", "Debit Card", "UPI", "Net Banking", "Cash on Delivery", "Wallet"]
pm_weights = [0.22, 0.15, 0.30, 0.08, 0.15, 0.10]

order_status = ["Delivered", "Returned", "Cancelled"]
status_weights = [0.86, 0.09, 0.05]

# ---- realistic purchase-frequency per customer (drives realistic retention %) ----
def orders_for_segment(seg):
    if seg == "New":
        return np.random.choice([1, 2], p=[0.82, 0.18])
    if seg == "Returning":
        return np.random.choice(range(2, 7), p=[0.34, 0.28, 0.18, 0.12, 0.08])
    return np.random.choice(range(5, 15), p=np.array([1 / 10] * 10))  # VIP

day_weights_arr = day_weights  # precomputed seasonality weights over date_range

rows = []
order_counter = 100000
for _, cust in customers.iterrows():
    n_orders = orders_for_segment(cust["segment"])
    valid_dates_mask = date_range >= cust["signup_date"]
    valid_dates = date_range[valid_dates_mask]
    valid_weights = day_weights_arr[valid_dates_mask]
    if len(valid_dates) == 0 or valid_weights.sum() == 0:
        continue
    valid_weights = valid_weights / valid_weights.sum()
    cust_order_dates = np.random.choice(valid_dates, size=n_orders, p=valid_weights, replace=True)

    for od in cust_order_dates:
        prod = product_catalog.sample(1, weights=[categories[c]["weight"] for c in product_catalog["category"]]).iloc[0]
        qty = np.random.choice([1, 2, 3, 4, 5], p=[0.55, 0.25, 0.10, 0.06, 0.04])
        price = prod["base_price"] * np.random.uniform(0.95, 1.05)
        discount_pct = np.random.choice([0, 5, 10, 15, 20, 25, 30], p=[0.35, 0.15, 0.15, 0.15, 0.10, 0.06, 0.04])

        rows.append({
            "order_id": f"ORD{order_counter}",
            "order_date": pd.Timestamp(od),
            "customer_id": cust["customer_id"],
            "region": cust["region"],
            "product_name": prod["product_name"],
            "category": prod["category"],
            "quantity": qty,
            "unit_price": round(price, 2),
            "discount_pct": discount_pct,
            "payment_method": np.random.choice(payment_methods, p=pm_weights),
            "order_status": np.random.choice(order_status, p=status_weights),
        })
        order_counter += 1

df = pd.DataFrame(rows)
# top up with extra orders (if needed) to comfortably clear 50,000+ after later cleaning
while len(df) < N_ROWS:
    extra_cust = customers.sample(1).iloc[0]
    prod = product_catalog.sample(1, weights=[categories[c]["weight"] for c in product_catalog["category"]]).iloc[0]
    valid_dates_mask = date_range >= extra_cust["signup_date"]
    valid_dates = date_range[valid_dates_mask]
    valid_weights = day_weights_arr[valid_dates_mask]
    if len(valid_dates) == 0 or valid_weights.sum() == 0:
        continue
    valid_weights = valid_weights / valid_weights.sum()
    od = np.random.choice(valid_dates, p=valid_weights)
    qty = np.random.choice([1, 2, 3, 4, 5], p=[0.55, 0.25, 0.10, 0.06, 0.04])
    price = prod["base_price"] * np.random.uniform(0.95, 1.05)
    discount_pct = np.random.choice([0, 5, 10, 15, 20, 25, 30], p=[0.35, 0.15, 0.15, 0.15, 0.10, 0.06, 0.04])
    df.loc[len(df)] = {
        "order_id": f"ORD{order_counter}",
        "order_date": pd.Timestamp(od),
        "customer_id": extra_cust["customer_id"],
        "region": extra_cust["region"],
        "product_name": prod["product_name"],
        "category": prod["category"],
        "quantity": qty,
        "unit_price": round(price, 2),
        "discount_pct": discount_pct,
        "payment_method": np.random.choice(payment_methods, p=pm_weights),
        "order_status": np.random.choice(order_status, p=status_weights),
    }
    order_counter += 1
df["revenue"] = (df["quantity"] * df["unit_price"] * (1 - df["discount_pct"] / 100)).round(2)

# ---------------------------------------------------------------
# 4. Inject realistic "messiness" -> gives the cleaning step a purpose
# ---------------------------------------------------------------
# a) duplicate rows (~1.5%)
dupes = df.sample(frac=0.015, random_state=1)
df = pd.concat([df, dupes], ignore_index=True)

# b) some nulls in customer_id / region (~1%)
null_idx = df.sample(frac=0.01, random_state=2).index
df.loc[null_idx, "customer_id"] = None

# c) inconsistent category text casing / whitespace (~4%)
messy_idx = df.sample(frac=0.04, random_state=3).index
def mess_up(cat):
    choice = random.choice(["upper", "lower", "space"])
    if choice == "upper":
        return cat.upper()
    if choice == "lower":
        return cat.lower()
    return f" {cat} "
df.loc[messy_idx, "category"] = df.loc[messy_idx, "category"].apply(mess_up)

# d) a few negative/zero quantity data-entry errors (~0.3%)
bad_qty_idx = df.sample(frac=0.003, random_state=4).index
df.loc[bad_qty_idx, "quantity"] = -1

# e) a few extreme price outliers (~0.2%)
outlier_idx = df.sample(frac=0.002, random_state=5).index
df.loc[outlier_idx, "unit_price"] = df.loc[outlier_idx, "unit_price"] * 50

# recompute revenue after injecting messiness (so revenue matches raw fields, incl. errors)
df["revenue"] = (df["quantity"] * df["unit_price"] * (1 - df["discount_pct"] / 100)).round(2)

# shuffle rows
df = df.sample(frac=1, random_state=7).reset_index(drop=True)

df.to_csv("raw_transactions.csv", index=False)
customers.to_csv("customers.csv", index=False)

print(f"raw_transactions.csv -> {len(df):,} rows")
print(f"customers.csv        -> {len(customers):,} rows")
print(df.head(3).to_string())
