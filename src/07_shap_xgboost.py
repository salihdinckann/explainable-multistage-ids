"""
SHAP analysis of the XGBoost multi-stage models (exact TreeSHAP on the GPU, pred_contribs=True).

Run: python src/07_shap_xgboost.py            (all datasets; needs 06_train_models.py xgboost)

Explained on test rows (up to 300 per class):
  Stage 1 and Stage 2 models            global importance (mean |SHAP|) + Stage 1 beeswarm
  Stage 3 model of the largest family   one correctly classified alarm explained (local)

Output:
  results/figures/shap/<dataset>_stage{1,2}_importance.png, <dataset>_stage1_beeswarm.png, <dataset>_local.png
  results/metrics/shap_<dataset>.json   importance values and dominance shares (used by the report)
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
import xgboost as xgb

from config import FIGURES, MODELS, RANDOM_STATE, RESULTS, ROOT

SPLITS = ROOT / "data" / "splits"
TITLES = {"ciciot2023": "CIC-IoT-2023", "iomt2024": "IoMT CIC-BCCC 2024", "datasense2025": "DataSense CIC-IIoT 2025"}
PER_CLASS, TOP = 300, 12
OUT = FIGURES / "shap"


def load_split(name, split):
    return pd.concat([pd.read_parquet(p) for p in sorted((SPLITS / name / split).glob("*.parquet"))], ignore_index=True)


def sample_per_class(df, col, n):
    return pd.concat([g.sample(min(len(g), n), random_state=RANDOM_STATE) for _, g in df.groupby(col)])


def booster(name, tag):
    b = xgb.Booster()
    b.load_model(MODELS / "xgboost" / name / f"{tag}.json")
    b.set_param({"device": "cuda"})
    return b


def best_range(b):
    """Use only the trees kept by early stopping, i.e. exactly the model that produced the test scores."""
    best = b.attr("best_iteration")
    return (0, int(best) + 1) if best is not None else (0, 0)


def contribs(b, X):
    c = b.predict(xgb.DMatrix(X), pred_contribs=True, iteration_range=best_range(b))
    return c[..., :-1]


def importance_plot(imp, title, path):
    top = imp.head(TOP)[::-1]
    fig, ax = plt.subplots(figsize=(7, 0.33 * len(top) + 1.3))
    ax.barh(top.index, top.values, color="#2f6db5")
    ax.set_xlabel("mean |SHAP value|")
    ax.set_title(title, fontsize=10.5)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def run(name):
    meta = json.loads((SPLITS / name / "meta.json").read_text(encoding="utf-8"))
    feats, rare, fams = meta["features"], set(meta["rare_subtypes_removed_from_stage3"]), meta["stage3_families"]
    test = load_split(name, "test")
    out = {"dataset": name, "stages": {}}
    for s, rows, col in ((1, test, "is_attack"), (2, test[test["is_attack"] == 1], "category")):
        smp = sample_per_class(rows, col, PER_CLASS)
        sv = contribs(booster(name, f"stage{s}"), smp[feats])
        mean_abs = np.abs(sv).mean(axis=0) if sv.ndim == 2 else np.abs(sv).mean(axis=(0, 1))
        imp = pd.Series(mean_abs, index=feats).sort_values(ascending=False)
        share = imp / imp.sum()
        out["stages"][str(s)] = {"rows": len(smp), "top": {k: round(float(v), 5) for k, v in imp.head(10).items()},
                                 "top1_share": round(float(share.iloc[0]), 4), "top5_share": round(float(share.iloc[:5].sum()), 4)}
        stage_name = "Stage 1 (benign / attack)" if s == 1 else "Stage 2 (attack category)"
        importance_plot(imp, f"{TITLES[name]} - {stage_name}: global feature importance",
                        OUT / f"{name}_stage{s}_importance.png")
        if s == 1:
            plt.figure()
            shap.summary_plot(sv, smp[feats], max_display=TOP, show=False, plot_size=(7.5, 5.8))
            plt.title(f"{TITLES[name]} - Stage 1: right = towards attack", fontsize=10)
            plt.tight_layout()
            plt.savefig(OUT / f"{name}_stage1_beeswarm.png", dpi=160)
            plt.close("all")

    # Local explanation: a correctly classified row of the largest multi-subtype family
    att = test[(test["is_attack"] == 1) & ~test["subtype"].isin(rare)]
    multi = [c for c, subs in fams.items() if len(subs) > 1]
    fam = max(multi, key=lambda c: (att["category"] == c).sum())
    subs = fams[fam]
    common = att.loc[att["category"] == fam, "subtype"].value_counts().index[0]
    b3 = booster(name, f"stage3_{fam}")
    cand = att[att["subtype"] == common].sample(200, random_state=RANDOM_STATE)
    pred = np.asarray(subs)[b3.predict(xgb.DMatrix(cand[feats]), iteration_range=best_range(b3)).argmax(1)]
    row = cand[pred == common].iloc[[0]]
    k = subs.index(common)
    sv = contribs(b3, row[feats])[0, k]
    contrib = pd.Series(sv, index=feats)
    top = contrib.reindex(contrib.abs().sort_values(ascending=False).index[:10])[::-1]
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    ax.barh([f"{f} = {row[f].iloc[0]:.3g}" for f in top.index], top.values,
            color=["#2f6db5" if v > 0 else "#c0392b" for v in top.values])
    ax.axvline(0, color="#888", lw=1)
    ax.set_xlabel("SHAP value for the predicted subtype\n(blue = pushes towards it, red = pushes away)")
    ax.set_title(f"{TITLES[name]}: why this {fam.upper()} alarm was labelled {common}", fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / f"{name}_local.png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    out["local"] = {"family": fam, "subtype": common,
                    "top": {f: [float(row[f].iloc[0]), round(float(contrib[f]), 4)] for f in top.index[::-1]}}
    (RESULTS / "metrics" / f"shap_{name}.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(f"{TITLES[name]}: stage1 top {list(out['stages']['1']['top'])[:3]}, top1 share "
          f"{out['stages']['1']['top1_share']:.2f} | local: {fam} -> {common}", flush=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for n in sys.argv[1:] or ["datasense2025", "iomt2024", "ciciot2023"]:
        run(n)
