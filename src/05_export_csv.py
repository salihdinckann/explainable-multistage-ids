"""
Export the complete cleaned datasets as CSV (one file per dataset, every row and column).
CSV files open directly in Excel; note that Excel shows at most 1,048,576 rows, so for
IoMT (2.6M rows) and CIC-IoT-2023 (27.9M rows) Excel displays only the first part.

Output: data/csv/<dataset>_clean.csv
Run: python src/05_export_csv.py          (or one name: datasense2025, iomt2024, ciciot2023)
"""
import sys
import time

import pandas as pd

from config import DATA_PROCESSED, ROOT

OUT = ROOT / "data" / "csv"


def parts(name):
    folder = DATA_PROCESSED / name
    return sorted(folder.glob("*.parquet")) if folder.is_dir() else [DATA_PROCESSED / f"{name}.parquet"]


def export(name):
    path = OUT / f"{name}_clean.csv"
    total = 0
    for i, p in enumerate(parts(name)):
        df = pd.read_parquet(p)
        df.to_csv(path, mode="w" if i == 0 else "a", header=(i == 0), index=False)
        total += len(df)
    print(f"  wrote {path.name}: {total:,} rows, {df.shape[1]} columns ({path.stat().st_size / 1e9:.2f} GB)", flush=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or ["datasense2025", "iomt2024", "ciciot2023"]:
        t0 = time.time()
        print(f"=== {name}", flush=True)
        export(name)
        print(f"  done in {(time.time() - t0) / 60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
