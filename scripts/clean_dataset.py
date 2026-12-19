
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent.parent

INPUT_PATH = ROOT / "data" / "raw" / "Online_Retail.xlsx"
OUTPUT_DIR = ROOT / "data" / "processed"
REPORT_DIR = ROOT / "reports"

TRANSACTIONS_PATH = OUTPUT_DIR / "cleaned_transactions.csv"
SALES_PATH = OUTPUT_DIR / "sales_transactions.csv"
EXCEPTIONS_PATH = OUTPUT_DIR / "exception_transactions.csv"
REPORT_PATH = REPORT_DIR / "cleaning_report.txt"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    print("Loading original dataset...")
    df = pd.read_excel(INPUT_PATH)

    original_rows = len(df)

    # --------------------------------------------------
    # 1. STANDARDIZE DATA TYPES
    # --------------------------------------------------

    df["InvoiceNo"] = df["InvoiceNo"].astype("string").str.strip()
    df["StockCode"] = df["StockCode"].astype("string").str.strip()
    df["Description"] = df["Description"].astype("string").str.strip()
    df["Country"] = df["Country"].astype("string").str.strip()

    df["InvoiceDate"] = pd.to_datetime(
        df["InvoiceDate"], errors="coerce"
    )

    df["Quantity"] = pd.to_numeric(
        df["Quantity"], errors="coerce"
    )

    df["UnitPrice"] = pd.to_numeric(
        df["UnitPrice"], errors="coerce"
    )

    # --------------------------------------------------
    # 2. REMOVE EXACT DUPLICATE ROWS ONLY
    # --------------------------------------------------

    duplicate_count = int(df.duplicated().sum())
    df = df.drop_duplicates(keep="first").copy()

    # --------------------------------------------------
    # 3. CREATE AUDIT FLAGS
    # --------------------------------------------------

    df["Is_Cancellation"] = (
        df["InvoiceNo"].str.startswith("C", na=False)
    )

    df["Is_Return_or_Negative_Quantity"] = (
        df["Quantity"] < 0
    )

    df["Is_Zero_Price"] = (
        df["UnitPrice"] == 0
    )

    df["Is_Negative_Price"] = (
        df["UnitPrice"] < 0
    )

    df["Has_Missing_CustomerID"] = (
        df["CustomerID"].isna()
    )

    df["Has_Missing_Description"] = (
        df["Description"].isna() |
        df["Description"].eq("")
    )

    # --------------------------------------------------
    # 4. CLASSIFY TRANSACTIONS
    # --------------------------------------------------

    conditions = [
        df["Is_Cancellation"],
        df["Is_Return_or_Negative_Quantity"],
        df["Is_Negative_Price"],
        df["Is_Zero_Price"],
    ]

    categories = [
        "cancellation",
        "return_or_negative_quantity",
        "negative_price_adjustment",
        "zero_price_transaction",
    ]

    df["Transaction_Category"] = np.select(
        conditions,
        categories,
        default="positive_sale_candidate"
    )

    # Signed transaction value:
    # Negative quantities create negative amounts.
    df["Line_Amount"] = (
        df["Quantity"] * df["UnitPrice"]
    ).round(2)

    # --------------------------------------------------
    # 5. CREATE SALES AND EXCEPTION DATASETS
    # --------------------------------------------------

    sales_mask = (
        (df["Quantity"] > 0) &
        (df["UnitPrice"] > 0) &
        (~df["Is_Cancellation"])
    )

    sales_df = df.loc[sales_mask].copy()

    exception_mask = (
        (~sales_mask)
    )

    exceptions_df = df.loc[exception_mask].copy()

    # --------------------------------------------------
    # 6. SAVE OUTPUT FILES
    # --------------------------------------------------

    df.to_csv(TRANSACTIONS_PATH, index=False)
    sales_df.to_csv(SALES_PATH, index=False)
    exceptions_df.to_csv(EXCEPTIONS_PATH, index=False)

    # --------------------------------------------------
    # 7. GENERATE CLEANING REPORT
    # --------------------------------------------------

    report = []

    def add(title, value):
        report.append(
            f"\n{title}\n{'-' * len(title)}\n{value}"
        )

    add(
        "DATASET ROW COUNTS",
        f"Original rows: {original_rows:,}\n"
        f"Exact duplicate rows removed: {duplicate_count:,}\n"
        f"Cleaned transaction rows: {len(df):,}\n"
        f"Sales candidate rows: {len(sales_df):,}\n"
        f"Exception rows: {len(exceptions_df):,}"
    )

    add(
        "TRANSACTION CATEGORY COUNTS",
        df["Transaction_Category"].value_counts().to_string()
    )

    add(
        "QUALITY FLAGS AFTER DEDUPLICATION",
        f"Cancellation records: {df['Is_Cancellation'].sum():,}\n"
        f"Negative quantity records: "
        f"{df['Is_Return_or_Negative_Quantity'].sum():,}\n"
        f"Zero price records: {df['Is_Zero_Price'].sum():,}\n"
        f"Negative price records: {df['Is_Negative_Price'].sum():,}\n"
        f"Missing CustomerID: {df['Has_Missing_CustomerID'].sum():,}\n"
        f"Missing Description: {df['Has_Missing_Description'].sum():,}"
    )

    add(
        "SALES CANDIDATE SUMMARY",
        f"Rows: {len(sales_df):,}\n"
        f"Total quantity: {sales_df['Quantity'].sum():,.0f}\n"
        f"Positive-price sales value: "
        f"{sales_df['Line_Amount'].sum():,.2f}"
    )

    add(
        "VALIDATION CHECKS",
        f"Null invoice dates: {df['InvoiceDate'].isna().sum():,}\n"
        f"Null quantities: {df['Quantity'].isna().sum():,}\n"
        f"Null unit prices: {df['UnitPrice'].isna().sum():,}\n"
        f"Remaining exact duplicates: {df.duplicated().sum():,}"
    )

    report_text = "\n".join(report)
    REPORT_PATH.write_text(report_text, encoding="utf-8")

    print(report_text)
    print("\nFiles saved successfully:")
    print(TRANSACTIONS_PATH)
    print(SALES_PATH)
    print(EXCEPTIONS_PATH)
    print(REPORT_PATH)


if __name__ == "__main__":
    main()
