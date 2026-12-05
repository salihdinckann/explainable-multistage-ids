"""
Data cleaning for CIC-IoT-2023 (all 169 part files, ~46.7M rows).

The data does not fit in 16 GB RAM at once, so it is processed file by file:
  pass 1: clean each file, hash every row, write a temporary Parquet part
  global : find duplicate rows across all files using the hashes
  pass 2: remove duplicates and constant columns, write the final Parquet parts

Input : data/raw/ciciot2023/part-*.csv
Output: data/processed/ciciot2023/part-XXX.parquet   (read the folder with pd.read_parquet)
        data/processed/ciciot2023_sample.csv
        results/reports/ciciot2023_cleaning_report.md
        results/reports/ciciot2023_class_counts.csv

Run: python src/03_clean_ciciot.py
"""
import shutil
import sys
import time

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

from config import DATA_PROCESSED, DATASETS, RANDOM_STATE, RESULTS
from report_utils import CleaningReport

NAME = "ciciot2023"
LABEL_COL = "label"

# Capture artefacts that leak the label (verified by the single-feature test below):
#   IAT          - carries the capture time; each attack sits in its own narrow IAT band
#   Number/Weight - fixed by the aggregation window, not by traffic (benign never has 9.5)
LEAKY_COLS = ["IAT", "Number", "Weight"]
LEAK_CHECK = True            # re-run the single-feature leakage test and put it in the report
LEAK_SAMPLE_PER_FILE = 30_000
LEAK_FILE_STEP = 17          # use every 17th file (10 files) for the test

# Stage 2 categories: the 7 attack families of the CIC-IoT-2023 paper + benign
CATEGORY_RULES = [
    ("BenignTraffic", "benign"),
    ("DDoS-", "ddos"),
    ("DoS-", "dos"),
    ("Mirai-", "mirai"),
    ("Recon-", "recon"),
    ("VulnerabilityScan", "recon"),
    ("MITM-ArpSpoofing", "spoofing"),
    ("DNS_Spoofing", "spoofing"),
    ("DictionaryBruteForce", "bruteforce"),
    ("SqlInjection", "web"), ("CommandInjection", "web"), ("XSS", "web"),
    ("BrowserHijacking", "web"), ("Backdoor_Malware", "web"), ("Uploading_Attack", "web"),
]

RARE_LIMIT = 100


def to_category(name: str) -> str:
    for prefix, cat in CATEGORY_RULES:
        if name.startswith(prefix):
            return cat
    raise ValueError(f"Unknown label: {name}")


def leakage_test(sample: pd.DataFrame) -> pd.DataFrame:
    """Train a decision tree on single features; a near-perfect score from one feature means leakage."""
    vc = sample[LABEL_COL].value_counts()
    sample = sample[sample[LABEL_COL].isin(vc[vc >= 10].index)]  # stratified split needs enough rows per class
    y = sample.pop(LABEL_COL)
    yb = (y != "BenignTraffic").astype(int)
    Xtr, Xte, ytr, yte, ybtr, ybte = train_test_split(
        sample, y, yb, test_size=0.3, random_state=RANDOM_STATE, stratify=y)
    others = [c for c in sample.columns if c not in LEAKY_COLS]
    tests = [("IAT", ["IAT"]), ("Number", ["Number"]), ("Weight", ["Weight"]),
             ("Tot sum (normal feature, for comparison)", ["Tot sum"]),
             (f"All {len(others)} kept features", others),
             (f"All {len(others)} kept features + IAT", others + ["IAT"])]
    rows = []
    for name, feats in tests:
        m = DecisionTreeClassifier(max_depth=20, random_state=RANDOM_STATE).fit(Xtr[feats], ytr)
        mb = DecisionTreeClassifier(max_depth=20, random_state=RANDOM_STATE).fit(Xtr[feats], ybtr)
        p, pb = m.predict(Xte[feats]), mb.predict(Xte[feats])
        rows.append((name, f"{accuracy_score(yte, p):.4f}", f"{f1_score(yte, p, average='macro'):.4f}",
                     f"{f1_score(ybte, pb, average='macro'):.4f}"))
        print(f"  leakage test: {name:45s} acc={rows[-1][1]}")
    return pd.DataFrame(rows, columns=["Features", "34-class accuracy", "34-class macro F1", "Benign/attack macro F1"])


def main():
    t0 = time.time()
    rep = CleaningReport("CIC-IoT-2023 (all 169 files)")
    files = sorted(DATASETS[NAME].glob("*.csv"))
    if len(sys.argv) > 1:  # quick test run: python src/03_clean_ciciot.py 3
        files = files[:int(sys.argv[1])]
    tmp_dir = DATA_PROCESSED / f"{NAME}_tmp"
    out_dir = DATA_PROCESSED / NAME
    for d in (tmp_dir, out_dir):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)

    # ---------------- Pass 1: per-file cleaning ----------------
    header = None
    n_raw = n_nan = n_neg = 0
    raw_counts = pd.Series(dtype="int64")
    row_hashes, feat_hashes, label_codes, file_sizes = [], [], [], []
    col_min = col_max = None
    leak_parts = []
    label_index = {}

    for i, path in enumerate(files):
        df = pd.read_csv(path)
        if header is None:
            header = list(df.columns)
        elif list(df.columns) != header:
            raise SystemExit(f"Different columns in {path.name}")
        n_raw += len(df)
        raw_counts = raw_counts.add(df[LABEL_COL].value_counts(), fill_value=0)

        if LEAK_CHECK and i % LEAK_FILE_STEP == 0:
            leak_parts.append(df.sample(min(LEAK_SAMPLE_PER_FILE, len(df)), random_state=RANDOM_STATE))

        df = df.drop(columns=LEAKY_COLS)
        feats = [c for c in df.columns if c != LABEL_COL]

        # Inf -> NaN, drop rows with NaN
        X = df[feats].replace([np.inf, -np.inf], np.nan)
        bad = X.isna().any(axis=1)
        n_nan += int(bad.sum())
        df = df[~bad]

        # Negative values are impossible for these counters/sizes/durations
        neg = (df[feats] < 0).any(axis=1)
        n_neg += int(neg.sum())
        df = df[~neg]

        # Store features as float32 BEFORE hashing: rows that differ only beyond float32 precision
        # become identical after the downcast and must be treated as duplicates
        df[feats] = df[feats].astype(np.float32)

        # Hashes for global duplicate detection (features + label) and conflicts (features only)
        fh = pd.util.hash_pandas_object(df[feats], index=False).to_numpy()
        codes = df[LABEL_COL].map(lambda s: label_index.setdefault(s, len(label_index))).to_numpy(np.uint64)
        rh = fh ^ (codes * np.uint64(0x9E3779B97F4A7C15))
        row_hashes.append(rh)
        feat_hashes.append(fh)
        label_codes.append(codes.astype(np.uint16))
        file_sizes.append(len(df))

        mn, mx = df[feats].min(), df[feats].max()
        col_min = mn if col_min is None else np.minimum(col_min, mn)
        col_max = mx if col_max is None else np.maximum(col_max, mx)

        df.reset_index(drop=True).to_parquet(tmp_dir / f"part-{i:03d}.parquet", index=False)
        if (i + 1) % 10 == 0 or i + 1 == len(files):
            print(f"pass 1: {i + 1}/{len(files)} files, {n_raw:,} rows read, {time.time() - t0:.0f}s", flush=True)

    # ---------------- Global duplicate detection ----------------
    all_rh = np.concatenate(row_hashes)
    _, first_idx = np.unique(all_rh, return_index=True)
    keep = np.zeros(len(all_rh), dtype=bool)
    keep[first_idx] = True
    n_dup = int((~keep).sum())
    del all_rh, row_hashes
    print(f"duplicates across all files: {n_dup:,}")

    # Conflicts: identical features, different labels (among kept rows)
    fh_all = np.concatenate(feat_hashes)[keep]
    lc_all = np.concatenate(label_codes)[keep]
    del feat_hashes, label_codes
    pairs = pd.DataFrame({"f": fh_all, "l": lc_all})
    n_labels_per_f = pairs.groupby("f")["l"].nunique()
    conflict_f = n_labels_per_f[n_labels_per_f > 1].index
    conflict_rows = pairs[pairs["f"].isin(conflict_f)]
    code_to_label = {v: k for k, v in label_index.items()}
    conflict_combos = (conflict_rows.groupby("f")["l"]
                       .agg(lambda s: " + ".join(sorted({code_to_label[int(x)] for x in s})))
                       .value_counts().head(8))
    n_conflict = len(conflict_rows)
    del pairs, fh_all, lc_all, conflict_rows

    # Constant columns over the whole dataset
    const = [c for c in col_min.index if col_min[c] == col_max[c]]

    # ---------------- Pass 2: drop duplicates/constants, downcast, write ----------------
    offsets = np.cumsum([0] + file_sizes)
    counts = []
    sample_parts = []
    for i in range(len(files)):
        part = pd.read_parquet(tmp_dir / f"part-{i:03d}.parquet")
        part = part[keep[offsets[i]:offsets[i + 1]]].drop(columns=const)
        labels = pd.DataFrame({
            "is_attack": (part[LABEL_COL] != "BenignTraffic").astype("int8"),
            "category": part[LABEL_COL].map(to_category),
            "subtype": part[LABEL_COL].str.lower(),
        })
        labels.loc[labels["subtype"] == "benigntraffic", "subtype"] = "benign"
        X = part.drop(columns=LABEL_COL)
        for c in X.columns:
            X[c] = pd.to_numeric(X[c], downcast="float" if X[c].dtype.kind == "f" else "integer")
        out = pd.concat([X, labels], axis=1).reset_index(drop=True)
        out.to_parquet(out_dir / f"part-{i:03d}.parquet", index=False)
        counts.append(labels.groupby(["is_attack", "category", "subtype"]).size())
        sample_parts.append(out.sample(min(1000 // len(files) + 1, len(out)), random_state=RANDOM_STATE))
        if (i + 1) % 20 == 0 or i + 1 == len(files):
            print(f"pass 2: {i + 1}/{len(files)} files, {time.time() - t0:.0f}s", flush=True)
    shutil.rmtree(tmp_dir)
    n_features = X.shape[1]
    feature_names = list(X.columns)

    counts = pd.concat(counts).groupby(level=[0, 1, 2]).sum().rename("count").reset_index()
    counts = counts.sort_values("count", ascending=False)
    n_clean = int(counts["count"].sum())

    sample_path = DATA_PROCESSED / f"{NAME}_sample.csv"
    samples = pd.concat(sample_parts)
    samples.sample(min(1000, len(samples)), random_state=RANDOM_STATE).to_csv(sample_path, index=False)
    rep_dir = RESULTS / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    counts.to_csv(rep_dir / f"{NAME}_class_counts.csv", index=False)

    leak_table = None
    if LEAK_CHECK:
        print("running leakage test...")
        leak_table = leakage_test(pd.concat(leak_parts, ignore_index=True))

    # ---------------- Report ----------------
    size_raw = sum(f.stat().st_size for f in files) / 1e9
    size_out = sum(f.stat().st_size for f in out_dir.glob("*.parquet")) / 1e9

    rep.h2("1. Input files")
    rep.text(f"**{len(files)}** CSV files (`part-00000` … `part-00168`), {size_raw:.2f} GB in total, "
             f"**{n_raw:,} rows**, {len(header)} columns (46 features + `label`). All files share the same columns. "
             "Processed file by file because the data does not fit in memory at once.")

    rep.h2("2. Label structure (multi-stage)")
    rep.table(pd.DataFrame([
        ("Stage 1", "is_attack", "label", "0 = BenignTraffic, 1 = any attack"),
        ("Stage 2", "category", "label (grouped)", "7 attack families of the CIC-IoT-2023 paper + benign"),
        ("Stage 3", "subtype", "label", "33 attacks + benign"),
    ], columns=["Stage", "New column", "Source column", "Description"]))
    cat_members = {}
    for lab in raw_counts.index:
        cat_members.setdefault(to_category(lab), []).append(lab)
    rep.table(pd.DataFrame([(k, ", ".join(sorted(v))) for k, v in cat_members.items()],
                           columns=["Category", "Labels"]))

    rep.h2("3. Data-quality finding: leaking features")
    rep.text("`IAT` has an almost unique value per row and each attack occupies its own narrow IAT band "
             "(e.g. DoS-TCP_Flood ≈ 8.294e7, DoS-SYN_Flood ≈ 8.298e7), so it encodes when the attack was captured. "
             "`Number` and `Weight` take a handful of fixed values set by the aggregation window: 98% of attack rows "
             "have Number = 9.5 while benign rows never do. A decision tree trained on single features shows the effect "
             f"(sample of {sum(len(p) for p in leak_parts):,} rows, 70/30 split):")
    if leak_table is not None:
        rep.table(leak_table)
    rep.text("A single column (IAT) classifying 34 classes better than all real traffic features together is a leak. "
             f"Decision: drop {', '.join(LEAKY_COLS)}.")

    rep.h2("4. Dropped columns")
    rep.table(pd.DataFrame([
        ("Capture artefacts (data leakage)", len(LEAKY_COLS), ", ".join(LEAKY_COLS), "See section 3"),
        ("Constant over all 46.7M rows", len(const), ", ".join(const) or "-", "Single value, no information"),
    ], columns=["Group", "Count", "Columns", "Reason"]))

    rep.h2("5. Row cleaning steps")
    after_nan = n_raw - n_nan
    after_neg = after_nan - n_neg
    rep.step("NaN / Inf", n_raw, after_nan, "Rows with missing or infinite values")
    rep.step("Negative values", after_nan, after_neg, "Impossible negative counter/size/duration")
    rep.step("Duplicate rows", after_neg, n_clean, "Identical features and label, searched across all 169 files")
    rep.text(rep.steps_table())
    rep.text(f"\nDuplicates were found with 64-bit row hashes over all files at once "
             "(chance of a false match is negligible at this size).")
    rep.text(f"Rows with identical features but different labels: **{n_conflict:,}** (kept, informational only)")
    if len(conflict_combos):
        rep.table(pd.DataFrame({"Labels sharing the same features": conflict_combos.index,
                                "Feature vectors": [int(v) for v in conflict_combos.values]}))

    rep.h2("6. Summary")
    rep.table(pd.DataFrame([
        ("Rows", f"{n_raw:,}", f"{n_clean:,}", f"{n_raw - n_clean:,} ({100 * (n_raw - n_clean) / n_raw:.1f}%)"),
        ("Columns", f"{len(header)}", f"{n_features} features + 3 labels", f"{len(header) - n_features - 1} dropped"),
        ("Size on disk", f"{size_raw:.2f} GB (CSV)", f"{size_out:.2f} GB (Parquet)", "-"),
        ("Run time", "-", f"{(time.time() - t0) / 60:.1f} min", "-"),
    ], columns=["", "Before", "After", "Difference"]))

    rep.h2("7. Per-subtype before / after")
    after_sub = counts.set_index("subtype")["count"]
    raw_sub = raw_counts.rename(lambda s: "benign" if s == "BenignTraffic" else s.lower()).sort_values(ascending=False)
    rep.table(pd.DataFrame({
        "Subtype": raw_sub.index,
        "Before": [int(v) for v in raw_sub.values],
        "After": [int(after_sub.get(k, 0)) for k in raw_sub.index],
        "Kept (%)": [f"{100 * after_sub.get(k, 0) / v:.1f}" for k, v in raw_sub.items()],
    }))

    rep.h2("8. Class distribution of the clean data")
    stage1 = counts.groupby("is_attack")["count"].sum()
    stage2 = counts.groupby("category")["count"].sum()
    rep.h3("Stage 1: benign / attack")
    total = stage1.sum()
    rep.table(pd.DataFrame({"Class": ["Benign" if k == 0 else "Attack" for k in stage1.index],
                            "Count": [int(v) for v in stage1.values],
                            "Share (%)": [f"{100 * v / total:.2f}" for v in stage1.values]}))
    rep.h3("Stage 2: category")
    stage2 = stage2.sort_values(ascending=False)
    rep.table(pd.DataFrame({"Category": stage2.index, "Count": [int(v) for v in stage2.values],
                            "Share (%)": [f"{100 * v / total:.2f}" for v in stage2.values]}))
    rep.h3(f"Stage 3: subtype ({len(counts)} classes)")
    rep.table(pd.DataFrame({"Subtype": counts["subtype"], "Count": [int(v) for v in counts["count"]],
                            "Share (%)": [f"{100 * v / total:.2f}" for v in counts["count"]]}))

    rep.h2("9. Warnings")
    rare = counts[counts["count"] < RARE_LIMIT]
    rep.bullets([
        f"Stage 3 subtypes with fewer than {RARE_LIMIT} samples: **{len(rare)}** "
        + ", ".join(f"{r.subtype} ({r.count})" for r in rare.itertuples()),
        f"Benign traffic is **{100 * stage1.get(0, 0) / total:.2f}%** of the clean data; Stage 1 needs balanced sampling.",
        f"Stage 2 imbalance ratio (largest / smallest category): {stage2.index[0]} {int(stage2.iloc[0]):,} / "
        f"{stage2.index[-1]} {int(stage2.iloc[-1]):,} = **{stage2.iloc[0] / stage2.iloc[-1]:.1f}x**",
        "The full clean data is too large for KNN; models will be trained on stratified samples.",
        "No normalisation at this step; it will be fitted on the training split only.",
    ])

    rep.h2("10. Remaining features")
    rep.text(", ".join(f"`{c}`" for c in feature_names))

    rep.h2("11. Output files")
    rep.bullets([
        f"`data/processed/{NAME}/part-000.parquet` … `part-{len(files) - 1:03d}.parquet`: clean data "
        f"({size_out:.2f} GB); read all with `pd.read_parquet('data/processed/{NAME}')`",
        f"`data/processed/{sample_path.name}`: 1000-row random sample for Excel",
        f"`results/reports/{NAME}_class_counts.csv`: all class counts",
    ])
    rep.save(rep_dir / f"{NAME}_cleaning_report.md")
    print(f"\nClean data: {n_clean:,} rows, {n_features} features -> {out_dir}  ({(time.time() - t0) / 60:.1f} min)")


if __name__ == "__main__":
    main()
