"""
Diagnostic: multi-stage vs single-stage detection at the SAME attack detection rate (saved XGBoost models).

Run: python src/14_matched_operating_point.py

The stored comparison uses each model's default decision rule, so the two models sit at different operating points.
Here both give one attack score per record (Stage 1: P(attack); single-stage: 1 - P(benign)). For every target
detection rate the threshold is chosen on the validation split and the rates are reported on the test split.
Rows of rare subtypes are left out for both models, so the denominators are identical.

Note: validation data was also used for early stopping of these saved models, so this is a diagnostic. The final
experiments use separate early-stopping, calibration and threshold-selection parts.

Output: results/revision/matched_operating_point.json
"""
import json

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from xgboost import XGBClassifier

from config import MODELS, RESULTS, ROOT

SPLITS = ROOT / "data" / "splits"
TARGETS = (0.95, 0.98, 0.99, 0.995)


def load(name, split, rare):
    df = pd.concat([pd.read_parquet(p) for p in sorted((SPLITS / name / split).glob("*.parquet"))], ignore_index=True)
    return df[~df["subtype"].isin(rare)]


def rates(y, score, thr):
    pred = score >= thr
    return float((~pred & (y == 1)).sum() / (y == 1).sum()), float((pred & (y == 0)).sum() / (y == 0).sum())


out = {}
for name in ("datasense2025", "iomt2024", "ciciot2023"):
    meta = json.loads((SPLITS / name / "meta.json").read_text(encoding="utf-8"))
    stored = json.loads((RESULTS / "metrics" / f"xgboost_{name}.json").read_text(encoding="utf-8"))
    feats, rare = meta["features"], meta["rare_subtypes_removed_from_stage3"]
    m1, ms = XGBClassifier(), XGBClassifier()
    m1.load_model(MODELS / "xgboost" / name / "stage1.json")
    ms.load_model(MODELS / "xgboost" / name / "single_stage.json")
    single_cls = sorted(pd.read_parquet(SPLITS / name / "single_train.parquet", columns=["subtype"])["subtype"].unique())
    b, a = single_cls.index("benign"), meta["classes"]["stage1"].index("1")

    data = {}
    for split in ("val", "test"):
        df = load(name, split, rare)
        X = df[feats].to_numpy(np.float32)
        P = ms.predict_proba(X)
        data[split] = (df["is_attack"].to_numpy(), m1.predict_proba(X)[:, a], 1.0 - P[:, b], P.argmax(1) != b)
    yv, v1, vs, _ = data["val"]
    yt, t1, ts, argmax_attack = data["test"]

    far_multi = rates(yt, t1, 0.5)[1]
    far_single = float((argmax_attack & (yt == 0)).sum() / (yt == 0).sum())
    ok = (abs(far_multi - stored["chained"]["false_alarm_rate"]) < 1e-6
          and abs(far_single - stored["single_stage"]["false_alarm_rate"]) < 1e-6)
    res = {"reproduces_stored_rates": ok, "test_benign": int((yt == 0).sum()), "test_attack": int((yt == 1).sum()),
           "auc_multi": float(roc_auc_score(yt, t1)), "auc_single": float(roc_auc_score(yt, ts)),
           "default_far": [far_multi, far_single], "matched": []}
    print(f"\n{name}: reproduces stored={ok}  AUC multi {res['auc_multi']:.5f}  single {res['auc_single']:.5f}  "
          f"default FAR multi {far_multi:.3%} single {far_single:.3%}", flush=True)
    for target in TARGETS:
        row = {"target": target}
        for key, v, t in (("multi", v1, t1), ("single", vs, ts)):
            thr = float(np.quantile(v[yv == 1], 1 - target))
            miss, far = rates(yt, t, thr)
            row[key] = {"threshold": thr, "detection": 1 - miss, "false_alarm": far}
        res["matched"].append(row)
        print(f"  target {target:.1%}:  multi det {row['multi']['detection']:.3%} FAR {row['multi']['false_alarm']:.3%}"
              f"  |  single det {row['single']['detection']:.3%} FAR {row['single']['false_alarm']:.3%}", flush=True)
    out[name] = res

(RESULTS / "revision").mkdir(parents=True, exist_ok=True)
(RESULTS / "revision" / "matched_operating_point.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
