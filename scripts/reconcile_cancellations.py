
import pandas as pd
from pathlib import Path

INPUT = Path("data/processed/classified_transactions.csv")
OUTPUT = Path("data/processed/cancellation_reconciliation.csv")
REPORT = Path("reports/cancellation_reconciliation.txt")

df = pd.read_csv(INPUT)

df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], errors="coerce")
df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")
df["CustomerID"] = pd.to_numeric(df["CustomerID"], errors="coerce")
df["Line_Amount"] = df["Quantity"] * df["UnitPrice"]

# Restrict matching to actual product transactions.
products = df[df["Item_Category"] == "product"].copy()

# Positive product sales.
sales = products[
    (products["Transaction_Status"] == "positive_transaction")
    & (products["Quantity"] > 0)
    & products["CustomerID"].notna()
].copy()

# Negative-quantity cancellation product lines.
cancellations = products[
    products["InvoiceNo"].astype(str).str.startswith("C")
    & (products["Quantity"] < 0)
    & products["CustomerID"].notna()
].copy()

# Round prices to two decimal places for matching.
sales["Match_Price"] = sales["UnitPrice"].round(2)
cancellations["Match_Price"] = cancellations["UnitPrice"].round(2)

keys = ["CustomerID", "StockCode", "Match_Price"]

# Create chronological events.
sales_events = sales[
    keys + ["InvoiceDate", "InvoiceNo", "Quantity"]
].copy()
sales_events["Event_Type"] = "sale"
sales_events["Event_Quantity"] = sales_events["Quantity"]

cancel_events = cancellations[
    keys + ["InvoiceDate", "InvoiceNo", "Quantity", "Line_Amount"]
].copy()
cancel_events["Event_Type"] = "cancellation"
cancel_events["Event_Quantity"] = cancel_events["Quantity"].abs()

events = pd.concat(
    [sales_events, cancel_events],
    ignore_index=True
)

events = events.dropna(subset=["InvoiceDate"])

# Sales are processed before cancellations if timestamps are identical.
events["Event_Order"] = events["Event_Type"].map(
    {"sale": 0, "cancellation": 1}
)

events = events.sort_values(
    keys + ["InvoiceDate", "Event_Order"]
)

results = []

# Maintain the remaining previously purchased quantity
# separately for each customer/product/price combination.
for group_key, group in events.groupby(keys, sort=False):

    available_quantity = 0.0

    for _, row in group.iterrows():

        if row["Event_Type"] == "sale":
            available_quantity += row["Event_Quantity"]
            continue

        cancelled_quantity = row["Event_Quantity"]

        matched_quantity = min(
            available_quantity,
            cancelled_quantity
        )

        unmatched_quantity = cancelled_quantity - matched_quantity

        available_quantity -= matched_quantity

        if unmatched_quantity < 0.000001:
            status = "fully_matched"
        elif matched_quantity > 0:
            status = "partially_matched"
        else:
            status = "unmatched"

        results.append({
            "Cancellation_Invoice": row["InvoiceNo"],
            "Cancellation_Date": row["InvoiceDate"],
            "CustomerID": row["CustomerID"],
            "StockCode": row["StockCode"],
            "UnitPrice": row["Match_Price"],
            "Cancellation_Quantity": cancelled_quantity,
            "Matched_Quantity": matched_quantity,
            "Unmatched_Quantity": unmatched_quantity,
            "Matched_Value": matched_quantity * row["Match_Price"],
            "Unmatched_Value": unmatched_quantity * row["Match_Price"],
            "Reconciliation_Status": status
        })

result = pd.DataFrame(results)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
REPORT.parent.mkdir(parents=True, exist_ok=True)

result.to_csv(OUTPUT, index=False)

if not result.empty:
    summary = result.groupby("Reconciliation_Status").agg(
        Cancellation_Lines=("Cancellation_Invoice", "size"),
        Cancellation_Quantity=("Cancellation_Quantity", "sum"),
        Matched_Quantity=("Matched_Quantity", "sum"),
        Unmatched_Quantity=("Unmatched_Quantity", "sum"),
        Matched_Value=("Matched_Value", "sum"),
        Unmatched_Value=("Unmatched_Value", "sum")
    )
else:
    summary = pd.DataFrame()

with open(REPORT, "w", encoding="utf-8") as f:
    f.write("CHRONOLOGICAL CANCELLATION RECONCILIATION\n")
    f.write("=" * 70 + "\n\n")

    f.write(f"Positive product sale rows: {len(sales):,}\n")
    f.write(f"Cancellation product rows: {len(cancellations):,}\n")
    f.write(f"Cancellation lines evaluated: {len(result):,}\n\n")

    f.write("RECONCILIATION SUMMARY\n")
    f.write("-" * 70 + "\n")
    f.write(summary.to_string() if not summary.empty else "No matching records.")
    f.write("\n\n")

    f.write("SAMPLE UNMATCHED OR PARTIAL CANCELLATIONS\n")
    f.write("-" * 70 + "\n")

    if not result.empty:
        exceptions = result[
            result["Reconciliation_Status"] != "fully_matched"
        ]
        f.write(exceptions.head(40).to_string(index=False))

    f.write(
        "\n\nNOTE: Matching uses customer, product, exact rounded price "
        "and chronological quantity availability. It is an analytical "
        "diagnostic, not proof of the original invoice or final accounting revenue."
    )

print("Chronological cancellation reconciliation completed.")
print("\n", summary)
print(f"\nReport: {REPORT.resolve()}")
print(f"Details: {OUTPUT.resolve()}")
