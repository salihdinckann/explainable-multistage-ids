"""
Data cleaning for DataSense CIC-IIoT 2025.

Input : data/raw/datasense2025/attack_samples_1sec.csv + benign_samples_1sec.csv
Output: data/processed/datasense2025.parquet          (clean data, read by the models)
        data/processed/datasense2025_sample.csv       (1000-row random sample for Excel)
        results/reports/datasense2025_cleaning_report.md
        results/reports/datasense2025_class_counts.csv

Run: python src/01_clean_datasense.py
"""
import numpy as np
import pandas as pd

from config import DATA_PROCESSED, DATASETS, RANDOM_STATE, RESULTS
from report_utils import CleaningReport, dist_table

NAME = "datasense2025"
FILES = ["attack_samples_1sec.csv", "benign_samples_1sec.csv"]

# Sensor log features (log_*) describe the device's own logs, not network traffic.
# This project is network-based intrusion detection, so they are dropped by default.
KEEP_LOG_FEATURES = False

# Identity/time columns that would let the model memorise instead of learn (data leakage)
LEAKY_COLS = ["device_name", "device_mac", "timestamp", "timestamp_start", "timestamp_end"]
LABEL_COLS = ["label_full", "label1", "label2", "label3", "label4"]

RARE_LIMIT = 100  # subtypes with fewer samples are flagged in the report


def main():
    rep = CleaningReport("DataSense CIC-IIoT 2025 (1-second window)")

    # 1) Read and merge
    parts, info = [], []
    for f in FILES:
        path = DATASETS[NAME] / f
        print(f"Reading: {path.name}")
        d = pd.read_csv(path, low_memory=False)
        parts.append(d)
        info.append((f, f"{path.stat().st_size / 1e6:.1f}", len(d), d.shape[1]))
    df = pd.concat(parts, ignore_index=True)
    n0, c0 = df.shape
    print(f"Total: {n0:,} rows, {c0} columns\n")

    rep.h2("1. Input files")
    rep.table(pd.DataFrame(info, columns=["File", "Size (MB)", "Rows", "Columns"]))
    rep.text(f"Merged data: **{n0:,} rows, {c0} columns**.")

    # 2) Convert labels to the multi-stage structure
    #    Stage 1: benign / attack   Stage 2: category   Stage 3: subtype
    labels = pd.DataFrame({
        "is_attack": (df["label1"] == "attack").astype("int8"),
        "category": df["label2"].str.strip().str.lower(),
        "subtype": df["label4"].str.strip().str.lower(),
    })
    cat_before = labels["category"].value_counts()

    # 3) Column selection
    log_cols = [c for c in df.columns if c.startswith("log_")] if not KEEP_LOG_FEATURES else []
    X = df.drop(columns=LEAKY_COLS + LABEL_COLS + log_cols)
    # IP/MAC/port/protocol lists are stored as text ("['10.0.0.1', ...]").
    # Their numeric counterparts (*_count) already exist, so the text versions are dropped.
    text_cols = X.select_dtypes(exclude="number").columns.tolist()
    X = X.drop(columns=text_cols)
    del df

    rep.h2("2. Label structure (multi-stage)")
    rep.table(pd.DataFrame([
        ("Stage 1", "is_attack", "label1", "0 = benign, 1 = attack"),
        ("Stage 2", "category", "label2", "Attack category (8 classes incl. benign)"),
        ("Stage 3", "subtype", "label4", "Category + attack name (e.g. ddos_syn-flood-port-80)"),
    ], columns=["Stage", "New column", "Source column", "Description"]))
    rep.text("`label3` is not used: the same attack name can appear under different categories "
             "(e.g. icmp-flood under both dos and ddos). `label4` includes the category, so it is unique.")

    rep.h2("3. Dropped columns")
    rep.table(pd.DataFrame([
        ("Identity / time (data leakage)", len(LEAKY_COLS), ", ".join(LEAKY_COLS),
         "The model could memorise the device or the time instead of the attack"),
        ("Original labels", len(LABEL_COLS), ", ".join(LABEL_COLS),
         "Converted into the new label columns"),
        ("Sensor log features", len(log_cols), ", ".join(log_cols) or "-",
         "Not network traffic; project is network-based (KEEP_LOG_FEATURES=False)"),
        ("Text (list) columns", len(text_cols), ", ".join(text_cols),
         "IP/MAC/port lists; their numeric counts (*_count) are kept"),
    ], columns=["Group", "Count", "Columns", "Reason"]))

    # 4) Inf -> NaN, then drop rows containing NaN
    n = len(X)
    X = X.replace([np.inf, -np.inf], np.nan)
    bad = X.isna().any(axis=1)
    X, labels = X[~bad], labels[~bad]
    rep.step("NaN / Inf", n, len(X), "Rows with missing or infinite values")

    # 5) Windows without network traffic: the device saw no packets in that second.
    #    Nothing can be detected from network features, so these rows are treated as noise.
    n = len(X)
    empty = X["network_packets_all_count"] == 0
    empty_attack = int(labels.loc[empty, "is_attack"].sum())
    X, labels = X[~empty], labels[~empty]
    rep.step("Empty window", n, len(X),
             f"network_packets_all_count = 0 (attack: {empty_attack:,}, benign: {n - len(X) - empty_attack:,})")

    # Downcast to float32 / small integer types BEFORE the duplicate check, so rows that only
    # differ beyond float32 precision are treated as the duplicates they become
    for c in X.columns:
        X[c] = pd.to_numeric(X[c], downcast="float" if X[c].dtype.kind == "f" else "integer")

    # 6) Duplicate rows (features and label identical)
    n = len(X)
    dup = pd.concat([X, labels], axis=1).duplicated()
    X, labels = X[~dup], labels[~dup]
    rep.step("Duplicate rows", n, len(X), "Rows with identical features and label")

    # Rows with identical features but different labels (conflicting) — reported only
    conflict = int(X.duplicated(keep=False).sum())

    # 7) Constant columns (single value everywhere -> no information)
    const = [c for c in X.columns if X[c].nunique() <= 1]
    X = X.drop(columns=const)


    # 9) Save
    out = pd.concat([X, labels], axis=1).reset_index(drop=True)
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    path = DATA_PROCESSED / f"{NAME}.parquet"
    out.to_parquet(path, index=False)
    sample_path = DATA_PROCESSED / f"{NAME}_sample.csv"
    out.sample(min(1000, len(out)), random_state=RANDOM_STATE).to_csv(sample_path, index=False)

    rep_dir = RESULTS / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    counts = (out.groupby(["is_attack", "category", "subtype"]).size()
              .rename("count").reset_index().sort_values("count", ascending=False))
    counts.to_csv(rep_dir / f"{NAME}_class_counts.csv", index=False)

    # ---------------- Report ----------------
    n1 = len(out)
    rep.h2("4. Row cleaning steps")
    rep.text(rep.steps_table())
    rep.text(f"\nConstant (single-value) columns: **{len(const)}** {const if const else ''}")
    rep.text(f"Rows with identical features but different labels: **{conflict:,}** "
             "(kept, informational only; indistinguishable for any model)")

    rep.h2("5. Summary")
    rep.table(pd.DataFrame([
        ("Rows", f"{n0:,}", f"{n1:,}", f"{n0 - n1:,} ({100 * (n0 - n1) / n0:.1f}%)"),
        ("Columns", f"{c0}", f"{X.shape[1]} features + 3 labels", f"{c0 - X.shape[1]}"),
        ("Memory", "-", f"{out.memory_usage(deep=True).sum() / 1e6:.1f} MB", "-"),
    ], columns=["", "Before", "After", "Difference"]))

    rep.h2("6. Per-category before / after")
    cat_after = out["category"].value_counts()
    rep.table(pd.DataFrame({
        "Category": cat_before.index,
        "Before": [int(v) for v in cat_before.values],
        "After": [int(cat_after.get(k, 0)) for k in cat_before.index],
        "Kept (%)": [f"{100 * cat_after.get(k, 0) / v:.1f}" for k, v in cat_before.items()],
    }))

    rep.h2("7. Class distribution of the clean data")
    rep.h3("Stage 1: benign / attack")
    rep.table(dist_table(out["is_attack"].map({0: "Benign", 1: "Attack"}), "Class"))
    rep.h3("Stage 2: category")
    rep.table(dist_table(out["category"], "Category"))
    rep.h3(f"Stage 3: subtype ({out['subtype'].nunique()} classes)")
    rep.table(dist_table(out["subtype"], "Subtype"))

    rep.h2("8. Warnings")
    sub = out["subtype"].value_counts()
    rare = sub[sub < RARE_LIMIT]
    cat = out["category"].value_counts()
    rep.bullets([
        f"Stage 3 has **{len(rare)}** subtypes with fewer than {RARE_LIMIT} samples: "
        + ", ".join(f"{k} ({v})" for k, v in rare.items()),
        f"Stage 2 imbalance ratio (largest / smallest category): "
        f"{cat.index[0]} {cat.iloc[0]:,} / {cat.index[-1]} {cat.iloc[-1]:,} = **{cat.iloc[0] / cat.iloc[-1]:.1f}x**",
        "Many subtypes differ only by destination port (e.g. ddos_syn-flood-port-80 vs -port-1883); "
        "port columns were dropped, so these may be hard to separate.",
        "No normalisation at this step; it will be fitted on the training split only.",
    ])

    rep.h2("9. Remaining features")
    rep.text(", ".join(f"`{c}`" for c in X.columns))

    rep.h2("10. Output files")
    rep.bullets([
        f"`data/processed/{path.name}`: clean data ({path.stat().st_size / 1e6:.1f} MB)",
        f"`data/processed/{sample_path.name}`: 1000-row random sample for Excel",
        f"`results/reports/{NAME}_class_counts.csv`: all class counts",
    ])
    rep.save(rep_dir / f"{NAME}_cleaning_report.md")

    print(f"\nClean data: {n1:,} rows, {X.shape[1]} features -> {path}")


if __name__ == "__main__":
    main()
