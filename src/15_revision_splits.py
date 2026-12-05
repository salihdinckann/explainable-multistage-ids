"""
Revision step 1: recover device / time information for the clean rows and build the generalisation splits.

Run: python src/15_revision_splits.py

The baseline data files are only read, never changed. The cleaning steps of 01 / 02 are repeated with the identity
and time columns carried along as metadata (never as features). The result must equal the stored clean data value
by value, otherwise the script stops.

Splits (DataSense and IoMT; CIC-IoT-2023 has no device, host or time column, so only its random split exists):
  random   the baseline 70/10/20 split, reproduced and checked against the stored files
  time     chronological inside every subtype: first 70% train, next 10% validation, last 20% test. Training and
           validation rows closer than EMBARGO seconds to the next part are dropped.
  device   DataSense only: 5 folds of disjoint devices (3 folds train, 1 validation, 1 test; each device tested once)

Output: data/revision/<dataset>.parquet (features, labels, metadata, split columns), results/revision/splits.json
"""
import importlib
import json

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

from config import DATA_PROCESSED, DATASETS, RANDOM_STATE, RESULTS, ROOT

pre = importlib.import_module("04_preprocess")
iomt = importlib.import_module("02_clean_iomt")
LABELS = ["is_attack", "category", "subtype"]
EMBARGO = {"datasense2025": 5, "iomt2024": 10}   # seconds
OUT = ROOT / "data" / "revision"


def downcast(X):
    for c in X.columns:
        X[c] = pd.to_numeric(X[c], downcast="float" if X[c].dtype.kind == "f" else "integer")
    return X


def finish(name, X, labels, meta):
    """Duplicate removal as in the cleaning scripts, then the value-by-value check against the stored clean data."""
    X = downcast(X.copy())
    keep = ~pd.concat([X, labels], axis=1).duplicated()
    stored = pd.read_parquet(DATA_PROCESSED / f"{name}.parquet")
    new = pd.concat([X[keep], labels[keep]], axis=1).reset_index(drop=True)
    if not new[list(stored.columns)].equals(stored):
        pd.testing.assert_frame_equal(new[list(stored.columns)], stored, check_dtype=False)
    return pd.concat([pre.fix_labels(name, stored), meta[keep].reset_index(drop=True)], axis=1)


def datasense():
    df = pd.concat([pd.read_csv(DATASETS["datasense2025"] / f, low_memory=False)
                    for f in ("attack_samples_1sec.csv", "benign_samples_1sec.csv")], ignore_index=True)
    labels = pd.DataFrame({"is_attack": (df["label1"] == "attack").astype("int8"),
                           "category": df["label2"].str.strip().str.lower(),
                           "subtype": df["label4"].str.strip().str.lower()})
    meta = pd.DataFrame({"m_device": df["device_name"],
                         "m_time": pd.to_datetime(df["timestamp_start"], utc=True, format="mixed")})
    drop = ["device_name", "device_mac", "timestamp", "timestamp_start", "timestamp_end",
            "label_full", "label1", "label2", "label3", "label4"]
    X = df.drop(columns=drop + [c for c in df.columns if c.startswith("log_")]).select_dtypes("number")
    X = X.replace([np.inf, -np.inf], np.nan)
    ok = ~X.isna().any(axis=1) & (X["network_packets_all_count"] != 0)
    return finish("datasense2025", X[ok], labels[ok], meta[ok])


def iomt2024():
    df = pd.concat([pd.read_csv(p, low_memory=False) for p in sorted(DATASETS["iomt2024"].glob("*.csv"))],
                   ignore_index=True)
    df = df[~df["Attack Name"].isin(iomt.NON_TCP_ATTACKS)]
    labels = pd.DataFrame({"is_attack": df["Label"].astype("int8"), "category": df["Attack Name"].map(iomt.CATEGORY_MAP),
                           "subtype": df["Attack Name"].str.lower().str.replace(" ", "_", regex=False)})
    labels.loc[labels["subtype"] == "benign_traffic", "subtype"] = "benign"
    meta = pd.DataFrame({"m_src": df["Src IP"], "m_dst": df["Dst IP"],
                         "m_time": pd.to_datetime(df["Timestamp"], format="%d/%m/%Y %I:%M:%S %p").dt.tz_localize("UTC")})
    X = df.drop(columns=iomt.LEAKY_COLS + iomt.LABEL_COLS).replace([np.inf, -np.inf], np.nan)
    ok = ~X.isna().any(axis=1) & ~(X[[c for c in X.columns if "IAT" in c]] < 0).any(axis=1)
    return finish("iomt2024", X[ok], labels[ok], meta[ok])


def check_random(name, df):
    """The reproduced random split must give exactly the rows stored by 04_preprocess.py, in the same order."""
    cols = [c for c in df.columns if not c.startswith(("m_", "s_"))]
    for s in ("train", "val", "test"):
        stored = pd.concat([pd.read_parquet(p) for p in sorted((pre.SPLITS / name / s).glob("*.parquet"))])
        mine = df.loc[df["s_random"] == s, cols].reset_index(drop=True)
        pd.testing.assert_frame_equal(mine[list(stored.columns)], stored.reset_index(drop=True), check_dtype=False)


def time_split(df, embargo):
    part = pd.Series("", index=df.index, dtype=object)
    for _, g in df.groupby("subtype"):
        t = g["m_time"].sort_values(kind="stable")
        n = len(t)
        t_val, t_test = t.iloc[int(round(0.7 * n))], t.iloc[int(round(0.8 * n))]
        gap = pd.Timedelta(seconds=embargo)
        # cut on time values, so rows with the same time stamp always stay together
        part[t.index[t < t_val - gap]] = "train"
        part[t.index[(t >= t_val) & (t < t_test - gap)]] = "val"
        part[t.index[t >= t_test]] = "test"
    return part


def device_folds(df):
    skf = StratifiedGroupKFold(5, shuffle=True, random_state=RANDOM_STATE)
    fold = np.full(len(df), -1)
    for i, (_, te) in enumerate(skf.split(df, df["category"], df["m_device"])):
        fold[te] = i
    return fold


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    info = {}
    for name, build in (("datasense2025", datasense), ("iomt2024", iomt2024)):
        df = build()
        rng = np.random.default_rng(RANDOM_STATE)
        df["s_random"] = pre.assign_split(pd.Series(pd.Categorical(df["subtype"])), rng)
        check_random(name, df)
        df["s_time"] = time_split(df, EMBARGO[name])
        # cluster = unit resampled by the bootstrap: device x subtype recording, or subtype x minute
        if name == "datasense2025":
            df["s_fold"] = device_folds(df)
            df["m_cluster"] = df["m_device"] + "|" + df["subtype"]
        else:
            df["m_cluster"] = df["subtype"] + "|" + df["m_time"].dt.floor("min").astype(str)
        df.to_parquet(OUT / f"{name}.parquet", index=False)

        e = {"rows": len(df), "clean_data_match": True, "random_split_match": True, "clusters": int(df["m_cluster"].nunique()),
             "time_counts": df["s_time"].replace("", "embargo").value_counts().to_dict()}
        tc = df[df["s_time"] != ""].groupby(["subtype", "s_time"]).size().unstack(fill_value=0)
        e["time_subtypes_missing_a_part"] = tc.index[(tc.reindex(columns=["train", "val", "test"], fill_value=0) == 0).any(axis=1)].tolist()
        days = df.groupby("is_attack")["m_time"].agg(lambda t: sorted(t.dt.date.astype(str).unique()))
        e["days"] = {"benign": days[0], "attack": days[1]}
        e["days_shared_by_benign_and_attack"] = sorted(set(days[0]) & set(days[1]))
        if name == "datasense2025":
            e["fold_devices"] = {int(f): sorted(g["m_device"].unique()) for f, g in df.groupby("s_fold")}
            e["devices_per_category"] = df.groupby("category")["m_device"].nunique().to_dict()
            e["subtypes_on_one_device"] = [s for s, n in df.groupby("subtype")["m_device"].nunique().items() if n == 1]
            e["fold_category_counts"] = {int(f): g["category"].value_counts().to_dict() for f, g in df.groupby("s_fold")}
        else:
            hosts = {}
            for s, g in df.groupby("subtype"):
                pair = (g["m_src"] + ">" + g["m_dst"]).value_counts(normalize=True)
                hosts[s] = {"rows": len(g), "src_hosts": int(g["m_src"].nunique()), "dst_hosts": int(g["m_dst"].nunique()),
                            "top_src": [g["m_src"].value_counts().index[0], round(float(g["m_src"].value_counts(normalize=True).iloc[0]), 4)],
                            "top_pair_share": round(float(pair.iloc[0]), 4)}
            e["hosts"] = hosts
        info[name] = e
        print(f"\n=== {name}: clean data and random split reproduced exactly")
        print(json.dumps({k: v for k, v in e.items() if k != "fold_devices"}, indent=1, default=str), flush=True)
    (RESULTS / "revision").mkdir(parents=True, exist_ok=True)
    (RESULTS / "revision" / "splits.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
