"""
Revision step 2: fair single-stage vs multi-stage comparison, calibration, soft routing and adaptive verification.

Run: python src/16_revision_experiments.py <dataset> <protocol> [seed ...]
     dataset: datasense2025 | iomt2024 | ciciot2023     protocol: random | time | device
     For the device protocol the "seed" is the test fold (0-4). A finished run is skipped.

Fairness rules
  - Both designs learn from the same training pool with the same row weights, tree settings and stopping rule, and
    cover every subtype (rare subtypes included), so every rate has the same denominator: all test rows.
  - Two weight policies are applied to both designs:
      class  every subtype (benign included) has the same total weight
      hier   benign 50%, attack 50%; attack weight split equally over categories, then over their subtypes
  - Validation is divided into three disjoint parts: early stopping (es), calibration (cal), selection (sel).
    Thresholds and referral limits come from sel only. The test split is used for scoring only.
  - Constant features are found and the scaler is fitted on the training pool only.

Variants (each gives one attack score and one attack subtype per record)
  flat_class, flat_hier     single-stage XGBoost;  flat_cnn: single-stage 1D-CNN (hier weights)
  hard_class, hard_hier     stages 1 > 2 > 3, arg-max category (hard routing)
  soft_raw, soft_cal        P(subtype | attack) = P(category) * P(subtype | category) compared over all categories,
                            without / with temperature scaling (attack score as in hard_hier)
  adaptive_X                confident records keep the hard route; low-confidence records use the soft route averaged
                            with a verifier X (flat = single-stage XGBoost, cnn = single-stage 1D-CNN)
  random_X                  control: the same referral rates, but the records are chosen at random
  full_X                    control: every record is verified
"""
import importlib
import json
import sys
import time
import warnings

import joblib
import numpy as np
import pandas as pd
import torch
from scipy.optimize import minimize, minimize_scalar
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler

from config import RANDOM_STATE, RESULTS, ROOT

warnings.filterwarnings("ignore")
base = importlib.import_module("06_train_models")
SPLITS, REV = ROOT / "data" / "splits", ROOT / "data" / "revision"
OUT = RESULTS / "revision"
LABELS = ["is_attack", "category", "subtype"]
CAP_ATTACK = {"ciciot2023": 100_000, "iomt2024": 100_000, "datasense2025": None}   # per subtype
CAP_BENIGN = {"ciciot2023": 500_000, "iomt2024": None, "datasense2025": None}
ES_MAX = 300_000
TARGETS = (0.95, 0.98, 0.99, 0.995)
MAIN = 0.99                                  # main operating point, fixed before the runs
BUDGET = 0.10                                # main referral budget, fixed before the runs
BUDGETS = (0.01, 0.02, 0.05, 0.10, 0.20, 0.50)
MIN_ES, FIXED_TREES = 20, 100                # too few early-stopping rows -> fixed number of trees
CHUNK = 500_000
EPS = 1e-12


# ----------------------------------------------------------------------------- data
def load_data(name, protocol, seed):
    """Returns the training pool, the validation rows, the test rows and the feature names."""
    if name == "ciciot2023":
        if protocol != "random":
            raise SystemExit("CIC-IoT-2023 has no device or time information: only the random protocol exists")
        feats = json.loads((SPLITS / name / "meta.json").read_text(encoding="utf-8"))["features"]
        att = pd.read_parquet(SPLITS / name / "single_train.parquet")          # about 100k rows per subtype
        ben = pd.read_parquet(SPLITS / name / "stage1_train.parquet")
        ben = ben[ben["is_attack"] == 0]
        ben = ben.sample(min(len(ben), CAP_BENIGN[name]), random_state=RANDOM_STATE)
        pool = pd.concat([att[att["is_attack"] == 1], ben], ignore_index=True)
        return pool, base.load_split(name, "val"), base.load_split(name, "test"), feats
    df = pd.read_parquet(REV / f"{name}.parquet")
    feats = [c for c in df.columns if c not in LABELS and not c.startswith(("m_", "s_"))]
    if protocol == "device":
        test = df["s_fold"] == seed
        val = df["s_fold"] == (seed + 1) % 5
        train = ~test & ~val
    else:
        col = df[f"s_{protocol}"]
        train, val, test = col == "train", col == "val", col == "test"
    parts = []
    for s, g in df[train].groupby("subtype"):
        cap = CAP_BENIGN[name] if s == "benign" else CAP_ATTACK[name]
        parts.append(g if cap is None or len(g) <= cap else g.sample(cap, random_state=RANDOM_STATE))
    return pd.concat(parts, ignore_index=True), df[val].reset_index(drop=True), df[test].reset_index(drop=True), feats


def split_val(val, seen):
    """Three disjoint parts, stratified by subtype; subtypes that were never trained on are left out."""
    val = val.assign(_vid=np.arange(len(val)))
    val = val[val["subtype"].isin(seen)].sample(frac=1.0, random_state=RANDOM_STATE).reset_index(drop=True)
    role = val.groupby("subtype").cumcount() % 3
    es, cal, sel = (val[role == i].reset_index(drop=True) for i in range(3))
    if len(es) > ES_MAX:
        es = es.sample(ES_MAX, random_state=RANDOM_STATE).reset_index(drop=True)
    return es, cal, sel


def row_weights(df, policy, sub_cat):
    """Row weights computed from the class counts of df itself (used for training, es and calibration)."""
    n = df["subtype"].value_counts()
    subs = list(n.index)
    if policy == "class":
        mass = {s: 1.0 / len(subs) for s in subs}
    else:
        cats = {}
        for s in subs:
            if s != "benign":
                cats.setdefault(sub_cat[s], []).append(s)
        mass = {s: 0.5 / len(cats) / len(m) for m in cats.values() for s in m}
        mass["benign"] = 0.5
    w = df["subtype"].map({s: mass[s] / n[s] for s in subs}).to_numpy(np.float64)
    return w / w.mean()


# ----------------------------------------------------------------------------- models
class Member:
    """One trained model and its class names."""

    def __init__(self, kind, classes):
        self.kind, self.classes = kind, list(classes)

    def fit(self, X, y, w, Xe, ye, we):
        if len(self.classes) == 1:
            self.m, self.info = None, {"note": "single class, no model"}
            return self
        enc = {c: i for i, c in enumerate(self.classes)}
        y, ye = np.array([enc[v] for v in y]), np.array([enc[v] for v in ye], dtype=int)
        w = w / w.mean()
        we = we / we.mean() if len(we) else we
        t0 = time.time()
        if self.kind == "xgb" and len(ye) < MIN_ES:
            p = {k: v for k, v in base.XGB_PARAMS.items() if k != "early_stopping_rounds"}
            p["n_estimators"] = FIXED_TREES
            self.m = base.XGBModel()
            self.m.m = base.XGBClassifier(**p).fit(X, y, sample_weight=w)
            self.m.info = {"trees": FIXED_TREES, "note": f"only {len(ye)} early-stopping rows, fixed tree count"}
        else:
            self.m = base.MODEL_CLASSES["xgboost" if self.kind == "xgb" else "cnn"]()
            self.m.fit(X, y, w, Xe, ye, we, len(self.classes))
        self.info = {k: v for k, v in self.m.info.items() if k != "history"}
        self.info.update(train_rows=len(y), es_rows=len(ye), classes=len(self.classes), seconds=round(time.time() - t0, 1))
        return self

    def proba(self, X):
        return np.ones((len(X), 1), dtype=np.float32) if self.m is None else self.m.predict_proba(X)

    def margin(self, X):
        """Raw log-odds of a binary XGBoost model."""
        return self.m.m.predict(X, output_margin=True).astype(np.float64)


def temper(P, T):
    if T == 1.0:
        return P
    L = np.log(np.maximum(P, EPS)) / T
    L = L - L.max(1)[:, None]
    E = np.exp(L)
    return E / E.sum(1)[:, None]


def fit_temperature(P, y, w):
    """Temperature that minimises the weighted negative log-likelihood on the calibration part."""
    if len(y) < MIN_ES or P.shape[1] < 2:
        return 1.0
    L, w = np.log(np.maximum(P, EPS)), w / w.sum()

    def nll(log_t):
        Z = L / np.exp(log_t)
        mx = Z.max(1)
        lse = mx + np.log(np.exp(Z - mx[:, None]).sum(1))
        return float((w * (lse - Z[np.arange(len(y)), y])).sum())

    return float(np.exp(minimize_scalar(nll, bounds=(-2.5, 2.5), method="bounded").x))


def fit_platt(logit, y):
    """Platt scaling a*logit + b at the real class ratio; a > 0, so the order of the scores never changes."""
    def loss(v):
        z = v[0] * logit + v[1]
        p = sigmoid(z)
        return float(np.mean(np.logaddexp(0, z) - y * z)), np.array([np.mean((p - y) * logit), np.mean(p - y)])

    r = minimize(loss, [1.0, 0.0], jac=True, method="L-BFGS-B", bounds=[(1e-3, 20), (-50, 50)])
    return [float(r.x[0]), float(r.x[1])]


def ece(p, y, bins=15):
    """Expected calibration error with equal-width bins (p = predicted probability of y = 1)."""
    idx = np.minimum((p * bins).astype(int), bins - 1)
    n = np.bincount(idx, minlength=bins)
    ok = n > 0
    gap = np.abs(np.bincount(idx, p, bins)[ok] / n[ok] - np.bincount(idx, y, bins)[ok] / n[ok])
    return float((n[ok] * gap).sum() / n.sum())


def sigmoid(z):
    return 1 / (1 + np.exp(-np.clip(z, -50, 50)))


def margin_from_flat(F, b):
    """log P(attack) / P(benign) of a flat model; the attack mass is summed instead of computed as 1 - P(benign)."""
    att = np.delete(F, b, axis=1).astype(np.float64).sum(1)
    return np.log(np.maximum(att, EPS)) - np.log(np.maximum(F[:, b].astype(np.float64), EPS))


class System:
    """All trained models of one run; gives the raw ingredients of every variant for a block of records."""

    def __init__(self, classes, sub_cat):
        self.classes = classes                                       # global subtype order, incl. benign
        self.b = classes.index("benign")
        self.att = [i for i in range(len(classes)) if i != self.b]   # global index of every attack column
        self.sub_cat = sub_cat
        self.info, self.temp, self.platt = {}, {}, {}

    def train(self, pool, es, feats, seed):
        base.RANDOM_STATE = seed
        base.XGB_PARAMS["random_state"] = seed
        self.keep = [f for f in feats if pool[f].nunique() > 1]
        self.dropped = [f for f in feats if f not in self.keep]
        X, Xe = pool[self.keep].to_numpy(np.float32), es[self.keep].to_numpy(np.float32)
        self.scaler = StandardScaler().fit(np.log1p(np.clip(X.astype(np.float64), 0, None)))
        y, ye = pool["subtype"].to_numpy(), es["subtype"].to_numpy()
        a, ae = pool["is_attack"].to_numpy() == 1, es["is_attack"].to_numpy() == 1
        cat, cate = pool["category"].to_numpy(), es["category"].to_numpy()
        self.seen = sorted(set(y))
        self.cats = sorted(set(cat[a]))
        self.fam = {c: sorted(set(y[cat == c])) for c in self.cats}
        self.flat, self.s1, self.s2, self.s3 = {}, {}, {}, {}

        def fit(tag, kind, classes, target, te, rows, rows_e, w, we, Xtr, Xes):
            m = Member(kind, classes).fit(Xtr[rows], target[rows], w[rows], Xes[rows_e], te[rows_e], we[rows_e])
            self.info[tag] = m.info
            print(f"    {tag}: {m.info}", flush=True)
            return m

        allr, alle = np.ones(len(X), bool), np.ones(len(Xe), bool)
        for policy in ("class", "hier"):
            w, we = row_weights(pool, policy, self.sub_cat), row_weights(es, policy, self.sub_cat)
            self.flat[policy] = fit(f"flat_{policy}", "xgb", self.seen, y, ye, allr, alle, w, we, X, Xe)
            self.s1[policy] = fit(f"stage1_{policy}", "xgb", [0, 1], a.astype(int), ae.astype(int), allr, alle, w, we, X, Xe)
            self.s2[policy] = fit(f"stage2_{policy}", "xgb", self.cats, cat, cate, a, ae, w, we, X, Xe)
            if policy == "hier":
                # inside one category both policies weight the subtypes equally, so stage 3 is trained only once
                for c in self.cats:
                    self.s3[c] = fit(f"stage3_{c}", "xgb", self.fam[c], y, ye, cat == c, cate == c, w, we, X, Xe)
                self.flat["cnn"] = fit("flat_cnn", "cnn", self.seen, y, ye, allr, alle, w, we, self.scale(X), self.scale(Xe))

    def scale(self, X):
        return self.scaler.transform(np.log1p(np.clip(X.astype(np.float64), 0, None))).astype(np.float32)

    # ---- raw outputs
    def flat_raw(self, key, X):
        """Flat model: attack margin, P(subtype | attack) over the attack columns, 'arg-max is an attack'."""
        m = self.flat[key]
        F = m.proba(self.scale(X) if key == "cnn" else X)
        bl = m.classes.index("benign")
        Q = np.zeros((len(X), len(self.classes)), dtype=np.float32)
        Q[:, [self.classes.index(c) for c in m.classes]] = F
        Q = Q[:, self.att]
        Q = Q / np.maximum(Q.sum(1)[:, None], EPS)
        return margin_from_flat(F, bl), Q, F.argmax(1) != bl

    def stage3(self, X, temps):
        """P(subtype | its category), one column per attack class."""
        J = np.zeros((len(X), len(self.classes)), dtype=np.float32)
        for c in self.cats:
            J[:, [self.classes.index(s) for s in self.fam[c]]] = temper(self.s3[c].proba(X), temps.get(f"s3_{c}", 1.0))
        return J[:, self.att]

    def column_category(self):
        """For every attack column: index of its category in self.cats, or -1 if the subtype was never trained on."""
        return np.array([self.cats.index(self.sub_cat[self.classes[i]]) if self.classes[i] in self.seen else -1
                         for i in self.att])

    def ingredients(self, df):
        X = df[self.keep].to_numpy(np.float32)
        ci = self.column_category()
        known = ci >= 0

        def joint(P2, J):
            return np.where(known[None, :], P2[:, np.maximum(ci, 0)] * J, 0).astype(np.float32)

        r = {}
        J, Jc = self.stage3(X, {}), self.stage3(X, self.temp)
        for policy in ("class", "hier"):
            r[f"m1_{policy}"] = self.s1[policy].margin(X)
            P2 = self.s2[policy].proba(X)
            r[f"hard_{policy}"] = np.where(ci[None, :] == P2.argmax(1)[:, None], J, -1.0).argmax(1)
            if policy == "hier":
                r["raw_Q"], r["soft_Q"] = joint(P2, J), joint(temper(P2, self.temp.get("s2", 1.0)), Jc)
        r["conf"] = r["soft_Q"][np.arange(len(X)), r["hard_hier"]]
        for key in ("class", "hier", "cnn"):
            r[f"mf_{key}"], Q, r[f"default_{key}"] = self.flat_raw(key, X)
            r[f"flat_cls_{key}"] = Q.argmax(1)
            if key != "class":
                r[f"flat_Q_{key}"] = temper(Q, self.temp.get(f"flat_{key}", 1.0)).astype(np.float32)
        return r

    # ---- calibration, fitted on the cal part only
    def calibrate(self, cal):
        X = cal[self.keep].to_numpy(np.float32)
        w = row_weights(cal, "hier", self.sub_cat)
        yb = cal["is_attack"].to_numpy()
        a = yb == 1
        sub, cat = cal["subtype"].to_numpy(), cal["category"].to_numpy()

        def fit(tag, P, classes, target, rows):
            enc = {c: i for i, c in enumerate(classes)}
            self.temp[tag] = fit_temperature(P, np.array([enc[v] for v in target[rows]], dtype=int), w[rows])

        assert not self.temp, "calibration must start from uncalibrated models"
        fit("s2", self.s2["hier"].proba(X[a]), self.cats, cat, a)
        for c in self.cats:
            rows = cat == c
            if len(self.fam[c]) > 1 and rows.sum() >= MIN_ES:
                fit(f"s3_{c}", self.s3[c].proba(X[rows]), self.fam[c], sub, rows)
        att_names = [self.classes[i] for i in self.att]
        for key in ("hier", "cnn"):
            margin, Q, _ = self.flat_raw(key, X)
            fit(f"flat_{key}", Q[a], att_names, sub, a)
            self.platt[f"flat_{key}"] = fit_platt(margin, yb)
        self.platt["s1"] = fit_platt(self.s1["hier"].margin(X), yb)


# ----------------------------------------------------------------------------- decision layer
def quantile_threshold(score, attack, target):
    """Largest threshold that still detects at least `target` of the attacks (decision rule: score >= threshold)."""
    s = np.sort(score[attack])
    return float(s[int(np.floor((1 - target) * len(s) + 1e-9))])


def cal_logit(S, r, which):
    a, b = S.platt[which]
    return a * (r["m1_hier"] if which == "s1" else r["mf_" + which[5:]]) + b


def referral(S, r, lim):
    """(detection referred, subtype can be referred, subtype referred) of the adaptive rule."""
    z = cal_logit(S, r, "s1")
    eligible = z >= lim["t"]
    return np.abs(z - lim["t"]) <= lim["band"], eligible, eligible & (r["conf"] <= lim["conf"])


def fit_limits(S, r, attack, budget):
    """Referral limits on the sel part: the `budget` share of records closest to the stage 1 threshold, and the
    `budget` share of detected records with the lowest confidence in the hard-routed subtype."""
    z = cal_logit(S, r, "s1")
    t = quantile_threshold(z, attack, MAIN)
    lim = {"t": t, "band": float(np.quantile(np.abs(z - t), budget)), "conf": float(np.quantile(r["conf"][z >= t], budget))}
    det, eligible, cls = referral(S, r, lim)
    lim.update(p_det=float(det.mean()), p_cls=float(cls.sum() / eligible.sum()))   # rates for the random control
    return lim


def verified(S, r, lim, verifier, mode, rng=None):
    """Attack score, attack column and referred records for adaptive / random / full verification."""
    key = "flat_hier" if verifier == "flat" else "flat_cnn"
    z, zv = cal_logit(S, r, "s1"), cal_logit(S, r, key)
    det, eligible, cls = referral(S, r, lim)
    if mode == "random":
        det = rng.random(len(z)) < lim["p_det"]
        cls = eligible & (rng.random(len(z)) < lim["p_cls"])
    elif mode == "full":
        det = cls = np.ones(len(z), bool)
    score = np.where(det, 0.5 * (z + zv), z)
    column = np.where(cls, (r["soft_Q"] + r[f"flat_Q_{key[5:]}"]).argmax(1), r["hard_hier"])
    return score, column, det | cls


def variants(S, r, limits, rng):
    """name -> (attack score, attack column, referred records or None)."""
    out = {f"flat_{p}": (r[f"mf_{p}"], r[f"flat_cls_{p}"], None) for p in ("class", "hier", "cnn")}
    out.update({f"hard_{p}": (r[f"m1_{p}"], r[f"hard_{p}"], None) for p in ("class", "hier")})
    out["soft_raw"] = (r["m1_hier"], r["raw_Q"].argmax(1), None)
    out["soft_cal"] = (r["m1_hier"], r["soft_Q"].argmax(1), None)
    for v in ("flat", "cnn"):
        for mode in ("adaptive", "random", "full"):
            out[f"{mode}_{v}"] = verified(S, r, limits[BUDGET], v, mode, rng)
        for q in BUDGETS:
            if q != BUDGET:
                out[f"adaptive_{v}@{q}"] = verified(S, r, limits[q], v, "adaptive")
    return out


# ----------------------------------------------------------------------------- metrics
def confusion(y, pred, K):
    return np.bincount(y * K + pred, minlength=K * K).reshape(K, K)


def f1_from(C):
    tp, d = np.diag(C).astype(float), C.sum(0) + C.sum(1)
    return np.where(d > 0, 2 * tp / np.maximum(d, 1), 0.0)


def summarise(C, classes, sub_cat):
    """All decision metrics from one confusion matrix (rows = truth). Macro averages use classes with test rows."""
    b = classes.index("benign")
    cats = ["benign"] + sorted({sub_cat[c] for c in classes if c != "benign"})
    M = np.zeros((len(classes), len(cats)), dtype=np.int64)
    for i, c in enumerate(classes):
        M[i, 0 if c == "benign" else cats.index(sub_cat[c])] = 1
    Cc = M.T @ C @ M
    att = np.arange(len(classes)) != b
    fa, miss = int(C[b, att].sum()), int(C[att, b].sum())
    nb, na = int(C[b].sum()), int(C[att].sum())
    return {"accuracy": float(np.trace(C) / C.sum()), "subtype_macro_f1": float(f1_from(C)[C.sum(1) > 0].mean()),
            "category_macro_f1": float(f1_from(Cc)[Cc.sum(1) > 0].mean()), "false_alarm": fa / max(1, nb),
            "missed": miss / max(1, na), "false_alarm_count": fa, "missed_count": miss, "benign_rows": nb, "attack_rows": na}


def far_at(score, attack, target):
    """False-alarm rate on the test ROC at exactly this detection rate (evaluation only, threshold from test scores)."""
    return float((score[~attack] >= quantile_threshold(score, attack, target)).mean())


def reliability(p, y, bins=15):
    idx = np.minimum((p * bins).astype(int), bins - 1)
    n = np.bincount(idx, minlength=bins)
    return {"n": n.tolist(), "conf": (np.bincount(idx, p, bins) / np.maximum(n, 1)).tolist(),
            "freq": (np.bincount(idx, y, bins) / np.maximum(n, 1)).tolist()}


# ----------------------------------------------------------------------------- run
def run(name, protocol, seed):
    tag = f"{name}_{protocol}_{seed}"
    path = OUT / "runs" / f"{tag}.json"
    if path.exists():
        print(f"{tag}: already done")
        return
    t0 = time.time()
    print(f"=== {tag}", flush=True)
    pool, val, test, feats = load_data(name, protocol, seed)
    sub_cat = {}
    for d in (pool, val, test):
        sub_cat.update(d[["subtype", "category"]].drop_duplicates().set_index("subtype")["category"].to_dict())
    classes = sorted(sub_cat)
    es, cal, sel = split_val(val, set(pool["subtype"]))
    vids = [set(d["_vid"]) for d in (es, cal, sel)]
    disjoint = not (vids[0] & vids[1] or vids[0] & vids[2] or vids[1] & vids[2])
    del vids, val
    K, b = len(classes), classes.index("benign")
    print(f"  pool {len(pool):,} | es {len(es):,} cal {len(cal):,} sel {len(sel):,} | test {len(test):,} | {K} classes", flush=True)

    S = System(classes, sub_cat)
    S.train(pool, es, feats, RANDOM_STATE if protocol == "device" else seed)
    S.calibrate(cal)
    att_cols = np.array(S.att)
    enc = {c: i for i, c in enumerate(classes)}

    # ---- selection part: thresholds and referral limits
    r = S.ingredients(sel)
    sel_attack = sel["is_attack"].to_numpy() == 1
    y_sel = sel["subtype"].map(enc).to_numpy()
    limits = {q: fit_limits(S, r, sel_attack, q) for q in BUDGETS}
    V = variants(S, r, limits, np.random.default_rng(seed))
    thr = {v: {t: quantile_threshold(s, sel_attack, t) for t in TARGETS} for v, (s, _, _) in V.items()}
    reached = all((s[sel_attack] >= thr[v][t]).mean() >= t - 1e-9 for v, (s, _, _) in V.items() for t in TARGETS)
    sel_f1 = {v: summarise(confusion(y_sel, np.where(s >= thr[v][MAIN], att_cols[c], b), K), classes, sub_cat)["subtype_macro_f1"]
              for v, (s, c, _) in V.items()}
    del r, V

    # ---- test part, in blocks
    rng = np.random.default_rng(seed + 1000)
    store, default = {}, {}
    cal_p = {k: [] for k in ("raw", "cal", "conf_raw", "conf_cal", "ok_raw", "ok_cal")}
    y = test["subtype"].map(enc).to_numpy()
    attack = test["is_attack"].to_numpy() == 1
    for i in range(0, len(test), CHUNK):
        r = S.ingredients(test.iloc[i:i + CHUNK])
        yi, ai = y[i:i + CHUNK], attack[i:i + CHUNK]
        for v, (s, c, ref) in variants(S, r, limits, rng).items():
            d = store.setdefault(v, {"score": [], "cls": [], "ref": []})
            d["score"].append(s)
            d["cls"].append(att_cols[c].astype(np.int8))
            if ref is not None:
                d["ref"].append(ref)
        for p in ("class", "hier"):            # the models' own rules: arg-max for flat, P(attack) >= 0.5 for stage 1
            for v, det, c in ((f"flat_{p}", r[f"default_{p}"], r[f"flat_cls_{p}"]),
                              (f"hard_{p}", r[f"m1_{p}"] >= 0, r[f"hard_{p}"])):
                default[v] = default.get(v, 0) + confusion(yi, np.where(det, att_cols[c], b), K)
        cal_p["raw"].append(sigmoid(r["m1_hier"]))
        cal_p["cal"].append(sigmoid(cal_logit(S, r, "s1")))
        for k, Q in (("raw", r["raw_Q"][ai]), ("cal", r["soft_Q"][ai])):
            cal_p[f"conf_{k}"].append(Q.max(1))
            cal_p[f"ok_{k}"].append(att_cols[Q.argmax(1)] == yi[ai])
        del r
    store = {v: {k: np.concatenate(x) for k, x in d.items() if x} for v, d in store.items()}
    cal_p = {k: np.concatenate(x).astype(np.float64) for k, x in cal_p.items()}

    count = lambda d: {str(k): int(n) for k, n in d["subtype"].value_counts().items()}
    res = {"dataset": name, "protocol": protocol, "seed": seed, "classes": classes, "sub_cat": sub_cat,
           "subtypes_not_in_training": sorted(set(test["subtype"]) - set(pool["subtype"])),
           "rows": {"pool": len(pool), "es": len(es), "cal": len(cal), "sel": len(sel), "test": len(test)},
           "counts": {"pool": count(pool), "es": count(es), "cal": count(cal), "sel": count(sel), "test": count(test)},
           "features": S.keep, "constant_features_dropped": S.dropped, "models": S.info,
           "temperature": S.temp, "platt": S.platt, "limits": {str(k): v for k, v in limits.items()},
           "sel_subtype_macro_f1": sel_f1, "default": {v: summarise(C, classes, sub_cat) for v, C in default.items()},
           "variants": {}}
    for v, d in store.items():
        e = {"auc": float(roc_auc_score(attack, d["score"])), "thresholds": {str(t): thr[v][t] for t in TARGETS},
             "far_at_tpr": {str(t): far_at(d["score"], attack, t) for t in TARGETS}, "at": {}}
        if "ref" in d:
            e["referred_share"] = float(d["ref"].mean())
        for t in TARGETS:
            C = confusion(y, np.where(d["score"] >= thr[v][t], d["cls"], b), K)
            e["at"][str(t)] = summarise(C, classes, sub_cat)
            if t == MAIN:
                e["confusion"] = C.tolist()
        res["variants"][v] = e
    yb = attack.astype(float)
    res["calibration"] = {
        "stage1": {k: {"ece": ece(cal_p[k], yb), "brier": float(np.mean((cal_p[k] - yb) ** 2))} for k in ("raw", "cal")},
        "subtype_given_attack": {k: {"ece": ece(cal_p[f"conf_{k}"], cal_p[f"ok_{k}"]),
                                     "mean_confidence": float(cal_p[f"conf_{k}"].mean()),
                                     "accuracy": float(cal_p[f"ok_{k}"].mean())} for k in ("raw", "cal")}}
    res["reliability"] = {"stage1_raw": reliability(cal_p["raw"], yb), "stage1_cal": reliability(cal_p["cal"], yb),
                          "subtype_raw": reliability(cal_p["conf_raw"], cal_p["ok_raw"]),
                          "subtype_cal": reliability(cal_p["conf_cal"], cal_p["ok_cal"])}

    # ---- consistency checks (stop on failure)
    res["checks"] = {
        "Early-stopping, calibration and selection rows are disjoint": disjoint,
        "Every confusion matrix adds up to all test rows":
            all(int(np.sum(e["confusion"])) == len(test) for e in res["variants"].values()),
        "Every threshold reaches its target detection rate on the selection part": bool(reached),
        "Hard and soft routing share the same attack score": bool(np.array_equal(store["hard_hier"]["score"], store["soft_cal"]["score"])),
        "All scores are finite": bool(all(np.isfinite(d["score"]).all() for d in store.values())),
        "No prediction uses a subtype that was not trained":
            all(classes[k] in S.seen for d in store.values() for k in np.unique(d["cls"])),
    }
    for c, ok in res["checks"].items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {c}")
    if not all(res["checks"].values()):
        raise SystemExit("CONSISTENCY CHECK FAILED - see above")

    for d in ("runs", "pred"):
        (OUT / d).mkdir(parents=True, exist_ok=True)
    if protocol == "device" or seed == RANDOM_STATE:          # per-record outputs for the confidence intervals
        arr = {"y": y.astype(np.int8), "attack": attack}
        if "m_cluster" in test:
            arr["cluster"] = test["m_cluster"].to_numpy().astype(str)
            arr["device"] = test["m_device"].to_numpy().astype(str) if "m_device" in test else arr["cluster"]
        for v, d in store.items():
            if "@" not in v:
                arr[f"s_{v}"], arr[f"c_{v}"] = d["score"], d["cls"]
        np.savez_compressed(OUT / "pred" / f"{tag}.npz", **arr)
    if protocol == "random":                                  # models for the SHAP / LIME / latency analysis
        mdir = OUT / "models" / tag
        mdir.mkdir(parents=True, exist_ok=True)
        S.s1["hier"].m.m.save_model(mdir / "stage1.ubj")
        S.s2["hier"].m.m.save_model(mdir / "stage2.ubj")
        (mdir / "info.json").write_text(json.dumps({"features": S.keep, "cats": S.cats}), encoding="utf-8")
        if seed == RANDOM_STATE:
            joblib.dump({"system": S, "limits": limits, "thresholds": thr}, mdir / "system.joblib")
    res["minutes"] = round((time.time() - t0) / 60, 2)
    path.write_text(json.dumps(res, default=float), encoding="utf-8")

    for v, e in res["variants"].items():
        if "@" not in v:
            m = e["at"][str(MAIN)]
            print(f"  {v:14s} AUC {e['auc']:.5f} | FAR at 99% det. {e['far_at_tpr'][str(MAIN)]:.3%} | sel threshold: "
                  f"missed {m['missed']:.3%} FAR {m['false_alarm']:.3%} subF1 {m['subtype_macro_f1']:.4f} "
                  f"catF1 {m['category_macro_f1']:.4f}" + (f" | referred {e['referred_share']:.1%}" if "referred_share" in e else ""))
    for v, m in res["default"].items():
        print(f"  default {v:10s} FAR {m['false_alarm']:.3%} missed {m['missed']:.3%} subF1 {m['subtype_macro_f1']:.4f}")
    print(f"  calibration {json.dumps(res['calibration'])}\n  {res['minutes']} min\n", flush=True)
    torch.cuda.empty_cache()


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    # run through the importable module, so that the saved models can be loaded by the later scripts
    me = importlib.import_module("16_revision_experiments")
    for sd in [int(s) for s in sys.argv[3:]] or ([0, 1, 2, 3, 4] if sys.argv[2] == "device" else [RANDOM_STATE]):
        me.run(sys.argv[1], sys.argv[2], sd)
