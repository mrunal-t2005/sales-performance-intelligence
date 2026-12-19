
import pandas as pd
from pathlib import Path
from collections import defaultdict

print("\nUNMATCHED CANCELLATION DIAGNOSTIC")
print("=" * 65)

# --------------------------------------------------
# 1. PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

CLASSIFIED_PATH = BASE_DIR / "data/processed/classified_transactions.csv"
RECON_PATH = BASE_DIR / "data/processed/cancellation_reconciliation.csv"

OUTPUT_PATH = BASE_DIR / "data/processed/unmatched_cancellation_diagnostic.csv"
REPORT_PATH = BASE_DIR / "reports/unmatched_cancellation_diagnostic.txt"

# --------------------------------------------------
# 2. LOAD DATA
# --------------------------------------------------

transactions = pd.read_csv(CLASSIFIED_PATH)
recon = pd.read_csv(RECON_PATH)

transactions["InvoiceDate"] = pd.to_datetime(
    transactions["InvoiceDate"], errors="coerce"
)

recon["Cancellation_Date"] = pd.to_datetime(
    recon["Cancellation_Date"], errors="coerce"
)

for df in [transactions, recon]:
    df["CustomerID"] = pd.to_numeric(df["CustomerID"], errors="coerce")
    df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")

transactions["Quantity"] = pd.to_numeric(
    transactions["Quantity"], errors="coerce"
)

recon["Unmatched_Quantity"] = pd.to_numeric(
    recon["Unmatched_Quantity"], errors="coerce"
)

# Normalize matching fields
transactions["StockCode"] = transactions["StockCode"].astype(str).str.strip()
recon["StockCode"] = recon["StockCode"].astype(str).str.strip()

transactions["Price_Key"] = transactions["UnitPrice"].round(2)
recon["Price_Key"] = recon["UnitPrice"].round(2)

# --------------------------------------------------
# 3. SELECT POSITIVE PRODUCT SALES
# --------------------------------------------------

sales = transactions[
    (transactions["Item_Category"] == "product")
    & (transactions["Transaction_Status"] == "positive_transaction")
    & (transactions["Quantity"] > 0)
    & transactions["CustomerID"].notna()
    & transactions["InvoiceDate"].notna()
    & transactions["Price_Key"].notna()
].copy()

# --------------------------------------------------
# 4. BUILD SALES LOOKUP
# --------------------------------------------------

sales_by_key = defaultdict(list)
sales_by_customer_product = defaultdict(list)

for row in sales.itertuples(index=False):
    customer = float(row.CustomerID)
    stock = str(row.StockCode)
    price = round(float(row.UnitPrice), 2)
    date = row.InvoiceDate
    quantity = float(row.Quantity)

    key = (customer, stock, price)
    broad_key = (customer, stock)

    sales_by_key[key].append((date, quantity))
    sales_by_customer_product[broad_key].append((date, price, quantity))

# Sort chronologically
for key in sales_by_key:
    sales_by_key[key].sort(key=lambda x: x[0])

for key in sales_by_customer_product:
    sales_by_customer_product[key].sort(key=lambda x: x[0])

# --------------------------------------------------
# 5. SELECT LINES WITH UNMATCHED QUANTITY
# --------------------------------------------------

unmatched = recon[
    recon["Unmatched_Quantity"].fillna(0) > 0
].copy()

results = []

# --------------------------------------------------
# 6. CLASSIFY UNMATCHED QUANTITIES
# --------------------------------------------------

for row in unmatched.itertuples(index=False):

    customer = float(row.CustomerID)
    stock = str(row.StockCode)
    price = round(float(row.UnitPrice), 2)
    cancellation_date = row.Cancellation_Date

    key = (customer, stock, price)
    broad_key = (customer, stock)

    exact_sales = sales_by_key.get(key, [])

    prior_quantity = sum(
        quantity
        for date, quantity in exact_sales
        if date <= cancellation_date
    )

    future_quantity = sum(
        quantity
        for date, quantity in exact_sales
        if date > cancellation_date
    )

    other_price_sales = sales_by_customer_product.get(
        broad_key, []
    )

    other_price_count = sum(
        1 for date, sale_price, quantity in other_price_sales
        if round(sale_price, 2) != price
    )

    if prior_quantity > 0:
        category = "earlier_sales_exist"

    elif future_quantity > 0:
        category = "future_sale_only"

    elif other_price_count > 0:
        category = "possible_price_mismatch"

    else:
        category = "no_matching_sale_found"

    results.append({
        "Cancellation_Invoice": row.Cancellation_Invoice,
        "Cancellation_Date": cancellation_date,
        "CustomerID": customer,
        "StockCode": stock,
        "UnitPrice": price,
        "Unmatched_Quantity": row.Unmatched_Quantity,
        "Unmatched_Value": row.Unmatched_Value,
        "Prior_Same_Price_Sale_Quantity": prior_quantity,
        "Future_Same_Price_Sale_Quantity": future_quantity,
        "Other_Price_Sale_Count": other_price_count,
        "Diagnostic_Category": category
    })

# --------------------------------------------------
# 7. SAVE DIAGNOSTIC DATA
# --------------------------------------------------

diagnostic = pd.DataFrame(results)

diagnostic.to_csv(OUTPUT_PATH, index=False)

# --------------------------------------------------
# 8. SUMMARY
# --------------------------------------------------

summary = diagnostic.groupby(
    "Diagnostic_Category"
).agg(
    Cancellation_Lines=("Cancellation_Invoice", "count"),
    Unmatched_Quantity=("Unmatched_Quantity", "sum"),
    Unmatched_Value=("Unmatched_Value", "sum")
).sort_values(
    "Cancellation_Lines", ascending=False
)

report = []

report.append("UNMATCHED CANCELLATION DIAGNOSTIC REPORT")
report.append("=" * 65)
report.append(f"Total reconciliation lines: {len(recon):,}")
report.append(f"Lines with unmatched quantity: {len(diagnostic):,}")
report.append("")
report.append("DIAGNOSTIC CLASSIFICATION")
report.append("-" * 65)
report.append(summary.to_string())
report.append("")

report.append("CATEGORY DEFINITIONS")
report.append("-" * 65)
report.append(
    "earlier_sales_exist: Same customer, product and price have "
    "a recorded sale on or before the cancellation date."
)
report.append(
    "future_sale_only: No earlier same-price sale exists, but a "
    "same-price sale appears after the cancellation."
)
report.append(
    "possible_price_mismatch: No same-price sale exists, but the "
    "customer has purchased the product at another price."
)
report.append(
    "no_matching_sale_found: No same-customer product sale was "
    "found at the same or another price."
)
report.append("")
report.append(
    "IMPORTANT: These categories are diagnostic indicators, "
    "not proof of original invoice relationships."
)
report.append(
    "Future sales are never treated as valid cancellation matches."
)

REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

REPORT_PATH.write_text("\n".join(report), encoding="utf-8")

print("\nDIAGNOSTIC SUMMARY")
print("-" * 65)
print(summary.to_string())

print("\nOUTPUT FILES")
print(OUTPUT_PATH)
print(REPORT_PATH)

print("\nDiagnostic completed successfully.")
