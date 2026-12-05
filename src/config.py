"""Project-wide folder paths and settings."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
RESULTS = ROOT / "results"
FIGURES = RESULTS / "figures"
MODELS = RESULTS / "models"

# Folder holding the raw CSVs of each dataset
DATASETS = {
    "ciciot2023": DATA_RAW / "ciciot2023",        # part-*.csv (all 169 parts)
    "iomt2024": DATA_RAW / "iomt2024",            # all CSVs (incl. Benign Traffic.csv)
    "datasense2025": DATA_RAW / "datasense2025",  # attack_samples_1sec.csv + benign_samples_1sec.csv
}

RANDOM_STATE = 42
