"""
Preprocessing: stratified train/val/test split, balanced per-stage training sets and a scaler
fitted on the training split only.

Run: python src/04_preprocess.py datasense2025      (or iomt2024, ciciot2023, all)

Output (data/splits/<dataset>/):
  train/, val/, test/        full splits with the real class distribution, unscaled features
  stage1_train.parquet       benign vs attack, each class capped
  stage2_train.parquet       attacks only, each category capped
  stage3_train.parquet       attacks only, rare subtypes removed, each subtype capped
  scaler.joblib              log1p + StandardScaler, fitted on the train split only
  meta.json                  features, classes, class weights and the decisions used
Report: results/reports/<dataset>_preprocessing_report.md
"""
import json
import shutil
import sys
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

from config import DATA_PROCESSED, RANDOM_STATE, RESULTS, ROOT
from report_utils import CleaningReport

SPLITS = ROOT / "data" / "splits"
LABELS = ["is_attack", "category", "subtype"]
FRACTIONS = (0.70, 0.10, 0.20)  # train / val / test (supervisor's request)
RARE_LIMIT = 100                # subtypes with fewer samples (whole dataset) are left out of Stage 3

# Per-class caps for the balanced training sets (stage 1, stage 2, stage 3); None keeps every row.
# Rows above the cap are dropped at random (undersampling); the remaining imbalance is handled
# with class weights, which are written to meta.json for the models.
CAPS = {
    "ciciot2023": (1_000_000, 500_000, 100_000),
    "iomt2024": (200_000, 200_000, 100_000),
    "datasense2025": (None, None, None),
}
TITLES = {
    "ciciot2023": "CIC-IoT-2023",
    "iomt2024": "IoMT CIC-BCCC 2024",
    "datasense2025": "DataSense CIC-IIoT 2025",
}


def load_parts(name):
    """Yield the clean data part by part (CIC-IoT-2023 is stored as 169 Parquet parts)."""
    folder = DATA_PROCESSED / name
    if folder.is_dir():
        for path in sorted(folder.glob("*.parquet")):
            yield path.stem, pd.read_parquet(path)
    else:
        yield "part-000", pd.read_parquet(DATA_PROCESSED / f"{name}.parquet")


def fix_labels(name, df):
    if name == "datasense2025":
        # Port columns were dropped as leakage, so subtypes that differ only by port are merged
        df["subtype"] = df["subtype"].str.replace(r"-port-\d+$", "", regex=True)
    return df


def assign_split(subtype, rng):
    """Exact stratified split: inside every subtype, shuffle the rows and cut at 70% and 85%."""
    split = np.full(len(subtype), "test", dtype=object)
    groups = pd.Series(np.arange(len(subtype))).groupby(subtype.to_numpy()).indices
    for idx in groups.values():
        idx = rng.permutation(idx)
        a = int(round(len(idx) * FRACTIONS[0]))
        b = int(round(len(idx) * (FRACTIONS[0] + FRACTIONS[1])))
        split[idx[:a]] = "train"
        split[idx[a:b]] = "val"
    return split


def log_transform(X):
    """log(1 + x) tames heavy-tailed counters and rates; tiny negative clock errors are clipped to 0."""
    return np.log1p(np.clip(X.to_numpy(dtype=np.float64), 0, None))


def class_weights(counts):
    """'Balanced' weights: n_samples / (n_classes * n_class)."""
    total, k = counts.sum(), len(counts)
    return {str(c): round(float(total / (k * n)), 4) for c, n in counts.items()}


def run(name):
    t0 = time.time()
    rng = np.random.default_rng(RANDOM_STATE)
    out = SPLITS / name
    shutil.rmtree(out, ignore_errors=True)
    for s in ("train", "val", "test"):
        (out / s).mkdir(parents=True)
    rep = CleaningReport(TITLES[name], kind="Preprocessing Report")
    print(f"=== {TITLES[name]}")

    # ---------------- Pass 0: assign splits over the whole dataset at once ----------------
    # Splitting part by part (CIC-IoT-2023 has 169 parts) adds rounding error for small subtypes,
    # so the stratified cut is made once on all rows and then applied to each part.
    sub_parts = [fix_labels(name, d[["subtype"]].copy())["subtype"] for _, d in load_parts(name)]
    offsets = np.cumsum([0] + [len(s) for s in sub_parts])
    all_split = assign_split(pd.Series(pd.Categorical(pd.concat(sub_parts, ignore_index=True))), rng)
    del sub_parts

    # ---------------- Pass 1: split, save, fit the scaler on train only ----------------
    scaler = StandardScaler()
    counts = []
    features = None
    raw_subtypes = set()
    hashes = {"train": [], "val": [], "test": []}  # row fingerprints for the overlap check
    for i, (part_name, df) in enumerate(load_parts(name)):
        if features is None:
            features = [c for c in df.columns if c not in LABELS]
        raw_subtypes.update(df["subtype"].unique())
        df = fix_labels(name, df)
        df["split"] = all_split[offsets[i]:offsets[i + 1]]
        for s in ("train", "val", "test"):
            part = df[df["split"] == s].drop(columns="split")
            part.to_parquet(out / s / f"{part_name}.parquet", index=False)
            hashes[s].append(pd.util.hash_pandas_object(part[features + LABELS], index=False).to_numpy())
        train = df[df["split"] == "train"]
        if len(train):
            scaler.partial_fit(log_transform(train[features]))
        counts.append(df.groupby(["split"] + LABELS).size())
        print(f"  pass 1: {part_name}  {time.time() - t0:.0f}s", flush=True)
    counts = pd.concat(counts).groupby(level=[0, 1, 2, 3]).sum().rename("n").reset_index()

    # Rare subtypes are judged on the whole dataset after the label fix
    totals = counts.groupby("subtype")["n"].sum()
    rare = sorted(totals[(totals < RARE_LIMIT)].index.drop("benign", errors="ignore"))
    train_counts = counts[counts["split"] == "train"]

    # ---------------- Pass 2: balanced per-stage training sets ----------------
    cap1, cap2, cap3 = CAPS[name]
    n1 = train_counts.groupby("is_attack")["n"].sum()
    n2 = train_counts[train_counts["is_attack"] == 1].groupby("category")["n"].sum()
    n3 = train_counts[(train_counts["is_attack"] == 1) & ~train_counts["subtype"].isin(rare)].groupby("subtype")["n"].sum()
    frac = lambda n, cap: {k: 1.0 if cap is None else min(1.0, cap / v) for k, v in n.items()}
    f1, f2, f3 = frac(n1, cap1), frac(n2, cap2), frac(n3, cap3)

    stage = {1: [], 2: [], 3: []}
    for path in sorted((out / "train").glob("*.parquet")):
        tr = pd.read_parquet(path)
        keep1 = rng.random(len(tr)) < tr["is_attack"].map(f1).to_numpy()
        stage[1].append(tr[keep1])
        att = tr[tr["is_attack"] == 1]
        keep2 = rng.random(len(att)) < att["category"].map(f2).to_numpy()
        stage[2].append(att[keep2])
        att3 = att[~att["subtype"].isin(rare)]
        keep3 = rng.random(len(att3)) < att3["subtype"].map(f3).to_numpy()
        stage[3].append(att3[keep3])
    target = {1: "is_attack", 2: "category", 3: "subtype"}
    stage_counts, weights = {}, {}
    for s in (1, 2, 3):
        d = pd.concat(stage[s], ignore_index=True).sample(frac=1.0, random_state=RANDOM_STATE)
        d.to_parquet(out / f"stage{s}_train.parquet", index=False)
        stage_counts[s] = d[target[s]].value_counts()
        weights[s] = class_weights(stage_counts[s])
        print(f"  stage {s} train: {len(d):,} rows, {len(stage_counts[s])} classes")
    del stage

    # Stage 3 is hierarchical: one model per attack category, choosing among that category's subtypes
    s3 = stage_counts[3].rename("n").reset_index()
    sub_cat = dict(zip(train_counts["subtype"], train_counts["category"]))
    s3["category"] = s3["subtype"].map(sub_cat)
    families = {cat: sorted(g["subtype"]) for cat, g in s3.groupby("category")}
    family_weights = {cat: class_weights(g.set_index("subtype")["n"]) for cat, g in s3.groupby("category")}

    # ---------------- Consistency checks (stop on failure) ----------------
    checks = []
    all_h = {s: np.concatenate(h) for s, h in hashes.items()}
    for a, b in (("train", "val"), ("train", "test"), ("val", "test")):
        shared = len(np.intersect1d(all_h[a], all_h[b]))
        checks.append((f"No identical rows shared by {a} and {b}", shared == 0, f"{shared} shared"))
    del all_h, hashes
    pv = counts.pivot_table(index="subtype", columns="split", values="n", aggfunc="sum", fill_value=0)
    big = pv[pv.sum(axis=1) >= RARE_LIMIT]
    share = big.div(big.sum(axis=1), axis=0)
    dev = max(abs(share[s] - f).max() for s, f in zip(("train", "val", "test"), FRACTIONS))
    checks.append(("Every subtype split 70/10/20 (max deviation < 1 point)", dev < 0.01, f"max deviation {100 * dev:.2f} points"))
    missing = [c for c in pv.index if c not in rare and (pv.loc[c, ["train", "val", "test"]] == 0).any()]
    checks.append(("Every non-rare subtype present in train, val and test", not missing, ", ".join(missing) or "all present"))
    total_clean = int(counts["n"].sum())
    checks.append(("Split rows add up to the cleaned dataset", total_clean == int(pv.values.sum()), f"{total_clean:,} rows"))
    for txt, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {txt}: {detail}")
    if not all(ok for _, ok, _ in checks):
        raise SystemExit("CONSISTENCY CHECK FAILED - see above")

    joblib.dump({"scaler": scaler, "features": features, "transform": "log1p(clip(x, 0)) then StandardScaler"},
                out / "scaler.joblib")
    meta = {
        "dataset": name, "features": features, "fractions": FRACTIONS, "random_state": RANDOM_STATE,
        "caps_per_class": dict(zip(["stage1", "stage2", "stage3"], CAPS[name])),
        "rare_subtypes_removed_from_stage3": rare,
        "classes": {f"stage{s}": [str(c) for c in sorted(stage_counts[s].index)] for s in (1, 2, 3)},
        "class_weights": {f"stage{s}": weights[s] for s in (1, 2, 3)},
        "stage3_families": families,
        "stage3_family_class_weights": family_weights,
        "scaler": "scaler.joblib: log1p(clip(x, 0)) then StandardScaler fitted on the train split only",
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # ---------------- Report ----------------
    split_n = counts.groupby("split")["n"].sum()
    total = int(split_n.sum())
    rep.h2("1. Decisions")
    rep.bullets([
        f"Split: {int(FRACTIONS[0] * 100)}% train / {int(FRACTIONS[1] * 100)}% validation / "
        f"{int(FRACTIONS[2] * 100)}% test, stratified by subtype (exact cut inside every subtype).",
        "Validation and test keep the real class distribution; balancing touches the training data only.",
        "Balancing: classes above the cap are undersampled at random; class weights cover the rest.",
        f"Stage 3 leaves out subtypes with fewer than {RARE_LIMIT} samples in the whole dataset; "
        "they still count in Stages 1 and 2.",
        "Scaling: log(1 + x) then standardisation, fitted on the train split only and saved for the models. "
        "Stored data stays unscaled (XGBoost does not need scaling; KNN and CNN apply the saved scaler).",
    ] + (["DataSense: subtypes that differ only by destination port were merged "
          f"({len(raw_subtypes)} → {counts['subtype'].nunique()} subtypes), because port columns were dropped as leakage."]
         if name == "datasense2025" else []))

    rep.h2("2. Split sizes")
    rep.table(pd.DataFrame({
        "Split": ["train", "val", "test", "total"],
        "Rows": [int(split_n.get(s, 0)) for s in ("train", "val", "test")] + [total],
        "Share (%)": [f"{100 * split_n.get(s, 0) / total:.2f}" for s in ("train", "val", "test")] + ["100.00"],
    }))

    rep.h3("Per subtype")
    pv = counts.pivot_table(index="subtype", columns="split", values="n", aggfunc="sum", fill_value=0)
    pv = pv.reindex(columns=["train", "val", "test"]).assign(total=lambda d: d.sum(axis=1)).sort_values("total", ascending=False)
    rep.table(pd.DataFrame({
        "Subtype": pv.index, "Train": [int(v) for v in pv["train"]], "Val": [int(v) for v in pv["val"]],
        "Test": [int(v) for v in pv["test"]], "Total": [int(v) for v in pv["total"]],
        "Stage 3": ["left out (rare)" if s in rare else ("-" if s == "benign" else "yes") for s in pv.index],
    }))

    rep.h2("3. Balanced training sets per stage")
    caps_text = {s: ("none" if c is None else f"{c:,} per class") for s, c in zip((1, 2, 3), CAPS[name])}
    for s, label in ((1, "Stage 1: benign / attack"), (2, "Stage 2: attack category"), (3, "Stage 3: attack subtype")):
        rep.h3(f"{label} (cap: {caps_text[s]})")
        vc = stage_counts[s]
        names = [("Benign" if c == 0 else "Attack") if s == 1 else c for c in vc.index]
        avail = {1: n1, 2: n2, 3: n3}[s]
        rep.table(pd.DataFrame({
            "Class": names,
            "Available in train": [int(avail[c]) for c in vc.index],
            "Used": [int(v) for v in vc.values],
            "Share (%)": [f"{100 * v / vc.sum():.2f}" for v in vc.values],
            "Class weight": [weights[s][str(c)] for c in vc.index],
        }))
        rep.text(f"Total: **{int(vc.sum()):,} rows**, imbalance (largest / smallest): **{vc.max() / vc.min():.1f}x**.")

    rep.h2("4. Scaling")
    rep.text(f"`StandardScaler` fitted on **{int(split_n.get('train', 0)):,} training rows** after `log(1 + x)`. "
             f"{len(features)} features. Validation and test never influence the scaler.")

    rep.h2("5. Stage 3 families (hierarchical)")
    rep.text("Stage 3 has one model per attack category; it only chooses among the subtypes of the category "
             "predicted by Stage 2. A category with a single subtype needs no model.")
    rep.table(pd.DataFrame([(cat, len(subs), ", ".join(subs)) for cat, subs in families.items()],
                           columns=["Category", "Subtypes", "Members"]))

    rep.h2("6. Consistency checks")
    rep.table(pd.DataFrame([(t, "PASS" if ok else "FAIL", d) for t, ok, d in checks],
                           columns=["Check", "Result", "Detail"]))

    rep.h2("7. Output files")
    rep.bullets([
        f"`data/splits/{name}/train/`, `val/`, `test/`: full splits, unscaled",
        f"`data/splits/{name}/stage1_train.parquet`, `stage2_train.parquet`, `stage3_train.parquet`: balanced training sets",
        f"`data/splits/{name}/scaler.joblib`: fitted scaler + feature order",
        f"`data/splits/{name}/meta.json`: classes, class weights, decisions",
        f"Run time: {time.time() - t0:.0f} s",
    ])
    rep_dir = RESULTS / "reports"
    rep_dir.mkdir(parents=True, exist_ok=True)
    rep.save(rep_dir / f"{name}_preprocessing_report.md")
    print(f"  done in {time.time() - t0:.0f}s\n")


if __name__ == "__main__":
    names = sys.argv[1:] or ["all"]
    if names == ["all"]:
        names = ["datasense2025", "iomt2024", "ciciot2023"]
    for n in names:
        if n not in CAPS:
            raise SystemExit(f"Unknown dataset: {n}. Choose from {list(CAPS)} or 'all'.")
        run(n)
