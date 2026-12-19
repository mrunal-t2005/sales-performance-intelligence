
import pandas as pd
from pathlib import Path

print("\nTRANSACTION CLASSIFICATION")
print("=" * 65)

INPUT_PATH = Path("data/processed/cleaned_transactions.csv")
OUTPUT_PATH = Path("data/processed/classified_transactions.csv")
REPORT_PATH = Path("reports/transaction_classification_report.txt")

df = pd.read_csv(INPUT_PATH)

# Standardize fields
df["StockCode"] = df["StockCode"].astype(str).str.strip()
df["InvoiceNo"] = df["InvoiceNo"].astype(str).str.strip()
df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")
df["Line_Amount"] = df["Quantity"] * df["UnitPrice"]

# --------------------------------------------------
# 1. CLASSIFY ITEM TYPES
# --------------------------------------------------

special_codes = {
    "POST": "shipping_charge",
    "DOT": "shipping_charge",
    "C2": "shipping_charge",
    "D": "discount",
    "M": "manual_adjustment",
    "S": "sample",
    "BANK CHARGES": "financial_adjustment",
    "AMAZONFEE": "platform_fee",
    "CRUK": "commission",
    "B": "bad_debt_adjustment",
}

def classify_item(row):
    code = row["StockCode"].upper()
    description = str(row.get("Description", "")).strip().upper()

    if code in special_codes:
        return special_codes[code]

    if code.startswith("GIFT_"):
        return "gift_voucher"

    if code.startswith("DCGS"):
        return "product"

    if code == "PADS":
        return "product"

    if code == "M":
        return "manual_adjustment"

    if pd.Series([code]).str.fullmatch(r"\d+[A-Z]*").iloc[0]:
        return "product"

    return "unclassified_review"

df["Item_Category"] = df.apply(classify_item, axis=1)

# --------------------------------------------------
# 2. CLASSIFY TRANSACTION STATUS
# --------------------------------------------------

def classify_status(row):
    invoice = row["InvoiceNo"].upper()

    if invoice.startswith("C"):
        return "cancellation"

    if row["Quantity"] < 0:
        return "return_or_negative_quantity"

    if row["UnitPrice"] < 0:
        return "negative_price_adjustment"

    if row["UnitPrice"] == 0:
        return "zero_price_transaction"

    if row["Quantity"] > 0 and row["UnitPrice"] > 0:
        return "positive_transaction"

    return "other_review"

df["Transaction_Status"] = df.apply(classify_status, axis=1)

# --------------------------------------------------
# 3. ASSIGN REVENUE TREATMENT
# --------------------------------------------------

revenue_treatment = {
    "product": "merchandise",
    "shipping_charge": "shipping",
    "discount": "discount_adjustment",
    "manual_adjustment": "manual_review",
    "sample": "exclude_from_merchandise_sales",
    "financial_adjustment": "financial_review",
    "platform_fee": "platform_fee_review",
    "commission": "commission_review",
    "bad_debt_adjustment": "financial_review",
    "gift_voucher": "voucher_review",
    "unclassified_review": "manual_review",
}

df["Revenue_Treatment"] = df["Item_Category"].map(
    revenue_treatment
).fillna("manual_review")

# A merchandise sales candidate must be a positive product transaction.
df["Merchandise_Sales_Candidate"] = (
    (df["Item_Category"] == "product") &
    (df["Transaction_Status"] == "positive_transaction")
)

# Keep returns separately so they can reduce merchandise sales later.
df["Merchandise_Return_Candidate"] = (
    (df["Item_Category"] == "product") &
    (df["Transaction_Status"] == "return_or_negative_quantity")
)

# --------------------------------------------------
# 4. SAVE CLASSIFIED DATASET
# --------------------------------------------------

OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)

df.to_csv(OUTPUT_PATH, index=False)

# --------------------------------------------------
# 5. GENERATE SUMMARY REPORT
# --------------------------------------------------

category_summary = (
    df.groupby("Item_Category")
    .agg(
        Rows=("InvoiceNo", "size"),
        Unique_Invoices=("InvoiceNo", "nunique"),
        Quantity=("Quantity", "sum"),
        Transaction_Value=("Line_Amount", "sum")
    )
    .sort_values("Rows", ascending=False)
)

status_summary = (
    df.groupby("Transaction_Status")
    .agg(
        Rows=("InvoiceNo", "size"),
        Transaction_Value=("Line_Amount", "sum")
    )
    .sort_values("Rows", ascending=False)
)

with open(REPORT_PATH, "w", encoding="utf-8") as f:
    f.write("TRANSACTION CLASSIFICATION REPORT\n")
    f.write("=" * 65 + "\n\n")

    f.write(f"Total rows classified: {len(df):,}\n\n")

    f.write("ITEM CATEGORY SUMMARY\n")
    f.write("-" * 65 + "\n")
    f.write(category_summary.to_string())
    f.write("\n\n")

    f.write("TRANSACTION STATUS SUMMARY\n")
    f.write("-" * 65 + "\n")
    f.write(status_summary.to_string())
    f.write("\n\n")

    f.write("MERCHANDISE SALES CANDIDATES\n")
    f.write("-" * 65 + "\n")
    f.write(
        f"Rows: {df['Merchandise_Sales_Candidate'].sum():,}\n"
    )
    f.write(
        "Value: "
        f"{df.loc[df['Merchandise_Sales_Candidate'], 'Line_Amount'].sum():,.2f}\n\n"
    )

    f.write("MERCHANDISE RETURN CANDIDATES\n")
    f.write("-" * 65 + "\n")
    f.write(
        f"Rows: {df['Merchandise_Return_Candidate'].sum():,}\n"
    )
    f.write(
        "Value: "
        f"{df.loc[df['Merchandise_Return_Candidate'], 'Line_Amount'].sum():,.2f}\n\n"
    )

    f.write("UNCLASSIFIED CODES REQUIRING REVIEW\n")
    f.write("-" * 65 + "\n")

    unknown = df[df["Item_Category"] == "unclassified_review"]

    if len(unknown):
        f.write(
            unknown.groupby(["StockCode", "Description"])
            .size()
            .sort_values(ascending=False)
            .to_string()
        )
    else:
        f.write("No unclassified codes found.")

print("Classification completed.")
print(f"Total rows: {len(df):,}")
print("\nItem categories:")
print(category_summary)
print("\nTransaction statuses:")
print(status_summary)
print(f"\nClassified dataset: {OUTPUT_PATH}")
print(f"Report saved: {REPORT_PATH}")
