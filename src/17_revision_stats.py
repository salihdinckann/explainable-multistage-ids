"""
Revision step 3: paired confidence intervals and paired tests on the saved test outputs.

Run: python src/17_revision_stats.py        (needs the finished runs of 16_revision_experiments.py)

Paired stratified bootstrap (B = 1000): both variants of a pair are always scored on the same resampled test rows.
  DataSense, IoMT  inside every subtype whole recordings are resampled (device x subtype, or subtype x minute),
                   because rows of one recording are not independent. A subtype with fewer than MIN_CLUSTERS
                   recordings has too little information for that, so its rows are resampled instead (too narrow).
  CIC-IoT-2023     rows are resampled (no recording information exists), so its intervals are too narrow as well.
The models and thresholds are kept fixed: the intervals describe test-sampling uncertainty. The spread over training
seeds is reported separately (mean and standard deviation of the runs).
The device protocol pools the test rows of the five folds and resamples whole devices (all their traffic together)
inside every fold, because it measures transfer to new devices; a subtype missing from one resample is left out of that
macro average for both variants. Rates at a fixed ROC point are computed per fold and averaged.

McNemar's test compares row-level subtype correctness; it assumes independent rows, so it is descriptive only.
Holm's correction is applied over the pairs of one dataset and protocol.

Output: results/revision/stats.json
"""
import importlib
import json

import numpy as np
import torch
from scipy.stats import binomtest, chi2

from config import RANDOM_STATE

exp = importlib.import_module("16_revision_experiments")
OUT = exp.OUT
B, MIN_CLUSTERS, DEV = 1000, 5, "cuda"
CONFIGS = [(d, p) for d in ("datasense2025", "iomt2024", "ciciot2023") for p in ("random", "time", "device")]
# (A, B): the difference is A - B
PAIRS = [("flat_hier", "flat_class"), ("hard_class", "flat_class"), ("hard_hier", "flat_hier"),
         ("soft_raw", "hard_hier"), ("soft_cal", "soft_raw"), ("soft_cal", "hard_hier"),
         ("adaptive_flat", "hard_hier"), ("adaptive_flat", "flat_hier"), ("adaptive_flat", "random_flat"),
         ("adaptive_flat", "full_flat"), ("adaptive_cnn", "hard_hier"), ("adaptive_cnn", "random_cnn"),
         ("adaptive_cnn", "full_cnn")]
METRICS = ("subtype_macro_f1", "false_alarm", "missed", "far_at_99")


def load(name, protocol):
    tags = [f"{name}_{protocol}_{f}" for f in (range(5) if protocol == "device" else [RANDOM_STATE])]
    if not all((OUT / "pred" / f"{t}.npz").exists() and (OUT / "runs" / f"{t}.json").exists() for t in tags):
        return None
    runs = [json.loads((OUT / "runs" / f"{t}.json").read_text(encoding="utf-8")) for t in tags]
    classes = runs[0]["classes"]
    if any(r["classes"] != classes for r in runs):
        raise SystemExit(f"{name} {protocol}: the folds do not share one class list")
    parts = [np.load(OUT / "pred" / f"{t}.npz") for t in tags]
    data = {k: np.concatenate([p[k] for p in parts]) for k in parts[0].files}
    data["fold"] = np.concatenate([np.full(len(p["y"]), i) for i, p in enumerate(parts)])
    return runs, classes, data


def make_sampler(data, gen, protocol):
    """Returns a function giving one vector of bootstrap row weights, and the subtypes resampled by rows."""
    y, n = data["y"].astype(int), len(data["y"])
    if protocol == "device":        # whole devices (all their traffic together) are resampled inside every test fold
        names, dev = np.unique(data["device"], return_inverse=True)
        fold_of = np.array([data["fold"][dev == k][0] for k in range(len(names))])
        groups = [torch.tensor(np.flatnonzero(fold_of == f), device=DEV) for f in np.unique(fold_of)]
        dev = torch.tensor(dev, device=DEV)

        def draw_devices():
            dw = torch.zeros(len(names), device=DEV)
            for g in groups:
                dw[g] = torch.bincount(torch.randint(len(g), (len(g),), device=DEV, generator=gen), minlength=len(g)).float()
            return dw[dev]

        return draw_devices, []
    if "cluster" not in data:
        order = [(None, torch.tensor(np.flatnonzero(y == k), device=DEV)) for k in np.unique(y)]
        cl = None
    else:
        _, cl_np = np.unique(data["cluster"], return_inverse=True)
        cl, order = torch.tensor(cl_np, device=DEV), []
        for k in np.unique(y):
            rows = np.flatnonzero(y == k)
            ids = np.unique(cl_np[rows])
            order.append((torch.tensor(ids, device=DEV) if len(ids) >= MIN_CLUSTERS else None, torch.tensor(rows, device=DEV)))
    by_rows = [int(k) for k, (ids, _) in zip(np.unique(y), order) if ids is None]
    n_cl = 0 if cl is None else int(cl.max()) + 1

    def draw():
        w = torch.zeros(n, device=DEV)
        cw = torch.zeros(n_cl, device=DEV)
        for ids, rows in order:
            m = len(rows) if ids is None else len(ids)
            pick = torch.randint(m, (m,), device=DEV, generator=gen)
            cnt = torch.bincount(pick, minlength=m).float()
            if ids is None:
                w[rows] = cnt
            else:
                cw[ids] = cnt
                w[rows] = cw[cl[rows]]
        return w

    return draw, by_rows


class Scorer:
    """Weighted metrics of one variant on the GPU."""

    def __init__(self, v, runs, data, K, b):
        y, att, fold = data["y"].astype(int), data["attack"], data["fold"]
        thr = np.array([r["variants"][v]["thresholds"][str(exp.MAIN)] for r in runs])[fold]
        pred = np.where(data[f"s_{v}"] >= thr, data[f"c_{v}"].astype(int), b)
        self.pred, self.K, self.b = pred, K, b
        self.code = torch.tensor(y * K + pred, device=DEV)
        self.folds = []
        for f in np.unique(fold):
            idx = np.flatnonzero(fold == f)
            s = data[f"s_{v}"][idx]
            idx = idx[np.argsort(-s, kind="stable")]
            sorted_scores = data[f"s_{v}"][idx]
            last = np.append(sorted_scores[1:] != sorted_scores[:-1], True)    # end of every group of equal scores
            self.folds.append((torch.tensor(idx, device=DEV), torch.tensor(att[idx], device=DEV),
                               torch.tensor(np.flatnonzero(last), device=DEV)))

    def __call__(self, w):
        K, b = self.K, self.b
        C = torch.bincount(self.code, weights=w.double(), minlength=K * K).reshape(K, K)
        sup = C.sum(1)
        f1 = 2 * C.diagonal() / (C.sum(0) + sup).clamp(min=1e-12)
        att = torch.arange(K, device=DEV) != b
        fars = []
        for order, is_att, ends in self.folds:
            ws = w[order].double()
            ca, cb = torch.cumsum(ws * is_att, 0)[ends], torch.cumsum(ws * ~is_att, 0)[ends]
            k = torch.searchsorted(ca, exp.MAIN * ca[-1] - 1e-6).clamp(max=len(ends) - 1)
            fars.append(cb[k] / cb[-1])
        return torch.stack([f1[sup > 0].mean(), C[b, att].sum() / sup[b], C[att, b].sum() / sup[att].sum(),
                            torch.stack(fars).mean()])


def mcnemar(a_ok, b_ok):
    n10, n01 = int((a_ok & ~b_ok).sum()), int((~a_ok & b_ok).sum())
    n = n10 + n01
    if n == 0:
        p = 1.0
    elif n < 25:
        p = float(binomtest(n10, n, 0.5).pvalue)
    else:
        p = float(chi2.sf((abs(n10 - n01) - 1) ** 2 / n, 1))
    return {"only_A_correct": n10, "only_B_correct": n01, "p": p}


def holm(ps):
    order, adj, running = np.argsort(ps), np.empty(len(ps)), 0.0
    for i, k in enumerate(order):
        running = max(running, (len(ps) - i) * ps[k])
        adj[k] = min(1.0, running)
    return adj


def main():
    out = {"B": B, "min_clusters": MIN_CLUSTERS, "target": exp.MAIN, "results": {}}
    for name, protocol in CONFIGS:
        loaded = load(name, protocol)
        if loaded is None:
            continue
        runs, classes, data = loaded
        K, b = len(classes), classes.index("benign")
        names = sorted({v for p in PAIRS for v in p})
        gen = torch.Generator(device=DEV).manual_seed(RANDOM_STATE)
        draw, by_rows = make_sampler(data, gen, protocol)
        S = {v: Scorer(v, runs, data, K, b) for v in names}

        ones = torch.ones(len(data["y"]), device=DEV)
        point = {v: S[v](ones).cpu().numpy() for v in names}
        for v in names:                       # the point estimates must equal those of the experiment script
            C = np.sum([r["variants"][v]["confusion"] for r in runs], axis=0)
            m = exp.summarise(C, classes, runs[0]["sub_cat"])
            far = np.mean([r["variants"][v]["far_at_tpr"][str(exp.MAIN)] for r in runs])
            ref = np.array([m["subtype_macro_f1"], m["false_alarm"], m["missed"], far])
            if np.abs(point[v] - ref).max() > 1e-6:
                raise SystemExit(f"MISMATCH {name} {protocol} {v}: {point[v]} vs {ref}")

        boot = {v: np.empty((B, len(METRICS))) for v in names}
        for i in range(B):
            w = draw()
            vals = torch.stack([S[v](w) for v in names]).cpu().numpy()
            for j, v in enumerate(names):
                boot[v][i] = vals[j]
        if not all(np.isfinite(x).all() for x in boot.values()):
            raise SystemExit(f"{name} {protocol}: non-finite bootstrap values")
        y = data["y"].astype(int)
        ci = lambda x: np.percentile(x, [2.5, 97.5]).tolist()
        e = {"test_rows": len(y), "clusters": (int(len(np.unique(data["device" if protocol == "device" else "cluster"])))
                                              if "cluster" in data else None),
             "subtypes_resampled_by_rows": [classes[k] for k in by_rows] if "cluster" in data else "all", "variants": {}, "pairs": []}
        for v in names:
            e["variants"][v] = {m: {"value": float(point[v][j]), "ci": ci(boot[v][:, j])} for j, m in enumerate(METRICS)}
        for a, c in PAIRS:
            row = {"A": a, "B": c, "mcnemar": mcnemar(S[a].pred == y, S[c].pred == y)}
            for j, m in enumerate(METRICS):
                row[m] = {"diff": float(point[a][j] - point[c][j]), "ci": ci(boot[a][:, j] - boot[c][:, j])}
            e["pairs"].append(row)
        for row, p in zip(e["pairs"], holm([r["mcnemar"]["p"] for r in e["pairs"]])):
            row["mcnemar"]["p_holm"] = float(p)
        out["results"][f"{name}_{protocol}"] = e

        print(f"\n=== {name} {protocol} ({len(y):,} test rows, clusters {e['clusters']}, {len(by_rows)} subtypes by rows; point estimates reproduced)")
        for row in e["pairs"]:
            txt = "  ".join(f"{m} {row[m]['diff']:+.4f} [{row[m]['ci'][0]:+.4f}, {row[m]['ci'][1]:+.4f}]" for m in METRICS)
            print(f"  {row['A']:>13s} - {row['B']:<12s} {txt}", flush=True)
        del S, draw
        torch.cuda.empty_cache()
    (OUT / "stats.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
