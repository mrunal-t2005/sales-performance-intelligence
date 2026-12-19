
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "data" / "raw" / "Online_Retail.xlsx"
REPORT_DIR = ROOT / "reports"
REPORT = REPORT_DIR / "transaction_investigation.txt"


def main():
    df = pd.read_excel(INPUT)

    df["InvoiceNo"] = df["InvoiceNo"].astype(str)
    cancellation = df["InvoiceNo"].str.startswith("C")
    negative_qty = df["Quantity"] < 0
    zero_qty = df["Quantity"] == 0
    negative_price = df["UnitPrice"] < 0
    zero_price = df["UnitPrice"] == 0
    duplicates = df.duplicated(keep=False)

    sections = []

    def add(title, content):
        sections.append(
            f"\n{title}\n{'=' * len(title)}\n{content}"
        )

    add(
        "TRANSACTION CATEGORY OVERLAP",
        pd.DataFrame({
            "Cancellation invoice": cancellation,
            "Negative quantity": negative_qty,
            "Negative price": negative_price,
            "Zero price": zero_price,
            "Duplicate row": duplicates
        }).sum().to_string()
    )

    add(
        "CANCELLATION AND QUANTITY ANALYSIS",
        pd.crosstab(
            cancellation,
            negative_qty,
            rownames=["Cancellation invoice"],
            colnames=["Negative quantity"]
        ).to_string()
    )

    add(
        "PRICE QUALITY ANALYSIS",
        f"Negative prices: {negative_price.sum():,}\n"
        f"Zero prices: {zero_price.sum():,}\n"
        f"Negative quantity and positive price: "
        f"{(negative_qty & (df['UnitPrice'] > 0)).sum():,}\n"
        f"Negative quantity and negative price: "
        f"{(negative_qty & negative_price).sum():,}\n"
        f"Negative quantity and zero price: "
        f"{(negative_qty & zero_price).sum():,}"
    )

    add(
        "DUPLICATE RECORD ANALYSIS",
        f"Rows involved in duplicates: {duplicates.sum():,}\n"
        f"Rows that would remain after keep='first': "
        f"{df.drop_duplicates().shape[0]:,}"
    )

    add(
        "SAMPLE CANCELLATION RECORDS",
        df.loc[cancellation].head(10).to_string(index=False)
    )

    add(
        "SAMPLE NEGATIVE PRICE RECORDS",
        df.loc[negative_price].head(10).to_string(index=False)
    )

    add(
        "SAMPLE NEGATIVE QUANTITY RECORDS",
        df.loc[negative_qty].head(10).to_string(index=False)
    )

    add(
        "SAMPLE DUPLICATE RECORDS",
        df.loc[duplicates].head(20).to_string(index=False)
    )

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(sections), encoding="utf-8")

    print("\n".join(sections))
    print(f"\nReport saved to: {REPORT}")


if __name__ == "__main__":
    main()
