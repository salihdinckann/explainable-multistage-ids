"""
Live demo: send random test records through the trained multi-stage XGBoost pipeline and explain each decision.

Run:  python src/10_demo.py ciciot2023              (5 records: 1 benign + 4 attacks)
      python src/10_demo.py iomt2024 --n 8 --seed 7
      python src/10_demo.py datasense2025 --subtype ddos_syn-flood

Nothing is trained here: the saved models from 06_train_models.py are loaded and applied to rows of the test split,
which the models never saw. For every record the demo prints the decision path (Stage 1 -> 2 -> 3) with the
model's confidence, the true label, and the three features that pushed the final decision most (exact TreeSHAP on
the same trees that produced the reported test scores).
"""
import argparse
import json
import random
import sys

import numpy as np
import pandas as pd
import xgboost as xgb

from config import MODELS, ROOT

SPLITS = ROOT / "data" / "splits"
TITLES = {"ciciot2023": "CIC-IoT-2023", "iomt2024": "IoMT CIC-BCCC 2024", "datasense2025": "DataSense CIC-IIoT 2025"}


def load_model(name, tag):
    path = MODELS / "xgboost" / name / f"{tag}.json"
    if not path.exists():
        return None  # category with a single subtype: no model needed
    m = xgb.XGBClassifier()
    m.load_model(path)
    return m


def reasons(model, row, cls_index, feats, k=3):
    """Top-k SHAP contributions towards class `cls_index` for one row (only the trees kept by early stopping)."""
    b = model.get_booster()
    best = b.attr("best_iteration")
    rng = (0, int(best) + 1) if best is not None else (0, 0)
    c = b.predict(xgb.DMatrix(row[feats]), pred_contribs=True, iteration_range=rng)
    sv = c[0, cls_index, :-1] if c.ndim == 3 else c[0, :-1] * (1 if cls_index == 1 else -1)
    top = np.argsort(-np.abs(sv))[:k]
    return [f"{feats[i]} = {row[feats[i]].iloc[0]:.4g} ({'+' if sv[i] > 0 else ''}{sv[i]:.2f})" for i in top]


def pick_rows(name, meta, n, seed, subtype):
    """Sample from one random test part (fast even for the 5.6 M-row CIC-IoT-2023 test split)."""
    rng = random.Random(seed)
    files = sorted((SPLITS / name / "test").glob("*.parquet"))
    rare = set(meta["rare_subtypes_removed_from_stage3"])
    for _ in range(len(files)):
        df = pd.read_parquet(rng.choice(files))
        df = df[~df["subtype"].isin(rare)]
        if subtype:
            df = df[df["subtype"] == subtype]
            if len(df):
                return df.sample(min(n, len(df)), random_state=seed)
            continue
        ben, att = df[df["is_attack"] == 0], df[df["is_attack"] == 1]
        if len(ben) and len(att):
            # one benign record, the attacks spread over different subtypes where possible
            att = att.groupby("subtype").sample(1, random_state=seed).sample(frac=1, random_state=seed)
            parts = [ben.sample(1, random_state=seed), att.head(n - 1)]
            return pd.concat(parts).sample(frac=1, random_state=seed)
    sys.exit(f"no test rows found for subtype '{subtype}'")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", choices=list(TITLES))
    ap.add_argument("--n", type=int, default=5, help="number of records")
    ap.add_argument("--seed", type=int, default=None, help="fix the random choice (default: new records each run)")
    ap.add_argument("--subtype", default=None, help="only records of this subtype, e.g. ddos-udp_flood")
    args = ap.parse_args()
    name = args.dataset
    seed = args.seed if args.seed is not None else random.randrange(10**6)

    meta = json.loads((SPLITS / name / "meta.json").read_text(encoding="utf-8"))
    feats, fams = meta["features"], meta["stage3_families"]
    cls1, cls2 = meta["classes"]["stage1"], meta["classes"]["stage2"]
    m1, m2 = load_model(name, "stage1"), load_model(name, "stage2")
    m3 = {c: load_model(name, f"stage3_{c}") for c in fams}
    rows = pick_rows(name, meta, args.n, seed, args.subtype)

    print(f"\n=== Live demo | {TITLES[name]} | XGBoost multi-stage | {len(rows)} unseen test records (seed {seed})")
    correct = 0
    for i in range(len(rows)):
        row = rows.iloc[[i]]
        true = row["subtype"].iloc[0]
        p_att = float(m1.predict_proba(row[feats])[0, cls1.index("1")])
        print(f"\n[{i + 1}] true label: {true}")
        if p_att < 0.5:
            pred, conf = "benign", 1 - p_att
            print(f"    Stage 1: BENIGN (confidence {conf:.1%})  -> no alarm, pipeline stops here")
            why = reasons(m1, row, 0, feats)
        else:
            print(f"    Stage 1: ATTACK (confidence {p_att:.1%})")
            p2 = m2.predict_proba(row[feats])[0]
            cat = cls2[int(p2.argmax())]
            print(f"    Stage 2: category {cat.upper()} (confidence {p2.max():.1%})")
            subs = fams[cat]
            if m3[cat] is None:
                pred = subs[0]
                print(f"    Stage 3: {pred} (only subtype of this category)")
                why = reasons(m2, row, int(p2.argmax()), feats)
            else:
                p3 = m3[cat].predict_proba(row[feats])[0]
                pred = subs[int(p3.argmax())]
                print(f"    Stage 3: subtype {pred} (confidence {p3.max():.1%})")
                why = reasons(m3[cat], row, int(p3.argmax()), feats)
        ok = pred == true
        correct += ok
        print(f"    Result : {'CORRECT' if ok else 'WRONG (true: ' + true + ')'}")
        print(f"    Why    : " + "\n             ".join(why))
    print(f"\n=== {correct} of {len(rows)} records classified correctly. "
          f"(SHAP value in brackets: + pushes towards the decision, - pushes away)\n")


if __name__ == "__main__":
    main()
