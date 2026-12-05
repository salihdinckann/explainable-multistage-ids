"""
Revision step 4: stability of the SHAP explanations, LIME, and inference speed.

Run: python src/18_revision_xai_latency.py xai [dataset ...]
     python src/18_revision_xai_latency.py latency [dataset ...]      (only when nothing else uses the GPU or CPU)
Needs the "random" runs of 16_revision_experiments.py.

xai      SHAP   exact TreeSHAP importance of the stage 1 and stage 2 models of every training seed, on the same test
                rows: Spearman rank correlation and top-10 overlap (Jaccard) between seeds, and between random halves
                of the explained rows.
         LIME   stage 1 model, LIME_ROWS test records (half benign, half attack). Repeated with LIME_SEEDS random
                seeds: top-5 overlap between repeats, and overlap with the SHAP top-5.
         Deletion test: the top-5 features are replaced by their training medians; the mean change of the log-odds
                against the predicted class is compared for SHAP, LIME and random features.
latency  end-to-end decision time from a ready feature matrix (packet capture and feature extraction excluded).
         Each pipeline only runs the models it needs; its decisions are compared with those of the experiments.
Output: results/revision/xai.json, results/revision/latency.json
"""
import importlib
import itertools
import json
import platform
import sys
import time

import joblib
import numpy as np
import pandas as pd
import torch
import xgboost as xgb
from scipy.stats import spearmanr

from config import RANDOM_STATE

exp = importlib.import_module("16_revision_experiments")
base, OUT = exp.base, exp.OUT
PER_CLASS, TOP_GLOBAL, TOP_LOCAL = 300, 10, 5
LIME_ROWS, LIME_SEEDS, LIME_SAMPLES = 60, 5, 5000
SINGLE_REPS, BATCH_REPS, BATCHES = 300, 10, (1, 100, 10_000)


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b)


def system(name):
    d = joblib.load(OUT / "models" / f"{name}_random_{RANDOM_STATE}" / "system.joblib")
    return d["system"], d["limits"], d["thresholds"]


def update(file, name, value):
    path = OUT / file
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[name] = value
    path.write_text(json.dumps(data, indent=1, default=float), encoding="utf-8")


# ----------------------------------------------------------------------------- explanations
def contributions(booster, X):
    best = booster.attr("best_iteration")
    rng = (0, int(best) + 1) if best is not None else (0, 0)
    return booster.predict(xgb.DMatrix(X), pred_contribs=True, iteration_range=rng)[..., :-1]


def importance(c):
    return np.abs(c).mean(axis=0) if c.ndim == 2 else np.abs(c).mean(axis=(0, 1))


def pairwise(imps):
    pairs = list(itertools.combinations(imps, 2))
    top = [np.argsort(-i)[:TOP_GLOBAL] for i in imps]
    return {"pairs": len(pairs), "spearman_mean": np.mean([spearmanr(a, b)[0] for a, b in pairs]),
            "spearman_min": np.min([spearmanr(a, b)[0] for a, b in pairs]),
            "top10_jaccard_mean": np.mean([jaccard(a, b) for a, b in itertools.combinations(top, 2)]),
            "top10_jaccard_min": np.min([jaccard(a, b) for a, b in itertools.combinations(top, 2)])}


def xai(name):
    from lime.lime_tabular import LimeTabularExplainer
    S, _, _ = system(name)
    feats = S.keep
    pool, _, test, _ = exp.load_data(name, "random", RANDOM_STATE)
    dirs = sorted((OUT / "models").glob(f"{name}_random_*"))
    seeds = [int(d.name.split("_")[-1]) for d in dirs]
    res = {"seeds": seeds, "rows_per_class": PER_CLASS, "shap": {}}

    for stage, rows, col in ((1, test, "is_attack"), (2, test[test["is_attack"] == 1], "category")):
        smp = pd.concat([g.sample(min(len(g), PER_CLASS), random_state=RANDOM_STATE) for _, g in rows.groupby(col)])
        X = smp[feats].to_numpy(np.float32)
        imps = {}
        for d, seed in zip(dirs, seeds):
            if json.loads((d / "info.json").read_text(encoding="utf-8"))["features"] != feats:
                raise SystemExit(f"{d.name}: different feature list")
            b = xgb.Booster()
            b.load_model(d / f"stage{stage}.ubj")
            b.set_param({"device": "cuda"})
            c = contributions(b, X)
            # additivity check: contributions + bias must equal the model's raw output
            if stage == 1 and seed == RANDOM_STATE:
                full = b.predict(xgb.DMatrix(X), pred_contribs=True, iteration_range=(0, int(b.attr("best_iteration")) + 1))
                gap = float(np.abs(full.sum(1) - S.s1["hier"].margin(X)).max())
                res["shap_additivity_max_error"] = gap
                if gap > 1e-2:
                    raise SystemExit(f"SHAP additivity check failed: {gap}")
            imps[seed] = importance(c)
            if seed == RANDOM_STATE:
                rng = np.random.default_rng(RANDOM_STATE)
                halves = []
                for _ in range(10):
                    p = rng.permutation(len(c))
                    halves.append(pairwise([importance(c[p[:len(p) // 2]]), importance(c[p[len(p) // 2:]])]))
        mean_imp = np.mean([i / i.sum() for i in imps.values()], axis=0)
        res["shap"][f"stage{stage}"] = {
            "rows": len(smp), "between_seeds": pairwise(list(imps.values())),
            "between_row_halves": {k: float(np.mean([h[k] for h in halves])) for k in ("spearman_mean", "top10_jaccard_mean")},
            "share_by_seed": {str(s): dict(zip(feats, (i / i.sum()).round(6).tolist())) for s, i in imps.items()},
            "top10": [feats[k] for k in np.argsort(-mean_imp)[:TOP_GLOBAL]],
            "top1_share": float(mean_imp.max())}

    # ---- LIME on the stage 1 model
    m = S.s1["hier"].m.m
    rng = np.random.default_rng(RANDOM_STATE)
    bg = pool[feats].sample(min(5000, len(pool)), random_state=RANDOM_STATE).to_numpy(np.float64)
    med = np.median(pool[feats].to_numpy(np.float32), axis=0)
    pick = pd.concat([test[test["is_attack"] == k].sample(LIME_ROWS // 2, random_state=RANDOM_STATE) for k in (0, 1)])
    X = pick[feats].to_numpy(np.float32)
    base_margin = S.s1["hier"].margin(X)
    sign = np.where(base_margin >= 0, 1.0, -1.0)
    shap_c = contributions(m.get_booster(), X)
    shap_top = np.argsort(-np.abs(shap_c), axis=1)[:, :TOP_LOCAL]
    predict = lambda Z: m.predict_proba(Z.astype(np.float32))
    lime_top = np.empty((LIME_SEEDS, len(X), TOP_LOCAL), dtype=int)
    r2, t0 = [], time.time()
    for s in range(LIME_SEEDS):
        ex = LimeTabularExplainer(bg, feature_names=feats, class_names=["benign", "attack"], discretize_continuous=True,
                                  random_state=RANDOM_STATE + s)
        for i, row in enumerate(X):
            e = ex.explain_instance(row.astype(np.float64), predict, num_features=TOP_LOCAL, num_samples=LIME_SAMPLES, labels=(1,))
            lime_top[s, i] = [k for k, _ in e.as_map()[1]]
            r2.append(e.score if np.isscalar(e.score) else e.score[1])
    lime_seconds = (time.time() - t0) / (LIME_SEEDS * len(X))

    def deletion(top):
        Z = X.copy()
        for i, cols in enumerate(top):
            Z[i, cols] = med[cols]
        return float((sign * (base_margin - S.s1["hier"].margin(Z))).mean())

    res["lime"] = {
        "records": len(X), "repeats": LIME_SEEDS, "samples": LIME_SAMPLES, "seconds_per_explanation": lime_seconds,
        "local_fit_r2_median": float(np.median(r2)),
        "top5_jaccard_between_repeats": float(np.mean([jaccard(lime_top[a, i], lime_top[b, i])
                                                       for i in range(len(X)) for a, b in itertools.combinations(range(LIME_SEEDS), 2)])),
        "top5_jaccard_with_shap": float(np.mean([jaccard(lime_top[s, i], shap_top[i])
                                                 for i in range(len(X)) for s in range(LIME_SEEDS)])),
        "deletion_shap": deletion(shap_top), "deletion_lime": float(np.mean([deletion(lime_top[s]) for s in range(LIME_SEEDS)])),
        "deletion_random": float(np.mean([deletion([rng.choice(len(feats), TOP_LOCAL, replace=False) for _ in X])
                                          for _ in range(20)]))}
    update("xai.json", name, res)
    print(name, json.dumps({"shap": {k: v["between_seeds"] for k, v in res["shap"].items()}, "lime": res["lime"]}, indent=1, default=float), flush=True)


# ----------------------------------------------------------------------------- latency
class Pipelines:
    """Efficient versions of the variants: every model is only run on the records that need it."""

    def __init__(self, S, limits, thr):
        self.S, self.lim, self.thr = S, limits[exp.BUDGET], thr
        self.ci = S.column_category()
        self.att = np.array(S.att)
        self.cols = {c: [S.classes.index(s) for s in S.fam[c]] for c in S.cats}
        self.pos = {g: k for k, g in enumerate(S.att)}              # global class -> attack column

    def hard_classes(self, X, conf=False):
        S = self.S
        P2 = S.s2["hier"].proba(X)
        best = P2.argmax(1)
        col, q = np.zeros(len(X), dtype=int), np.zeros(len(X))
        P2c = exp.temper(P2, S.temp.get("s2", 1.0)) if conf else None
        for k in np.unique(best):
            sel, c = best == k, S.cats[k]
            P3 = S.s3[c].proba(X[sel])
            a = P3.argmax(1)
            col[sel] = [self.pos[self.cols[c][j]] for j in a]
            if conf:
                P3c = exp.temper(P3, S.temp.get(f"s3_{c}", 1.0))
                q[sel] = P2c[sel, k] * P3c[np.arange(len(a)), a]
        return col, q

    def soft_q(self, X):
        S = self.S
        P2, J = exp.temper(S.s2["hier"].proba(X), S.temp.get("s2", 1.0)), S.stage3(X, S.temp)
        return np.where(self.ci[None, :] >= 0, P2[:, np.maximum(self.ci, 0)] * J, 0)

    def finish(self, score, name, classify, X):
        out = np.full(len(X), self.S.b)
        hit = score >= self.thr[name][exp.MAIN]
        if hit.any():
            out[hit] = self.att[classify(hit)]
        return out

    def flat_hier(self, X):
        z, Q, _ = self.S.flat_raw("hier", X)
        return self.finish(z, "flat_hier", lambda h: Q[h].argmax(1), X)

    def hard_hier(self, X):
        z = self.S.s1["hier"].margin(X)
        return self.finish(z, "hard_hier", lambda h: self.hard_classes(X[h])[0], X)

    def soft_cal(self, X):
        z = self.S.s1["hier"].margin(X)
        return self.finish(z, "soft_cal", lambda h: self.soft_q(X[h]).argmax(1), X)

    def verify(self, X, verifier, full=False):
        S, lim = self.S, self.lim
        key = "hier" if verifier == "flat" else "cnn"
        a, b = S.platt["s1"]
        z = a * S.s1["hier"].margin(X) + b
        n = len(X)
        score, VQ, have = z.copy(), np.zeros((n, len(self.att)), dtype=np.float32), np.zeros(n, bool)

        def run_verifier(rows):
            m, Q, _ = S.flat_raw(key, X[rows])
            VQ[rows] = exp.temper(Q, S.temp.get(f"flat_{key}", 1.0))
            have[rows] = True
            a2, b2 = S.platt[f"flat_{key}"]
            return a2 * m + b2

        det = np.ones(n, bool) if full else np.abs(z - lim["t"]) <= lim["band"]
        if det.any():
            score[det] = 0.5 * (z[det] + run_verifier(det))
        name = f"{'full' if full else 'adaptive'}_{verifier}"
        out = np.full(n, S.b)
        hit = np.flatnonzero(score >= self.thr[name][exp.MAIN])
        if len(hit):
            if full:
                low, col = np.ones(len(hit), bool), np.zeros(len(hit), dtype=int)
            else:
                col, q = self.hard_classes(X[hit], conf=True)
                low = (z[hit] >= lim["t"]) & (q <= lim["conf"])
            if low.any():
                rows = hit[low]
                need = np.zeros(n, bool)
                need[rows] = True
                need &= ~have
                if need.any():
                    run_verifier(need)
                col[low] = (self.soft_q(X[rows]) + VQ[rows]).argmax(1)
            out[hit] = self.att[col]
        return out

    def adaptive_flat(self, X):
        return self.verify(X, "flat")

    def full_flat(self, X):
        return self.verify(X, "flat", full=True)

    def adaptive_cnn(self, X):
        return self.verify(X, "cnn")


def set_device(S, device):
    base.DEVICE = device
    for m in [*S.s1.values(), *S.s2.values(), *S.s3.values(), *S.flat.values()]:
        if m.m is None:
            continue
        if m.kind == "xgb":
            m.m.m.set_params(device=device)
            m.m.m.get_booster().set_param({"device": device})
        else:
            m.m.net.to(device)


def latency(name):
    S, limits, thr = system(name)
    _, _, test, _ = exp.load_data(name, "random", RANDOM_STATE)
    saved = np.load(OUT / "pred" / f"{name}_random_{RANDOM_STATE}.npz")
    rng = np.random.default_rng(RANDOM_STATE)
    idx = rng.choice(len(test), max(BATCHES), replace=False)       # natural class mix of the test split
    X = test.iloc[idx][S.keep].to_numpy(np.float32)
    del test
    P = Pipelines(S, limits, thr)
    names = ["flat_hier", "hard_hier", "soft_cal", "adaptive_flat", "full_flat", "adaptive_cnn"]
    res = {"rows": len(X), "attack_share": float(saved["attack"][idx].mean()), "cpu": platform.processor(),
           "gpu": torch.cuda.get_device_name(0), "results": []}
    expected = {v: np.where(saved[f"s_{v}"][idx] >= thr[v][exp.MAIN], saved[f"c_{v}"][idx].astype(int), S.b) for v in names}
    for device in ("cuda", "cpu"):
        set_device(S, device)
        for v in names:
            f = getattr(P, v)
            agree = float((f(X) == expected[v]).mean())
            if agree < 0.999:
                raise SystemExit(f"{name} {v} on {device}: decisions differ from the experiment ({agree:.4%} equal)")
            row = {"device": device, "pipeline": v, "agreement": agree}
            for n in BATCHES:
                reps = SINGLE_REPS if n == 1 else (50 if n == 100 else BATCH_REPS)
                starts = rng.integers(0, len(X) - n + 1, reps + 3)
                times = []
                for s in starts:
                    t0 = time.perf_counter()
                    f(X[s:s + n])
                    times.append(time.perf_counter() - t0)
                t = np.array(times[3:])                             # the first three calls are warm-up
                row[f"batch_{n}"] = {"p50_ms": float(np.percentile(t, 50) * 1e3), "p95_ms": float(np.percentile(t, 95) * 1e3),
                                     "records_per_second": float(n / np.median(t))}
            res["results"].append(row)
            print(f"{name:14s} {device:4s} {v:14s} agree {agree:.4%} | 1 record p50 {row['batch_1']['p50_ms']:.2f} ms "
                  f"p95 {row['batch_1']['p95_ms']:.2f} ms | batch 10k {row['batch_10000']['records_per_second']:,.0f} rec/s", flush=True)
    update("latency.json", name, res)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("xai", "latency"):
        raise SystemExit(__doc__)
    for n in sys.argv[2:] or ["datasense2025", "iomt2024", "ciciot2023"]:
        {"xai": xai, "latency": latency}[sys.argv[1]](n)
