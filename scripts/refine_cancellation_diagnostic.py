
import pandas as pd
from pathlib import Path
from collections import defaultdict

print("\nREFINED CANCELLATION REMAINING-QUANTITY DIAGNOSTIC")
print("=" * 70)

# --------------------------------------------------
# 1. PATHS
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_PATH = BASE_DIR / "data/processed/classified_transactions.csv"
RECON_PATH = BASE_DIR / "data/processed/cancellation_reconciliation.csv"

OUTPUT_PATH = BASE_DIR / "data/processed/refined_cancellation_diagnostic.csv"
REPORT_PATH = BASE_DIR / "reports/refined_cancellation_diagnostic.txt"

# --------------------------------------------------
# 2. LOAD DATA
# --------------------------------------------------

df = pd.read_csv(INPUT_PATH)
recon = pd.read_csv(RECON_PATH)

df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], errors="coerce")
df["CustomerID"] = pd.to_numeric(df["CustomerID"], errors="coerce")
df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")

df["StockCode"] = df["StockCode"].astype(str).str.strip()
df["InvoiceNo"] = df["InvoiceNo"].astype(str).str.strip()
df["Price_Key"] = df["UnitPrice"].round(2)

# --------------------------------------------------
# 3. SELECT SALES AND CANCELLATIONS
# --------------------------------------------------

sales = df[
    (df["Item_Category"] == "product")
    & (df["Transaction_Status"] == "positive_transaction")
    & (df["Quantity"] > 0)
    & df["CustomerID"].notna()
    & df["InvoiceDate"].notna()
    & df["Price_Key"].notna()
].copy()

cancellations = df[
    (df["Item_Category"] == "product")
    & (df["InvoiceNo"].str.startswith("C"))
    & (df["Quantity"] < 0)
    & df["CustomerID"].notna()
    & df["InvoiceDate"].notna()
    & df["Price_Key"].notna()
].copy()

# --------------------------------------------------
# 4. PRECOMPUTE SALES LOOKUPS
# --------------------------------------------------

total_sales_quantity = defaultdict(float)
all_prices = defaultdict(set)

for row in sales.itertuples(index=False):
    customer = float(row.CustomerID)
    stock = str(row.StockCode)
    price = round(float(row.Price_Key), 2)
    quantity = float(row.Quantity)

    key = (customer, stock, price)
    broad_key = (customer, stock)

    total_sales_quantity[key] += quantity
    all_prices[broad_key].add(price)

# --------------------------------------------------
# 5. CREATE CHRONOLOGICAL EVENT LEDGER
# --------------------------------------------------

sales_events = sales[
    ["InvoiceDate", "CustomerID", "StockCode", "Price_Key", "Quantity"]
].copy()

sales_events["Event_Type"] = "sale"
sales_events["Event_Order"] = 0
sales_events["InvoiceNo"] = ""

cancel_events = cancellations[
    ["InvoiceDate", "CustomerID", "StockCode", "Price_Key",
     "Quantity", "InvoiceNo"]
].copy()

cancel_events["Event_Type"] = "cancellation"
cancel_events["Event_Order"] = 1

events = pd.concat(
    [sales_events, cancel_events],
    ignore_index=True
)

events = events.sort_values(
    ["InvoiceDate", "Event_Order"],
    kind="stable"
)

available_quantity = defaultdict(float)
cumulative_sales = defaultdict(float)
prior_prices = defaultdict(set)

diagnostic_rows = []

# --------------------------------------------------
# 6. REPLAY SALES AND CANCELLATIONS
# --------------------------------------------------

for row in events.itertuples(index=False):

    customer = float(row.CustomerID)
    stock = str(row.StockCode)
    price = round(float(row.Price_Key), 2)

    key = (customer, stock, price)
    broad_key = (customer, stock)

    quantity = float(row.Quantity)

    if row.Event_Type == "sale":

        available_quantity[key] += quantity
        cumulative_sales[key] += quantity
        prior_prices[broad_key].add(price)

        continue

    # Cancellation event
    requested_quantity = abs(quantity)

    available_before = available_quantity[key]
    prior_sales_total = cumulative_sales[key]

    matched_quantity = min(
        requested_quantity,
        available_before
    )

    unmatched_quantity = max(
        requested_quantity - matched_quantity,
        0
    )

    # Consume only previously available quantity.
    available_quantity[key] -= matched_quantity

    if unmatched_quantity <= 0:
        continue

    # Sales strictly after this cancellation.
    future_quantity = max(
        total_sales_quantity[key] - prior_sales_total,
        0
    )

    other_prices = all_prices.get(
        broad_key, set()
    ) - {price}

    has_prior_other_price = any(
        previous_price != price
        for previous_price in prior_prices.get(broad_key, set())
    )

    # --------------------------------------------------
    # 7. CLASSIFY UNMATCHED QUANTITY
    # --------------------------------------------------

    if prior_sales_total > 0 and available_before > 0:
        category = "earlier_sale_insufficient_quantity"

    elif prior_sales_total > 0 and available_before <= 0:
        category = "earlier_sale_quantity_exhausted"

    elif future_quantity > 0:
        category = "future_sale_only"

    elif has_prior_other_price:
        category = "earlier_sale_different_price"

    elif other_prices:
        category = "possible_price_mismatch"

    else:
        category = "no_matching_sale_found"

    diagnostic_rows.append({
        "Cancellation_Invoice": row.InvoiceNo,
        "Cancellation_Date": row.InvoiceDate,
        "CustomerID": customer,
        "StockCode": stock,
        "UnitPrice": price,
        "Requested_Cancellation_Quantity": requested_quantity,
        "Available_Quantity_Before_Cancellation": available_before,
        "Prior_Same_Price_Sales_Quantity": prior_sales_total,
        "Matched_Quantity": matched_quantity,
        "Unmatched_Quantity": unmatched_quantity,
        "Unmatched_Value": unmatched_quantity * price,
        "Future_Same_Price_Sale_Quantity": future_quantity,
        "Diagnostic_Category": category
    })

# --------------------------------------------------
# 8. SAVE DIAGNOSTIC
# --------------------------------------------------

diagnostic = pd.DataFrame(diagnostic_rows)

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

diagnostic.to_csv(OUTPUT_PATH, index=False)

# --------------------------------------------------
# 9. VALIDATE AGAINST ORIGINAL RECONCILIATION
# --------------------------------------------------

expected = recon[
    recon["Unmatched_Quantity"].fillna(0) > 0
]

expected_lines = len(expected)
expected_quantity = expected["Unmatched_Quantity"].sum()

actual_lines = len(diagnostic)
actual_quantity = diagnostic["Unmatched_Quantity"].sum()

print("\nRECONCILIATION VALIDATION")
print("-" * 70)
print("Expected unmatched lines:", expected_lines)
print("Diagnostic unmatched lines:", actual_lines)
print("Expected unmatched quantity:", expected_quantity)
print("Diagnostic unmatched quantity:", actual_quantity)

if (
    actual_lines != expected_lines
    or abs(actual_quantity - expected_quantity) > 0.001
):
    raise ValueError(
        "Validation failed. Investigate before using this diagnostic."
    )

print("Validation: PASSED")

# --------------------------------------------------
# 10. SUMMARY
# --------------------------------------------------

summary = diagnostic.groupby(
    "Diagnostic_Category"
).agg(
    Cancellation_Lines=("Cancellation_Invoice", "count"),
    Unmatched_Quantity=("Unmatched_Quantity", "sum"),
    Unmatched_Value=("Unmatched_Value", "sum")
).sort_values(
    "Cancellation_Lines",
    ascending=False
)

report = [
    "REFINED CANCELLATION REMAINING-QUANTITY DIAGNOSTIC",
    "=" * 70,
    f"Original cancellation product lines: {len(cancellations):,}",
    f"Lines with unmatched quantity: {actual_lines:,}",
    f"Total unmatched quantity: {actual_quantity:,.0f}",
    "",
    "DIAGNOSTIC CLASSIFICATION",
    "-" * 70,
    summary.to_string(),
    "",
    "CATEGORY DEFINITIONS",
    "-" * 70,
    "earlier_sale_insufficient_quantity:",
    "Earlier same-price sales exist, but remaining available",
    "quantity is smaller than the cancellation quantity.",
    "",
    "earlier_sale_quantity_exhausted:",
    "Earlier same-price sales exist, but their available quantity",
    "has already been consumed by previous cancellations.",
    "",
    "future_sale_only:",
    "No earlier same-price sale exists, but a later same-price sale",
    "is present in the dataset.",
    "",
    "earlier_sale_different_price:",
    "An earlier sale of the same product exists at another price.",
    "",
    "possible_price_mismatch:",
    "A sale of the same product exists at another price, but not",
    "before the cancellation date.",
    "",
    "no_matching_sale_found:",
    "No sale of the same product for the customer was found.",
    "",
    "METHODOLOGICAL LIMITATION",
    "-" * 70,
    "These categories are diagnostic indicators, not proof of",
    "original invoice relationships. Matching uses customer,",
    "product, price and chronology.",
    "Future sales are never used as valid cancellation matches.",
    "These results are not verified accounting records."
]

REPORT_PATH.write_text(
    "\n".join(report),
    encoding="utf-8"
)

print("\nREFINED DIAGNOSTIC SUMMARY")
print("-" * 70)
print(summary.to_string())

print("\nOUTPUT FILES")
print(OUTPUT_PATH)
print(REPORT_PATH)

print("\nRefined diagnostic completed successfully.")
