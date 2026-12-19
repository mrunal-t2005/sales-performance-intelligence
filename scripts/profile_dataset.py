
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INPUT_PATH = PROJECT_ROOT / "data" / "raw" / "Online_Retail.xlsx"
REPORT_DIR = PROJECT_ROOT / "reports"
REPORT_PATH = REPORT_DIR / "dataset_profile.txt"

def main():
    if not INPUT_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {INPUT_PATH}")

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_excel(INPUT_PATH)

    # Convert fields for reliable profiling
    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"], errors="coerce")
    df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce")
    df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")

    lines = []

    def add(title, value):
        lines.append(f"\n{title}\n{'-' * len(title)}\n{value}")

    add("DATASET OVERVIEW", f"Rows: {len(df):,}\nColumns: {len(df.columns)}")
    add("COLUMN DATA TYPES", df.dtypes.to_string())
    add("MISSING VALUES", df.isna().sum().to_string())
    add("MISSING VALUE PERCENTAGES",
        (df.isna().mean() * 100).round(2).astype(str).add("%").to_string())

    add("DUPLICATE ROWS", f"Exact duplicate rows: {df.duplicated().sum():,}")

    add("QUANTITY SUMMARY", df["Quantity"].describe().to_string())
    add("UNIT PRICE SUMMARY", df["UnitPrice"].describe().to_string())

    add("NEGATIVE QUANTITIES",
        f"Rows: {(df['Quantity'] < 0).sum():,}")
    add("ZERO QUANTITIES",
        f"Rows: {(df['Quantity'] == 0).sum():,}")
    add("NON-POSITIVE UNIT PRICES",
        f"Rows: {(df['UnitPrice'] <= 0).sum():,}")

    cancellation_mask = df["InvoiceNo"].astype(str).str.startswith("C")
    add("CANCELLATION INVOICES",
        f"Rows with invoice numbers starting with C: {cancellation_mask.sum():,}")

    add("INVALID INVOICE DATES",
        f"Rows: {df['InvoiceDate'].isna().sum():,}")

    add("DATE RANGE",
        f"Start: {df['InvoiceDate'].min()}\nEnd: {df['InvoiceDate'].max()}")

    add("COUNTRY DISTRIBUTION — TOP 15",
        df["Country"].value_counts(dropna=False).head(15).to_string())

    add("CUSTOMER COVERAGE",
        f"Unique non-null customers: {df['CustomerID'].nunique():,}\n"
        f"Rows without CustomerID: {df['CustomerID'].isna().sum():,}")

    add("PRODUCT COVERAGE",
        f"Unique stock codes: {df['StockCode'].nunique():,}\n"
        f"Rows without Description: {df['Description'].isna().sum():,}")

    report = "\n".join(lines)
    REPORT_PATH.write_text(report, encoding="utf-8")

    print(report)
    print(f"\nReport saved to: {REPORT_PATH}")

if __name__ == "__main__":
    main()
