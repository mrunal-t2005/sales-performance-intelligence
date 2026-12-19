
from pathlib import Path
from urllib.request import urlretrieve

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data" / "raw"
DATASET_PATH = DATA_DIR / "Online_Retail.xlsx"

DATASET_URL = (
    "https://archive.ics.uci.edu/ml/"
    "machine-learning-databases/00352/"
    "Online%20Retail.xlsx"
)


def download_dataset():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if DATASET_PATH.exists():
        print("Dataset already exists.")
        print(f"Location: {DATASET_PATH}")
        print(f"Size: {DATASET_PATH.stat().st_size:,} bytes")
        return

    print("Downloading UCI Online Retail Dataset...")
    print("Source: UCI Machine Learning Repository")

    try:
        urlretrieve(DATASET_URL, DATASET_PATH)

        if not DATASET_PATH.exists() or DATASET_PATH.stat().st_size == 0:
            raise RuntimeError("Downloaded file is empty or missing.")

        print("\nDownload completed successfully.")
        print(f"File: {DATASET_PATH}")
        print(f"Size: {DATASET_PATH.stat().st_size:,} bytes")

    except Exception as error:
        if DATASET_PATH.exists():
            DATASET_PATH.unlink()

        print(f"Download failed: {error}")
        raise


if __name__ == "__main__":
    download_dataset()
