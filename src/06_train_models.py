"""
Train and evaluate the multi-stage pipeline with one model family (XGBoost, KNN or 1D-CNN).

Run: python src/06_train_models.py xgboost datasense2025      (model: xgboost | knn | cnn; dataset or "all")

Pipeline (identical for every model family):
  Stage 1   benign vs attack                  trained on stage1_train
  Stage 2   attack category                   trained on stage2_train (attacks only)
  Stage 3   attack subtype, hierarchical      one model per category, trained on that category's
                                              rows of stage3_train; a category with one subtype needs no model
  Chained   stage 1 -> stage 2 -> stage 3 of the predicted category, on every test row
  Single    one model predicting the subtype (benign included) directly, as a baseline

Data use: train = learning, validation (10%) = early stopping / choice of k, test (20%) = final scores only.
XGBoost uses raw features; KNN and CNN use the scaler fitted on the training split.

Output:
  results/metrics/<model>_<dataset>.json        every metric, confusion matrix and per-class score
  results/predictions/<model>/<dataset>.parquet  test labels and chained / single-stage predictions
  results/models/<model>/<dataset>/             trained models
  results/reports/<dataset>_<model>_report.md    readable report incl. consistency checks
"""
import copy
import json
import sys
import time
import warnings

import joblib
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from torch import nn
from xgboost import XGBClassifier

from config import MODELS, RANDOM_STATE, RESULTS, ROOT
from report_utils import CleaningReport

warnings.filterwarnings("ignore", message=".*Falling back to prediction using DMatrix.*")

SPLITS = ROOT / "data" / "splits"
TITLES = {"ciciot2023": "CIC-IoT-2023", "iomt2024": "IoMT CIC-BCCC 2024", "datasense2025": "DataSense CIC-IIoT 2025"}
MODEL_NAMES = {"xgboost": "XGBoost", "knn": "KNN", "cnn": "1D-CNN"}
DEVICE = "cuda"
VAL_SAMPLE = 300_000     # validation rows used for early stopping (random sample, real distribution)
SINGLE_CAP = {"ciciot2023": 100_000, "iomt2024": 100_000, "datasense2025": None}  # per-subtype cap, single-stage set
HIGH_SCORE = 0.999       # macro F1 above this is flagged for manual review

XGB_PARAMS = dict(n_estimators=1000, learning_rate=0.1, max_depth=8, subsample=0.8, colsample_bytree=0.8,
                  tree_method="hist", device=DEVICE, early_stopping_rounds=30, random_state=RANDOM_STATE)
KNN_PER_CLASS = 20_000   # KNN reference set: at most this many training rows per class (balanced)
KNN_K_GRID = (1, 3, 5, 9)
KNN_VAL_ROWS = 50_000    # validation rows used to choose k
CNN_EPOCHS, CNN_PATIENCE, CNN_BATCH, CNN_LR = 20, 3, 1024, 1e-3


def seed_everything():
    np.random.seed(RANDOM_STATE)
    torch.manual_seed(RANDOM_STATE)
    torch.cuda.manual_seed_all(RANDOM_STATE)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


# ----------------------------------------------------------------------------- models
class XGBModel:
    def fit(self, X, y, w, Xv, yv, wv, n_classes):
        self.m = XGBClassifier(**XGB_PARAMS, eval_metric="logloss" if n_classes == 2 else "mlogloss")
        self.m.fit(X, y, sample_weight=w, eval_set=[(Xv, yv)], sample_weight_eval_set=[wv], verbose=False)
        self.info = {"trees": int(self.m.best_iteration) + 1}

    def predict_proba(self, X):
        return self.m.predict_proba(X)

    def save(self, path):
        self.m.save_model(f"{path}.json")


class KNNModel:
    """Exact k-nearest neighbours on the GPU (Euclidean distance, majority vote) on a class-balanced reference set."""

    def fit(self, X, y, w, Xv, yv, wv, n_classes):
        rng = np.random.default_rng(RANDOM_STATE)
        idx = np.concatenate([rng.permutation(np.flatnonzero(y == c))[:KNN_PER_CLASS] for c in np.unique(y)])
        self.Xt = torch.tensor(X[idx], device=DEVICE)
        self.yt = torch.tensor(y[idx], device=DEVICE, dtype=torch.long)
        self.C = n_classes
        if len(Xv) > KNN_VAL_ROWS:
            pick = rng.choice(len(Xv), KNN_VAL_ROWS, replace=False)
            Xv, yv = Xv[pick], yv[pick]
        scores = {k: f1_score(yv, self._votes(Xv, k).argmax(1), average="macro") for k in KNN_K_GRID}
        self.k = max(scores, key=scores.get)
        self.info = {"k": self.k, "reference_rows": len(idx), "val_macro_f1_by_k": {str(k): round(v, 4) for k, v in scores.items()}}

    def _votes(self, X, k):
        out = np.empty((len(X), self.C), dtype=np.float32)
        batch = max(256, int(4e8 // len(self.Xt)))  # keeps the distance matrix around 1.6 GB
        for i in range(0, len(X), batch):
            xb = torch.tensor(X[i:i + batch], device=DEVICE)
            nn_idx = torch.cdist(xb, self.Xt).topk(k, largest=False).indices
            votes = torch.zeros(len(xb), self.C, device=DEVICE)
            votes.scatter_add_(1, self.yt[nn_idx], torch.ones_like(nn_idx, dtype=torch.float32))
            out[i:i + batch] = (votes / k).cpu().numpy()
        return out

    def predict_proba(self, X):
        return self._votes(X, self.k)

    def save(self, path):
        joblib.dump({"k": self.k, "reference_rows": int(len(self.Xt))}, f"{path}.joblib")


class Net(nn.Module):
    def __init__(self, n_classes):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv1d(1, 32, 3, padding=1), nn.BatchNorm1d(32), nn.ReLU(),
            nn.Conv1d(32, 64, 3, padding=1), nn.BatchNorm1d(64), nn.ReLU(), nn.MaxPool1d(2),
            nn.Conv1d(64, 64, 3, padding=1), nn.BatchNorm1d(64), nn.ReLU(), nn.AdaptiveMaxPool1d(8))
        self.head = nn.Sequential(nn.Flatten(), nn.Dropout(0.3), nn.Linear(64 * 8, 128), nn.ReLU(),
                                  nn.Linear(128, n_classes))

    def forward(self, x):
        return self.head(self.features(x.unsqueeze(1)))


class CNNModel:
    """1D-CNN over the scaled feature vector; weighted cross-entropy; early stopping on validation loss."""

    def fit(self, X, y, w, Xv, yv, wv, n_classes):
        seed_everything()
        cw = np.zeros(n_classes, dtype=np.float32)
        for c in np.unique(y):
            cw[c] = w[y == c][0]
        self.net = Net(n_classes).to(DEVICE)
        loss_fn = nn.CrossEntropyLoss(weight=torch.tensor(cw, device=DEVICE))
        opt = torch.optim.Adam(self.net.parameters(), lr=CNN_LR)
        Xt, yt = torch.tensor(X, device=DEVICE), torch.tensor(y, device=DEVICE, dtype=torch.long)
        Xvt, yvt = torch.tensor(Xv, device=DEVICE), torch.tensor(yv, device=DEVICE, dtype=torch.long)
        gen = torch.Generator(device=DEVICE).manual_seed(RANDOM_STATE)
        best, best_state, bad, history = np.inf, None, 0, []
        for epoch in range(1, CNN_EPOCHS + 1):
            self.net.train()
            perm = torch.randperm(len(Xt), device=DEVICE, generator=gen)
            total = 0.0
            for i in range(0, len(Xt), CNN_BATCH):
                b = perm[i:i + CNN_BATCH]
                opt.zero_grad()
                loss = loss_fn(self.net(Xt[b]), yt[b])
                loss.backward()
                opt.step()
                total += loss.item() * len(b)
            self.net.eval()
            with torch.no_grad():
                logits = torch.cat([self.net(Xvt[i:i + 65536]) for i in range(0, len(Xvt), 65536)])
                vloss = loss_fn(logits, yvt).item()
                vf1 = f1_score(yv, logits.argmax(1).cpu().numpy(), average="macro")
            history.append({"epoch": epoch, "train_loss": round(total / len(Xt), 5), "val_loss": round(vloss, 5),
                            "val_macro_f1": round(vf1, 5)})
            if vloss < best - 1e-5:
                best, best_state, bad = vloss, copy.deepcopy(self.net.state_dict()), 0
            else:
                bad += 1
                if bad >= CNN_PATIENCE:
                    break
        self.net.load_state_dict(best_state)
        self.info = {"epochs_run": len(history), "best_epoch": int(np.argmin([h["val_loss"] for h in history]) + 1),
                     "history": history}

    def predict_proba(self, X):
        self.net.eval()
        out = []
        with torch.no_grad():
            for i in range(0, len(X), 65536):
                out.append(torch.softmax(self.net(torch.tensor(X[i:i + 65536], device=DEVICE)), 1).cpu().numpy())
        return np.concatenate(out)

    def save(self, path):
        torch.save(self.net.state_dict(), f"{path}.pt")


MODEL_CLASSES = {"xgboost": XGBModel, "knn": KNNModel, "cnn": CNNModel}


class ConstantModel:
    """A category with a single subtype: the subtype is known once the category is."""
    info = {"note": "single subtype, no model needed"}

    def predict_proba(self, X):
        return np.ones((len(X), 1), dtype=np.float32)


# ----------------------------------------------------------------------------- helpers
def load_split(name, split, columns=None):
    return pd.concat([pd.read_parquet(p, columns=columns) for p in sorted((SPLITS / name / split).glob("*.parquet"))],
                     ignore_index=True)


def scores(y_true, y_pred, labels):
    return {
        "accuracy": accuracy_score(y_true, y_pred),
        "macro_precision": precision_score(y_true, y_pred, labels=labels, average="macro", zero_division=0),
        "macro_recall": recall_score(y_true, y_pred, labels=labels, average="macro", zero_division=0),
        "macro_f1": f1_score(y_true, y_pred, labels=labels, average="macro", zero_division=0),
        "weighted_f1": f1_score(y_true, y_pred, labels=labels, average="weighted", zero_division=0),
    }


def detection_rates(true_attack, pred_attack):
    true_attack, pred_attack = np.asarray(true_attack, bool), np.asarray(pred_attack, bool)
    return {"false_alarm_rate": float((pred_attack & ~true_attack).sum() / max(1, (~true_attack).sum())),
            "missed_attack_rate": float((~pred_attack & true_attack).sum() / max(1, true_attack.sum()))}


def per_class(y_true, y_pred, labels):
    rep = classification_report(y_true, y_pred, labels=labels, output_dict=True, zero_division=0)
    return {c: {"precision": rep[c]["precision"], "recall": rep[c]["recall"], "f1": rep[c]["f1-score"],
                "support": int(rep[c]["support"])} for c in labels}


def single_stage_set(name, rare):
    """Balanced training set for the single-stage baseline (same rows for every model family)."""
    path = SPLITS / name / "single_train.parquet"
    if path.exists():
        return pd.read_parquet(path)
    cap = SINGLE_CAP[name]
    counts = load_split(name, "train", ["subtype"])["subtype"].value_counts()
    frac = {s: 1.0 if cap is None else min(1.0, cap / n) for s, n in counts.items()}
    rng = np.random.default_rng(RANDOM_STATE)
    parts = []
    for p in sorted((SPLITS / name / "train").glob("*.parquet")):
        d = pd.read_parquet(p)
        d = d[~d["subtype"].isin(rare)]
        parts.append(d[rng.random(len(d)) < d["subtype"].map(frac).to_numpy()])
    df = pd.concat(parts, ignore_index=True).sample(frac=1.0, random_state=RANDOM_STATE)
    df.to_parquet(path, index=False)
    return df


# ----------------------------------------------------------------------------- main run
def run(model_key, name):
    t_all = time.time()
    seed_everything()
    meta = json.loads((SPLITS / name / "meta.json").read_text(encoding="utf-8"))
    feats, rare = meta["features"], set(meta["rare_subtypes_removed_from_stage3"])
    families, fam_w = meta["stage3_families"], meta["stage3_family_class_weights"]
    scaled = model_key in ("knn", "cnn")
    sc = joblib.load(SPLITS / name / "scaler.joblib")["scaler"] if scaled else None

    def X_of(df):
        X = df[feats].to_numpy(np.float32)
        if scaled:
            X = sc.transform(np.log1p(np.clip(X.astype(np.float64), 0, None))).astype(np.float32)
        return X

    model_dir = MODELS / model_key / name
    model_dir.mkdir(parents=True, exist_ok=True)
    print(f"=== {MODEL_NAMES[model_key]} | {TITLES[name]}", flush=True)

    val = load_split(name, "val")
    if len(val) > VAL_SAMPLE:
        val = val.sample(VAL_SAMPLE, random_state=RANDOM_STATE)
    test = load_split(name, "test")
    Xval, Xtest = X_of(val), X_of(test)
    test_attack = (test["is_attack"] == 1).to_numpy()
    test_core = (~test["subtype"].isin(rare)).to_numpy()      # rows used for stage 3, chained and single-stage
    print(f"  validation sample {len(val):,} | test {len(test):,} rows", flush=True)

    result = {"model": model_key, "dataset": name, "stages": {}, "info": {}, "warnings": []}

    def train(tag, tr, target, classes, weights, val_mask):
        """Fit one model; returns (model, label encoder)."""
        enc = {c: i for i, c in enumerate(classes)}
        y = tr[target].astype(str).map(enc).to_numpy()
        w = tr[target].astype(str).map(weights).to_numpy(np.float64)
        v = val[val_mask]
        yv = v[target].astype(str).map(enc).to_numpy()
        wv = v[target].astype(str).map(weights).to_numpy(np.float64)
        t0 = time.time()
        m = MODEL_CLASSES[model_key]()
        m.fit(X_of(tr), y, w, Xval[val_mask.to_numpy()], yv, wv, len(classes))
        m.save(model_dir / tag)
        result["info"][tag] = {**m.info, "train_rows": len(tr), "classes": len(classes),
                               "train_seconds": round(time.time() - t0, 1)}
        print(f"  {tag}: trained on {len(tr):,} rows, {len(classes)} classes, {time.time() - t0:.0f}s "
              f"{ {k: v for k, v in m.info.items() if k != 'history'} }", flush=True)
        return m

    # ---------------- Stage 1 ----------------
    cls1 = meta["classes"]["stage1"]
    m1 = train("stage1", pd.read_parquet(SPLITS / name / "stage1_train.parquet"), "is_attack", cls1,
               meta["class_weights"]["stage1"], pd.Series(True, index=val.index))
    p1 = m1.predict_proba(Xtest)[:, cls1.index("1")]
    pred1 = (p1 >= 0.5).astype(int)
    y1 = test["is_attack"].to_numpy()
    s1 = scores(y1, pred1, [0, 1])
    s1.update(detection_rates(y1, pred1), roc_auc=roc_auc_score(y1, p1), test_rows=len(test))
    s1["confusion"] = confusion_matrix(y1, pred1, labels=[0, 1]).tolist()
    s1["classes"] = ["benign", "attack"]
    s1["per_class"] = per_class(np.where(y1 == 1, "attack", "benign"), np.where(pred1 == 1, "attack", "benign"),
                                ["benign", "attack"])
    result["stages"]["1"] = s1

    # ---------------- Stage 2 ----------------
    cls2 = meta["classes"]["stage2"]
    m2 = train("stage2", pd.read_parquet(SPLITS / name / "stage2_train.parquet"), "category", cls2,
               meta["class_weights"]["stage2"], val["is_attack"] == 1)
    att = test[test_attack]
    pred2 = np.asarray(cls2)[m2.predict_proba(Xtest[test_attack]).argmax(1)]
    s2 = scores(att["category"], pred2, cls2)
    s2.update(test_rows=int(test_attack.sum()), classes=cls2,
              confusion=confusion_matrix(att["category"], pred2, labels=cls2).tolist(),
              per_class=per_class(att["category"], pred2, cls2))
    result["stages"]["2"] = s2

    # ---------------- Stage 3: one model per category ----------------
    st3 = pd.read_parquet(SPLITS / name / "stage3_train.parquet")
    fam_models = {}
    for cat, subs in families.items():
        if len(subs) == 1:
            fam_models[cat] = ConstantModel()
            result["info"][f"stage3_{cat}"] = ConstantModel.info
            continue
        fam_models[cat] = train(f"stage3_{cat}", st3[st3["category"] == cat], "subtype", subs, fam_w[cat],
                                (val["category"] == cat) & ~val["subtype"].isin(rare))

    def stage3_predict(X, cats):
        out = np.empty(len(X), dtype=object)
        for cat in np.unique(cats):
            sel = cats == cat
            out[sel] = np.asarray(families[cat])[fam_models[cat].predict_proba(X[sel]).argmax(1)]
        return out

    core_att = test_attack & test_core
    true_sub = test.loc[core_att, "subtype"].to_numpy()
    pred3 = stage3_predict(Xtest[core_att], test.loc[core_att, "category"].to_numpy())  # given the true category
    cls3 = sorted(s for subs in families.values() for s in subs)
    s3 = scores(true_sub, pred3, cls3)
    s3.update(test_rows=int(core_att.sum()), classes=cls3,
              confusion=confusion_matrix(true_sub, pred3, labels=cls3).tolist(),
              per_class=per_class(true_sub, pred3, cls3))
    result["stages"]["3"] = s3

    # ---------------- Chained pipeline on every core test row ----------------
    Xc, core = Xtest[test_core], test[test_core]
    is_att = pred1[test_core] == 1
    chain_cat = np.full(len(core), "benign", dtype=object)
    chain_sub = np.full(len(core), "benign", dtype=object)
    if is_att.any():
        chain_cat[is_att] = np.asarray(cls2)[m2.predict_proba(Xc[is_att]).argmax(1)]
        chain_sub[is_att] = stage3_predict(Xc[is_att], chain_cat[is_att])
    cats_all = ["benign"] + cls2
    subs_all = ["benign"] + cls3
    chained = {"category_" + k: v for k, v in scores(core["category"], chain_cat, cats_all).items()}
    chained.update({"subtype_" + k: v for k, v in scores(core["subtype"], chain_sub, subs_all).items()})
    chained.update(detection_rates(core["is_attack"], chain_sub != "benign"), test_rows=len(core),
                   category_classes=cats_all, category_confusion=confusion_matrix(core["category"], chain_cat, labels=cats_all).tolist(),
                   subtype_per_class=per_class(core["subtype"], chain_sub, subs_all))
    result["chained"] = chained

    # ---------------- Single-stage baseline ----------------
    single_tr = single_stage_set(name, rare)
    cls_s = sorted(single_tr["subtype"].unique())
    cnt = single_tr["subtype"].value_counts()
    w_s = {c: len(single_tr) / (len(cls_s) * n) for c, n in cnt.items()}
    ms = train("single_stage", single_tr, "subtype", cls_s, w_s, ~val["subtype"].isin(rare))
    single_sub = np.asarray(cls_s)[ms.predict_proba(Xc).argmax(1)]
    sub_to_cat = dict(zip(core["subtype"], core["category"]))
    single_cat = pd.Series(single_sub).map(sub_to_cat).to_numpy()
    single = {"category_" + k: v for k, v in scores(core["category"], single_cat, cats_all).items()}
    single.update({"subtype_" + k: v for k, v in scores(core["subtype"], single_sub, subs_all).items()})
    single.update(detection_rates(core["is_attack"], single_sub != "benign"), test_rows=len(core))
    result["single_stage"] = single

    # ---------------- Consistency checks ----------------
    checks = []
    allowed = set(subs_all)
    checks.append(("Chained predictions use only known subtypes", set(chain_sub) <= allowed, ""))
    checks.append(("Chained subtype always belongs to the chained category",
                   all(c == "benign" if s == "benign" else s in families[c] for c, s in zip(chain_cat, chain_sub)), ""))
    metric_values = [v for st in result["stages"].values() for k, v in st.items() if isinstance(v, float)]
    checks.append(("All metrics within [0, 1]", all(0 <= v <= 1 for v in metric_values), ""))
    checks.append(("Stage 3 test rows = attack rows without rare subtypes", s3["test_rows"] == int(core_att.sum()), ""))
    for k, st in result["stages"].items():
        if st["macro_f1"] >= HIGH_SCORE:
            result["warnings"].append(f"Stage {k} macro F1 {st['macro_f1']:.4f} >= {HIGH_SCORE}: check the class separation is plausible")
    result["checks"] = [{"check": t, "pass": bool(ok)} for t, ok, _ in checks]
    for t, ok, _ in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {t}")
    for wmsg in result["warnings"]:
        print(f"  [REVIEW] {wmsg}")
    if not all(ok for _, ok, _ in checks):
        raise SystemExit("CONSISTENCY CHECK FAILED - see above")

    # ---------------- Save ----------------
    result["info"]["total_minutes"] = round((time.time() - t_all) / 60, 2)
    (RESULTS / "metrics").mkdir(parents=True, exist_ok=True)
    (RESULTS / "metrics" / f"{model_key}_{name}.json").write_text(json.dumps(result, indent=1, default=float), encoding="utf-8")
    pdir = RESULTS / "predictions" / model_key
    pdir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"is_attack": core["is_attack"].to_numpy(), "category": core["category"].to_numpy(),
                  "subtype": core["subtype"].to_numpy(), "chain_category": chain_cat, "chain_subtype": chain_sub,
                  "single_subtype": single_sub}).to_parquet(pdir / f"{name}.parquet", index=False)
    write_report(result)
    print(f"  stage macro F1: {s1['macro_f1']:.4f} / {s2['macro_f1']:.4f} / {s3['macro_f1']:.4f} | chained subtype "
          f"{chained['subtype_macro_f1']:.4f} | single {single['subtype_macro_f1']:.4f} | "
          f"{result['info']['total_minutes']} min\n", flush=True)


def write_report(r):
    name, mk = r["dataset"], r["model"]
    rep = CleaningReport(f"{TITLES[name]} - {MODEL_NAMES[mk]}", kind="Model Report")
    rep.text("Scores are on the untouched test split (20%, real class distribution). Stage 2 and 3 scores assume the "
             "earlier stage was right; the chained scores send every test row through the whole pipeline.")
    rows = []
    for k, label in (("1", "Stage 1: benign / attack"), ("2", "Stage 2: attack category"), ("3", "Stage 3: attack subtype")):
        s = r["stages"][k]
        rows.append((label, f"{s['test_rows']:,}", f"{s['accuracy']:.4f}", f"{s['macro_precision']:.4f}",
                     f"{s['macro_recall']:.4f}", f"**{s['macro_f1']:.4f}**"))
    rep.h2("Stage scores")
    rep.table(pd.DataFrame(rows, columns=["Stage", "Test rows", "Accuracy", "Macro precision", "Macro recall", "Macro F1"]))
    s1 = r["stages"]["1"]
    rep.text(f"Stage 1: ROC-AUC {s1['roc_auc']:.4f}, false alarms on benign traffic {s1['false_alarm_rate']:.3%}, "
             f"missed attacks {s1['missed_attack_rate']:.3%}.")
    c, s = r["chained"], r["single_stage"]
    rep.h2("Chained multi-stage vs single-stage")
    rep.table(pd.DataFrame([
        ("Category macro F1", f"{c['category_macro_f1']:.4f}", f"{s['category_macro_f1']:.4f}"),
        ("Subtype macro F1", f"{c['subtype_macro_f1']:.4f}", f"{s['subtype_macro_f1']:.4f}"),
        ("Subtype accuracy", f"{c['subtype_accuracy']:.4f}", f"{s['subtype_accuracy']:.4f}"),
        ("False alarms on benign", f"{c['false_alarm_rate']:.3%}", f"{s['false_alarm_rate']:.3%}"),
        ("Missed attacks", f"{c['missed_attack_rate']:.3%}", f"{s['missed_attack_rate']:.3%}"),
    ], columns=["Metric", "Multi-stage (chained)", "Single-stage"]))
    rep.h2("Weakest subtypes (Stage 3, given the right category)")
    pc = r["stages"]["3"]["per_class"]
    worst = sorted(pc.items(), key=lambda kv: kv[1]["f1"])[:8]
    rep.table(pd.DataFrame([(k, f"{v['precision']:.3f}", f"{v['recall']:.3f}", f"{v['f1']:.3f}", f"{v['support']:,}")
                            for k, v in worst], columns=["Subtype", "Precision", "Recall", "F1", "Test rows"]))
    rep.h2("Training details")
    rep.table(pd.DataFrame([(k, json.dumps({a: b for a, b in v.items() if a != "history"})) for k, v in r["info"].items()
                            if isinstance(v, dict)], columns=["Model", "Details"]))
    rep.h2("Consistency checks")
    rep.bullets([f"{'PASS' if c['pass'] else 'FAIL'}: {c['check']}" for c in r["checks"]] +
                [f"REVIEW: {w}" for w in r["warnings"]])
    rep.save(RESULTS / "reports" / f"{name}_{mk}_report.md")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in MODEL_CLASSES:
        raise SystemExit("usage: python src/06_train_models.py <xgboost|knn|cnn> <dataset|all>")
    model_key = sys.argv[1]
    names = sys.argv[2:] or ["all"]
    if names == ["all"]:
        names = ["datasense2025", "iomt2024", "ciciot2023"]
    for n in names:
        if n not in TITLES:
            raise SystemExit(f"Unknown dataset: {n}")
        run(model_key, n)
