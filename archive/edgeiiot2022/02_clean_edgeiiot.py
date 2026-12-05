"""
Data cleaning for Edge-IIoTset (2022), "Selected dataset for ML and DL" version.

Input : data/raw/edgeiiot2022/DNN-EdgeIIoT-dataset.csv
Output: data/processed/edgeiiot2022.parquet
        data/processed/edgeiiot2022_sample.csv
        results/reports/edgeiiot2022_cleaning_report.md
        results/reports/edgeiiot2022_class_counts.csv

Run: python src/02_clean_edgeiiot.py
"""
import numpy as np
import pandas as pd

from config import DATA_PROCESSED, DATASETS, RANDOM_STATE, RESULTS
from report_utils import CleaningReport, dist_table

NAME = "edgeiiot2022"
FILE = "DNN-EdgeIIoT-dataset.csv"

# Columns dropped by the dataset authors' own preprocessing (Ferrag et al., 2022):
# timestamps, IP addresses, ports, raw payloads, URIs and free-text content.
AUTHOR_DROP = [
    "frame.time", "ip.src_host", "ip.dst_host", "arp.src.proto_ipv4", "arp.dst.proto_ipv4",
    "http.file_data", "http.request.full_uri", "icmp.transmit_timestamp", "http.request.uri.query",
    "tcp.options", "tcp.payload", "tcp.srcport", "tcp.dstport", "udp.port", "mqtt.msg",
]
# Additional identifier-like columns dropped here: checksums, raw sequence numbers and
# stream/transaction ids are unique per connection, so a model could memorise them.
EXTRA_DROP = [
    "tcp.ack_raw", "tcp.checksum", "icmp.checksum", "icmp.seq_le", "udp.stream", "mbtcp.trans_id",
    "dns.qry.name",  # numeric in this file although it should be a name -> unreliable
]
# Low-cardinality text columns that are one-hot encoded (same list as the authors)
CATEGORICAL = [
    "http.request.method", "http.referer", "http.request.version", "dns.qry.name.len",
    "mqtt.conack.flags", "mqtt.protoname", "mqtt.topic",
]
LABEL_COLS = ["Attack_label", "Attack_type"]

# Rows whose columns are shifted in the source file (frame.time holds an IP or a number).
# In this file that affects every DDoS_UDP and MITM row; they cannot be repaired reliably.
DROP_MISALIGNED = True

# Stage 2 categories follow the five threat groups of the Edge-IIoTset paper
CATEGORY_MAP = {
    "Normal": "benign",
    "DDoS_UDP": "ddos", "DDoS_ICMP": "ddos", "DDoS_TCP": "ddos", "DDoS_HTTP": "ddos",
    "Port_Scanning": "information_gathering", "Fingerprinting": "information_gathering",
    "Vulnerability_scanner": "information_gathering",
    "MITM": "mitm",
    "XSS": "injection", "SQL_injection": "injection", "Uploading": "injection",
    "Backdoor": "malware", "Password": "malware", "Ransomware": "malware",
}

RARE_LIMIT = 100


def main():
    rep = CleaningReport("Edge-IIoTset 2022 (DNN-EdgeIIoT-dataset.csv)")

    # 1) Read
    path_in = DATASETS[NAME] / FILE
    print(f"Reading: {path_in.name}")
    df = pd.read_csv(path_in, low_memory=False)
    n0, c0 = df.shape
    print(f"Total: {n0:,} rows, {c0} columns\n")

    rep.h2("1. Input file")
    rep.table(pd.DataFrame([(FILE, f"{path_in.stat().st_size / 1e6:.1f}", n0, c0)],
                           columns=["File", "Size (MB)", "Rows", "Columns"]))
    rep.text("This is the version prepared by the dataset authors for ML/DL experiments "
             "(a subset of the ~21M raw rows). It is the version used in most published work, "
             "so results stay comparable with the literature.")

    # 2) Labels
    unknown = set(df["Attack_type"].unique()) - set(CATEGORY_MAP)
    if unknown:
        raise SystemExit(f"Unknown Attack_type values: {unknown}")
    labels = pd.DataFrame({
        "is_attack": df["Attack_label"].astype("int8"),
        "category": df["Attack_type"].map(CATEGORY_MAP),
        "subtype": df["Attack_type"].str.lower(),
    })
    labels.loc[labels["subtype"] == "normal", "subtype"] = "benign"
    sub_before = labels["subtype"].value_counts()

    rep.h2("2. Label structure (multi-stage)")
    rep.table(pd.DataFrame([
        ("Stage 1", "is_attack", "Attack_label", "0 = benign, 1 = attack"),
        ("Stage 2", "category", "Attack_type (grouped)", "5 threat groups from the paper + benign"),
        ("Stage 3", "subtype", "Attack_type", "14 attack types + benign"),
    ], columns=["Stage", "New column", "Source column", "Description"]))
    rep.table(pd.DataFrame(
        [(cat, ", ".join(k for k, v in CATEGORY_MAP.items() if v == cat)) for cat in dict.fromkeys(CATEGORY_MAP.values())],
        columns=["Category", "Attack types"]))

    # 3) Misaligned rows (data-quality problem in the source file)
    n = len(df)
    misaligned = ~df["frame.time"].astype(str).str.contains(r"20\d\d", regex=True)
    mis_types = df.loc[misaligned, "Attack_type"].value_counts()
    if DROP_MISALIGNED:
        df, labels = df[~misaligned], labels[~misaligned]
        rep.step("Misaligned rows", n, len(df),
                 "Columns shifted in the source file (frame.time holds an IP/number): "
                 + ", ".join(f"{k} {v:,}" for k, v in mis_types.items()))

    # 4) The empty-value leak: in text columns an empty value is written as "0" in benign
    #    rows but as "0.0" in attack rows. One-hot encoding that as-is would hand the label
    #    to the model, so both spellings are normalised to "0".
    leak_rows = []
    for c in CATEGORICAL:
        s = df[c].astype(str).str.strip()
        leak_rows.append((c, int(((s == "0") & (labels["is_attack"] == 0)).sum()),
                          int(((s == "0.0") & (labels["is_attack"] == 1)).sum())))
        df[c] = s.replace({"0.0": "0"})

    # 5) Column selection + one-hot encoding
    X = df.drop(columns=AUTHOR_DROP + EXTRA_DROP + LABEL_COLS)
    del df
    X = pd.get_dummies(X, columns=CATEGORICAL, prefix_sep="=", dtype="uint8")
    non_numeric = X.select_dtypes(exclude="number").columns.tolist()
    if non_numeric:
        raise SystemExit(f"Non-numeric columns left: {non_numeric}")

    rep.h2("3. Dropped columns")
    rep.table(pd.DataFrame([
        ("Authors' preprocessing list", len(AUTHOR_DROP), ", ".join(AUTHOR_DROP),
         "Timestamps, IPs, ports, payloads, URIs (leakage / free text)"),
        ("Additional identifiers", len(EXTRA_DROP), ", ".join(EXTRA_DROP),
         "Checksums, raw sequence numbers, stream/transaction ids are unique per connection"),
        ("Original labels", len(LABEL_COLS), ", ".join(LABEL_COLS), "Converted into the new label columns"),
    ], columns=["Group", "Count", "Columns", "Reason"]))

    rep.h2("4. Data-quality problems found in the source file")
    rep.h3("4.1 Misaligned rows")
    rep.text(f"**{int(misaligned.sum()):,}** rows have shifted columns: `frame.time` contains an IP address "
             "or a small number instead of a timestamp. The raw per-attack CSVs of the dataset show the same "
             "problem, so it comes from the original export and cannot be repaired reliably.")
    rep.table(pd.DataFrame({"Attack type": mis_types.index, "Rows": [int(v) for v in mis_types.values],
                            "Share of that class (%)": [f"{100 * v / sub_before.get(k.lower(), v):.1f}" for k, v in mis_types.items()]}))
    rep.text(f"Decision: {'dropped' if DROP_MISALIGNED else 'kept'} (`DROP_MISALIGNED={DROP_MISALIGNED}`). "
             "DDoS-UDP and MITM attacks are still covered by CIC-IoT-2023 and DataSense.")
    rep.h3("4.2 Label leakage through empty-value spelling")
    rep.text("In the text columns an empty value is written as `0` in benign rows and as `0.0` in attack rows. "
             "One-hot encoding them without fixing this gives the label away (near-100% accuracy for the wrong "
             "reason). Both spellings were normalised to `0` before encoding.")
    rep.table(pd.DataFrame(leak_rows, columns=["Column", "Benign rows with '0'", "Attack rows with '0.0'"]))

    # 6) Inf -> NaN, then drop rows containing NaN
    n = len(X)
    X = X.replace([np.inf, -np.inf], np.nan)
    bad = X.isna().any(axis=1)
    X, labels = X[~bad], labels[~bad]
    rep.step("NaN / Inf", n, len(X), "Rows with missing or infinite values")

    # 7) Duplicate rows (features and label identical)
    n = len(X)
    dup = pd.concat([X, labels], axis=1).duplicated()
    X, labels = X[~dup], labels[~dup]
    rep.step("Duplicate rows", n, len(X), "Rows with identical features and label")
    conflict = int(X.duplicated(keep=False).sum())

    # 8) Constant columns
    const = [c for c in X.columns if X[c].nunique() <= 1]
    X = X.drop(columns=const)

    # 9) Downcast
    for c in X.columns:
        X[c] = pd.to_numeric(X[c], downcast="float" if X[c].dtype.kind == "f" else "integer")

    # 10) Save
    out = pd.concat([X, labels], axis=1).reset_index(drop=True)
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    path = DATA_PROCESSED / f"{NAME}.parquet"
    out.to_parquet(path, index=False)
    sample_path = DATA_PROCESSED / f"{NAME}_sample.csv"
    out.sample(min(1000, len(out)), random_state=RANDOM_STATE).to_csv(sample_path, index=False)

    rep_dir = RESULTS / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    (out.groupby(["is_attack", "category", "subtype"]).size().rename("count").reset_index()
        .sort_values("count", ascending=False).to_csv(rep_dir / f"{NAME}_class_counts.csv", index=False))

    # ---------------- Report ----------------
    n1 = len(out)
    rep.h2("5. Row cleaning steps")
    rep.text(rep.steps_table())
    rep.text(f"\nConstant (single-value) columns removed: **{len(const)}** {const if const else ''}")
    rep.text(f"Rows with identical features but different labels: **{conflict:,}** "
             "(kept, informational only; indistinguishable for any model)")

    rep.h2("6. Summary")
    rep.table(pd.DataFrame([
        ("Rows", f"{n0:,}", f"{n1:,}", f"{n0 - n1:,} ({100 * (n0 - n1) / n0:.1f}%)"),
        ("Columns", f"{c0}", f"{X.shape[1]} features + 3 labels", "after one-hot encoding"),
        ("Memory", "-", f"{out.memory_usage(deep=True).sum() / 1e6:.1f} MB", "-"),
    ], columns=["", "Before", "After", "Note"]))

    rep.h2("7. Per-subtype before / after")
    sub_after = out["subtype"].value_counts()
    rep.table(pd.DataFrame({
        "Subtype": sub_before.index,
        "Before": [int(v) for v in sub_before.values],
        "After": [int(sub_after.get(k, 0)) for k in sub_before.index],
        "Kept (%)": [f"{100 * sub_after.get(k, 0) / v:.1f}" for k, v in sub_before.items()],
    }))

    rep.h2("8. Class distribution of the clean data")
    rep.h3("Stage 1: benign / attack")
    rep.table(dist_table(out["is_attack"].map({0: "Benign", 1: "Attack"}), "Class"))
    rep.h3("Stage 2: category")
    rep.table(dist_table(out["category"], "Category"))
    rep.h3(f"Stage 3: subtype ({out['subtype'].nunique()} classes)")
    rep.table(dist_table(out["subtype"], "Subtype"))

    rep.h2("9. Warnings")
    sub = out["subtype"].value_counts()
    rare = sub[sub < RARE_LIMIT]
    cat = out["category"].value_counts()
    rep.bullets([
        f"Stage 3 subtypes with fewer than {RARE_LIMIT} samples: **{len(rare)}** "
        + (", ".join(f"{k} ({v})" for k, v in rare.items()) if len(rare) else ""),
        f"Stage 2 imbalance ratio (largest / smallest category): "
        f"{cat.index[0]} {cat.iloc[0]:,} / {cat.index[-1]} {cat.iloc[-1]:,} = **{cat.iloc[0] / cat.iloc[-1]:.1f}x**",
        "Rows are single packets (not flows), unlike the other three datasets.",
        "No normalisation at this step; it will be fitted on the training split only.",
    ])

    rep.h2("10. Remaining features")
    rep.text(", ".join(f"`{c}`" for c in X.columns))

    rep.h2("11. Output files")
    rep.bullets([
        f"`data/processed/{path.name}`: clean data ({path.stat().st_size / 1e6:.1f} MB)",
        f"`data/processed/{sample_path.name}`: 1000-row random sample for Excel",
        f"`results/reports/{NAME}_class_counts.csv`: all class counts",
    ])
    rep.save(rep_dir / f"{NAME}_cleaning_report.md")

    print(f"\nClean data: {n1:,} rows, {X.shape[1]} features -> {path}")


if __name__ == "__main__":
    main()
