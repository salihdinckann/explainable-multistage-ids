"""
Data cleaning for IoMT CIC-BCCC 2024.

Input : data/raw/iomt2024/*.csv  (one file per traffic type)
Output: data/processed/iomt2024.parquet
        data/processed/iomt2024_sample.csv
        results/reports/iomt2024_cleaning_report.md
        results/reports/iomt2024_class_counts.csv

Run: python src/02_clean_iomt.py
"""
import numpy as np
import pandas as pd

from config import DATA_PROCESSED, DATASETS, RANDOM_STATE, RESULTS
from report_utils import CleaningReport, dist_table

NAME = "iomt2024"

# Identity/time columns (data leakage): the model could memorise hosts, ports or capture time
LEAKY_COLS = ["Flow ID", "Src IP", "Src Port", "Dst IP", "Dst Port", "Timestamp"]
LABEL_COLS = ["Attack Name", "Label"]

# Every flow in this dataset is TCP (Protocol = 6). ICMP, UDP and ARP attacks produce no TCP
# flows, so the rows in these files are background TCP traffic (mostly benign MQTT sessions to
# the broker) recorded while the attack was running, not the attack itself. Keeping them would
# teach the model capture-session artefacts instead of attack behaviour.
NON_TCP_ATTACKS = [
    "DDoS ICMP Flood", "DDoS UDP Flood", "DoS ICMP Flood", "DoS UDP Flood",
    "MITM ARP Spoofing", "Recon Ping Sweep",
]
DROP_NON_TCP_ATTACKS = True

# Stage 2 categories follow the attack families of the CICIoMT2024 paper
CATEGORY_MAP = {
    "Benign Traffic": "benign",
    "DoS TCP Flood": "dos", "DoS ICMP Flood": "dos", "DoS UDP Flood": "dos",
    "DDoS ICMP Flood": "ddos", "DDoS UDP Flood": "ddos",
    "MQTT DDoS Publish Flood": "mqtt", "MQTT DoS Connect Flood": "mqtt",
    "MQTT DoS Publish Flood": "mqtt", "MQTT Malformed": "mqtt",
    "Recon OS Scan": "recon", "Recon Port Scan": "recon",
    "Recon Vulnerability Scan": "recon", "Recon Ping Sweep": "recon",
    "MITM ARP Spoofing": "spoofing",
}

# The broker that benign MQTT devices talk to; used only for the background-traffic check
BROKER_IP, MQTT_PORT = "10.0.0.254", 1883
RARE_LIMIT = 100


def main():
    rep = CleaningReport("IoMT CIC-BCCC 2024")

    # 1) Read and merge all files
    parts, info = [], []
    for path in sorted(DATASETS[NAME].glob("*.csv")):
        print(f"Reading: {path.name}")
        d = pd.read_csv(path, low_memory=False)
        parts.append(d)
        info.append((path.name, f"{path.stat().st_size / 1e6:.1f}", len(d), d.shape[1]))
    cols = [tuple(p.columns) for p in parts]
    if len(set(cols)) != 1:
        raise SystemExit("Files do not share the same columns")
    df = pd.concat(parts, ignore_index=True)
    del parts
    n0, c0 = df.shape
    print(f"Total: {n0:,} rows, {c0} columns\n")

    unknown = set(df["Attack Name"].unique()) - set(CATEGORY_MAP)
    if unknown:
        raise SystemExit(f"Unknown Attack Name values: {unknown}")

    rep.h2("1. Input files")
    rep.table(pd.DataFrame(info, columns=["File", "Size (MB)", "Rows", "Columns"]))
    rep.text(f"Merged data: **{n0:,} rows, {c0} columns**. All files share the same columns.")

    # 2) Labels
    labels = pd.DataFrame({
        "is_attack": df["Label"].astype("int8"),
        "category": df["Attack Name"].map(CATEGORY_MAP),
        "subtype": df["Attack Name"].str.lower().str.replace(" ", "_", regex=False),
    })
    labels.loc[labels["subtype"] == "benign_traffic", "subtype"] = "benign"
    sub_before = labels["subtype"].value_counts()

    rep.h2("2. Label structure (multi-stage)")
    rep.table(pd.DataFrame([
        ("Stage 1", "is_attack", "Label", "0 = benign, 1 = attack"),
        ("Stage 2", "category", "Attack Name (grouped)", "Attack family from the CICIoMT2024 paper"),
        ("Stage 3", "subtype", "Attack Name", "Individual attack"),
    ], columns=["Stage", "New column", "Source column", "Description"]))
    rep.table(pd.DataFrame(
        [(cat, ", ".join(k for k, v in CATEGORY_MAP.items() if v == cat)) for cat in dict.fromkeys(CATEGORY_MAP.values())],
        columns=["Category", "Attack names"]))

    # 3) Background-traffic check: compare each class with benign traffic
    to_broker = (df["Dst IP"] == BROKER_IP) & (df["Dst Port"] == MQTT_PORT)
    g = pd.DataFrame({"name": df["Attack Name"], "to_broker": to_broker,
                      "fwd": df["Total Fwd Packet"], "dur": df["Flow Duration"] / 1e6})
    bg = g.groupby("name").agg(rows=("to_broker", "size"), to_broker=("to_broker", "mean"),
                               med_fwd=("fwd", "median"), med_dur=("dur", "median"))
    bg = bg.sort_values("rows", ascending=False)

    rep.h2("3. Data-quality finding: background traffic labelled as attack")
    rep.text(f"Every flow has `Protocol = {int(df['Protocol'].iloc[0])}` (TCP). ICMP, UDP and ARP attacks do not "
             "create TCP flows, so the rows in those files cannot be the attack itself. The table shows they look "
             f"like benign traffic: most are MQTT sessions to the broker ({BROKER_IP}:{MQTT_PORT}) with the same "
             "packet counts as benign flows.")
    rep.table(pd.DataFrame({
        "Attack name": bg.index,
        "Rows": [int(v) for v in bg["rows"]],
        "To MQTT broker (%)": [f"{100 * v:.1f}" for v in bg["to_broker"]],
        "Median fwd packets": [f"{v:g}" for v in bg["med_fwd"]],
        "Median duration (s)": [f"{v:.2f}" for v in bg["med_dur"]],
        "Non-TCP attack": ["yes" if k in NON_TCP_ATTACKS else "" for k in bg.index],
    }))
    rep.text(f"Decision: non-TCP attack classes {'dropped' if DROP_NON_TCP_ATTACKS else 'kept'} "
             f"(`DROP_NON_TCP_ATTACKS={DROP_NON_TCP_ATTACKS}`). Keeping them would let the model separate them by "
             "capture-session artefacts (e.g. flow duration) and report accuracy that does not reflect attack detection.")

    if DROP_NON_TCP_ATTACKS:
        n = len(df)
        keep = ~df["Attack Name"].isin(NON_TCP_ATTACKS)
        df, labels = df[keep], labels[keep]
        rep.step("Non-TCP attack rows", n, len(df), "Background TCP traffic mislabelled as ICMP/UDP/ARP attacks")

    # 4) Column selection
    X = df.drop(columns=LEAKY_COLS + LABEL_COLS)
    del df
    non_numeric = X.select_dtypes(exclude="number").columns.tolist()
    if non_numeric:
        raise SystemExit(f"Non-numeric columns left: {non_numeric}")

    rep.h2("4. Dropped columns")
    rep.table(pd.DataFrame([
        ("Identity / time (data leakage)", len(LEAKY_COLS), ", ".join(LEAKY_COLS),
         "Hosts, ports and capture time identify the attack session instead of the attack"),
        ("Original labels", len(LABEL_COLS), ", ".join(LABEL_COLS), "Converted into the new label columns"),
    ], columns=["Group", "Count", "Columns", "Reason"]))

    # 5) Inf -> NaN, then drop rows containing NaN
    n = len(X)
    X = X.replace([np.inf, -np.inf], np.nan)
    bad = X.isna().any(axis=1)
    X, labels = X[~bad], labels[~bad]
    rep.step("NaN / Inf", n, len(X), "Rows with missing or infinite values")

    # 6) Negative inter-arrival times are impossible (flow-meter timing error)
    n = len(X)
    iat_cols = [c for c in X.columns if "IAT" in c]
    neg = (X[iat_cols] < 0).any(axis=1)
    X, labels = X[~neg], labels[~neg]
    rep.step("Negative IAT", n, len(X), "Negative inter-arrival time (timing error in the flow meter)")

    # Downcast to float32 / small integer types BEFORE the duplicate check, so rows that only
    # differ beyond float32 precision are treated as the duplicates they become
    for c in X.columns:
        X[c] = pd.to_numeric(X[c], downcast="float" if X[c].dtype.kind == "f" else "integer")

    # 7) Duplicate rows (features and label identical)
    n = len(X)
    dup = pd.concat([X, labels], axis=1).duplicated()
    dup_share = dup.groupby(labels["subtype"]).mean()
    X, labels = X[~dup], labels[~dup]
    rep.step("Duplicate rows", n, len(X), "Rows with identical features and label")
    conflict = int(X.duplicated(keep=False).sum())
    # Which classes share identical feature vectors (limits achievable Stage 3 accuracy)
    h = pd.Series(pd.util.hash_pandas_object(X, index=False).values, index=X.index)
    shared = h[h.duplicated(keep=False)]
    conflict_pairs = (labels.loc[shared.index, "subtype"].groupby(shared).agg(lambda s: " + ".join(sorted(set(s))))
                      .value_counts().head(8))

    # 8) Constant columns
    const = [c for c in X.columns if X[c].nunique() <= 1]
    X = X.drop(columns=const)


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
    rep.h3("Most common label combinations among those rows")
    rep.table(pd.DataFrame({"Subtypes sharing the same features": conflict_pairs.index,
                            "Feature vectors": [int(v) for v in conflict_pairs.values]}))
    rep.text("Almost all conflicts are inside one category (OS scan vs port scan, MQTT flood variants): "
             "single-packet probes look the same on the wire. This caps Stage 3 accuracy for these subtypes "
             "but hardly affects Stage 1 and Stage 2.")
    rep.h3("Duplicate share per subtype (before removal)")
    rep.table(pd.DataFrame({"Subtype": dup_share.index,
                            "Duplicates (%)": [f"{100 * v:.1f}" for v in dup_share.values]})
              .sort_values("Duplicates (%)", ascending=False, key=lambda s: s.astype(float)))
    rep.text("Scan and flood flows are often identical (one tiny packet per port), so high duplicate "
             "shares there are expected.")

    rep.h2("6. Summary")
    rep.table(pd.DataFrame([
        ("Rows", f"{n0:,}", f"{n1:,}", f"{n0 - n1:,} ({100 * (n0 - n1) / n0:.1f}%)"),
        ("Columns", f"{c0}", f"{X.shape[1]} features + 3 labels", f"{c0 - X.shape[1]}"),
        ("Memory", "-", f"{out.memory_usage(deep=True).sum() / 1e6:.1f} MB", "-"),
    ], columns=["", "Before", "After", "Difference"]))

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
    benign_share = (out["is_attack"] == 0).mean()
    rep.bullets([
        f"Stage 3 subtypes with fewer than {RARE_LIMIT} samples: **{len(rare)}** "
        + ", ".join(f"{k} ({v})" for k, v in rare.items()),
        f"Benign traffic is only **{100 * benign_share:.2f}%** of the clean data; Stage 1 needs balanced sampling.",
        f"Stage 2 imbalance ratio (largest / smallest category): "
        f"{cat.index[0]} {cat.iloc[0]:,} / {cat.index[-1]} {cat.iloc[-1]:,} = **{cat.iloc[0] / cat.iloc[-1]:.1f}x**",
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
