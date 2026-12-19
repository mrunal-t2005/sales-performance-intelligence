
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

INPUT = ROOT / "data" / "processed" / "cleaned_transactions.csv"
REPORT_DIR = ROOT / "reports"
REPORT = REPORT_DIR / "product_code_investigation.txt"


def main():
    df = pd.read_csv(INPUT)

    df["Quantity"] = pd.to_numeric(df["Quantity"])
    df["UnitPrice"] = pd.to_numeric(df["UnitPrice"])
    df["Line_Amount"] = df["Quantity"] * df["UnitPrice"]

    output = []

    def add(title, content):
        output.append(
            f"\n{title}\n{'=' * len(title)}\n{content}"
        )

    # Most frequently occurring stock codes
    add(
        "TOP 25 STOCK CODES",
        df["StockCode"].value_counts().head(25).to_string()
    )

    # Descriptions associated with each stock code
    add(
        "SPECIAL OR NON-STANDARD DESCRIPTIONS",
        df.loc[
            df["StockCode"].astype(str).str.match(
                r"^[A-Za-z]+$", na=False
            ),
            ["StockCode", "Description", "Quantity", "UnitPrice"]
        ].drop_duplicates().head(100).to_string(index=False)
    )

    # Identify records with unusual descriptions
    special_terms = (
        "discount", "postage", "carriage", "manual",
        "adjust", "bank", "fee", "amazon", "credit"
    )

    special_mask = df["Description"].str.lower().str.contains(
        "|".join(special_terms),
        na=False
    )

    special = df.loc[special_mask]

    add(
        "SPECIAL DESCRIPTION SUMMARY",
        special.groupby("Description", dropna=False).agg(
            Transaction_Rows=("InvoiceNo", "size"),
            Unique_Invoices=("InvoiceNo", "nunique"),
            Total_Quantity=("Quantity", "sum"),
            Total_Value=("Line_Amount", "sum")
        ).sort_values(
            "Transaction_Rows", ascending=False
        ).head(30).to_string()
    )

    # Highest-value positive transactions
    positive = df[
        (df["Quantity"] > 0) &
        (df["UnitPrice"] > 0)
    ].copy()

    add(
        "TOP 20 POSITIVE LINE VALUES",
        positive.nlargest(20, "Line_Amount")[
            ["InvoiceNo", "StockCode", "Description",
             "Quantity", "UnitPrice", "Line_Amount", "Country"]
        ].to_string(index=False)
    )

    # Invoice-level value distribution
    invoice_summary = positive.groupby("InvoiceNo").agg(
        Invoice_Value=("Line_Amount", "sum"),
        Line_Count=("StockCode", "size"),
        CustomerID=("CustomerID", "first")
    )

    add(
        "INVOICE VALUE SUMMARY",
        invoice_summary["Invoice_Value"].describe().to_string()
    )

    # Product-level missing descriptions
    missing_desc = df[df["Description"].isna()]

    add(
        "MISSING DESCRIPTION STOCK CODES",
        missing_desc["StockCode"].value_counts().head(30).to_string()
    )

    # Largest quantity and price observations
    add(
        "EXTREME POSITIVE QUANTITIES",
        positive.nlargest(15, "Quantity")[
            ["InvoiceNo", "StockCode", "Description",
             "Quantity", "UnitPrice", "Line_Amount"]
        ].to_string(index=False)
    )

    add(
        "EXTREME POSITIVE UNIT PRICES",
        positive.nlargest(15, "UnitPrice")[
            ["InvoiceNo", "StockCode", "Description",
             "Quantity", "UnitPrice", "Line_Amount"]
        ].to_string(index=False)
    )

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(output), encoding="utf-8")

    print("\n".join(output))
    print(f"\nReport saved to: {REPORT}")


if __name__ == "__main__":
    main()
