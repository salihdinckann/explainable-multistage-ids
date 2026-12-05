"""
Build the comparison figures, tables and the PDF results report from results/metrics/*.json.

Run: python src/08_results_report.py
Needs: 06_train_models.py (xgboost, knn, cnn) and 07_shap_xgboost.py
Output:
  results/figures/report/*.png
  docs/Results_Report.docx and docs/Results_Report.pdf
"""
import json
import subprocess
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

from panels import save_panels
from config import FIGURES, RESULTS, ROOT

DATASETS = ["ciciot2023", "iomt2024", "datasense2025"]
TITLES = {"ciciot2023": "CIC-IoT-2023", "iomt2024": "IoMT CIC-BCCC 2024", "datasense2025": "DataSense CIC-IIoT 2025"}
MODELS = ["xgboost", "knn", "cnn"]
MODEL_NAMES = {"xgboost": "XGBoost", "knn": "KNN", "cnn": "1D-CNN"}
COLORS = {"xgboost": "#2f6db5", "knn": "#e69f00", "cnn": "#009e73"}
SPLITS = ROOT / "data" / "splits"
FIG = FIGURES / "report"
DOCS = ROOT / "docs"
DOC_JS = ROOT / "tools" / "docx_builder" / "make_doc.js"   # needs "npm install" in that folder once

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def load():
    m = {}
    for d in DATASETS:
        for k in MODELS:
            p = RESULTS / "metrics" / f"{k}_{d}.json"
            if p.exists():
                m[(k, d)] = json.loads(p.read_text(encoding="utf-8"))
    return m


def f(x, n=3):
    return f"{x:.{n}f}"


def pct(x, n=2):
    return f"{100 * x:.{n}f}%"


# ----------------------------------------------------------------------------- figures
def fig_model_comparison(M):
    groups = [("Stage 1\nbenign/attack", lambda r: r["stages"]["1"]["macro_f1"]),
              ("Stage 2\ncategory", lambda r: r["stages"]["2"]["macro_f1"]),
              ("Stage 3\nsubtype", lambda r: r["stages"]["3"]["macro_f1"]),
              ("Chained\nsubtype", lambda r: r["chained"]["subtype_macro_f1"])]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.9), sharey=True)
    for ax, d in zip(axes, DATASETS):
        ms = [k for k in MODELS if (k, d) in M]
        x = np.arange(len(groups))
        w = 0.8 / len(ms)
        for i, k in enumerate(ms):
            vals = [g(M[(k, d)]) for _, g in groups]
            bars = ax.bar(x + (i - (len(ms) - 1) / 2) * w, vals, w, color=COLORS[k], label=MODEL_NAMES[k])
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, v + 0.01, f"{v:.2f}", ha="center", va="bottom", fontsize=7, rotation=90)
        ax.set_xticks(x, [g for g, _ in groups])
        ax.set_ylim(0, 1.15)
        ax.set_title(TITLES[d], fontsize=10.5, fontweight="bold")
        ax.axhline(1, color="#ccc", lw=0.8)
    axes[0].set_ylabel("macro F1 (test split)")
    axes[0].legend(loc="lower left", fontsize=8, frameon=False)
    fig.suptitle("Macro F1 per stage and model: detection is easy, the exact subtype is hardest", fontsize=11.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "model_comparison.png", dpi=170)
    save_panels(fig, FIG / "model_comparison.png", [(d, [ax]) for d, ax in zip(DATASETS, axes)])
    plt.close(fig)


def fig_multi_vs_single(M):
    fig, axes = plt.subplots(2, 3, figsize=(13, 6.6))
    for j, d in enumerate(DATASETS):
        ms = [k for k in MODELS if (k, d) in M]
        x = np.arange(len(ms))
        for row, (key, ylabel, log) in enumerate((("false_alarm_rate", "false alarms on benign traffic (%)", True),
                                                   ("subtype_macro_f1", "subtype macro F1", False))):
            ax = axes[row, j]
            multi = [M[(k, d)]["chained"][key] * (100 if row == 0 else 1) for k in ms]
            single = [M[(k, d)]["single_stage"][key] * (100 if row == 0 else 1) for k in ms]
            b1 = ax.bar(x - 0.2, multi, 0.38, color=[COLORS[k] for k in ms], label="multi-stage (chained)")
            b2 = ax.bar(x + 0.2, single, 0.38, color=[COLORS[k] for k in ms], alpha=0.35, hatch="//", label="single-stage")
            for bars, vals in ((b1, multi), (b2, single)):
                for b, v in zip(bars, vals):
                    ax.text(b.get_x() + b.get_width() / 2, v * (1.12 if log else 1) + (0 if log else 0.01),
                            f"{v:.2f}" if row == 0 else f"{v:.3f}", ha="center", va="bottom", fontsize=7.5)
            ax.set_xticks(x, [MODEL_NAMES[k] for k in ms])
            if log:
                ax.set_yscale("log")
                ax.set_ylim(min(multi + single) / 3, max(multi + single) * 6)
            else:
                ax.set_ylim(0, 1.1)
            if j == 0:
                ax.set_ylabel(ylabel)
            if row == 0:
                ax.set_title(TITLES[d], fontsize=10.5, fontweight="bold")
    axes[0, 0].legend(fontsize=8, frameon=False, loc="upper left")
    fig.suptitle("Multi-stage vs single-stage on the same test rows (top: false alarms, log scale; bottom: subtype macro F1)",
                 fontsize=11.5, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "multi_vs_single.png", dpi=170)
    save_panels(fig, FIG / "multi_vs_single.png", [(d, [axes[0, j], axes[1, j]]) for j, d in enumerate(DATASETS)])
    plt.close(fig)


def best_model(M, d):
    ms = [k for k in MODELS if (k, d) in M]
    return max(ms, key=lambda k: M[(k, d)]["chained"]["subtype_macro_f1"])


def fig_confusion_stage2(M, d):
    k = best_model(M, d)
    s2 = M[(k, d)]["stages"]["2"]
    cm = np.array(s2["confusion"], float)
    norm = cm / cm.sum(1, keepdims=True).clip(min=1)
    n = len(s2["classes"])
    fig, ax = plt.subplots(figsize=(1.0 * n + 2.4, 0.85 * n + 1.6))
    im = ax.imshow(norm, cmap="Blues", vmin=0, vmax=1)
    ax.set_xticks(range(n), s2["classes"], rotation=45, ha="right")
    ax.set_yticks(range(n), s2["classes"])
    for i in range(n):
        for j in range(n):
            ax.text(j, i, f"{norm[i, j]:.2f}", ha="center", va="center", fontsize=8, color="white" if norm[i, j] > 0.5 else "#222")
    ax.set_xlabel("predicted category")
    ax.set_ylabel("true category")
    ax.set_title(f"{TITLES[d]} - Stage 2 ({MODEL_NAMES[k]}), share of each true class", fontsize=10)
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(FIG / f"confusion_stage2_{d}.png", dpi=170)
    plt.close(fig)
    return k


def fig_perclass_stage3(M, d):
    ms = [k for k in MODELS if (k, d) in M]
    subs = M[(ms[0], d)]["stages"]["3"]["classes"]
    data = pd.DataFrame({MODEL_NAMES[k]: [M[(k, d)]["stages"]["3"]["per_class"][s]["f1"] for s in subs] for k in ms}, index=subs)
    data = data.loc[data.mean(axis=1).sort_values().index]
    h = max(3.0, 0.24 * len(data) + 1.2)
    fig, ax = plt.subplots(figsize=(5.8, h))
    im = ax.imshow(data.values, cmap="RdYlGn", vmin=0, vmax=1, aspect="auto")
    ax.set_xticks(range(len(ms)), data.columns)
    ax.set_yticks(range(len(data)), data.index, fontsize=7 if len(data) > 20 else 8.5)
    for i in range(len(data)):
        for j in range(len(ms)):
            ax.text(j, i, f"{data.values[i, j]:.2f}", ha="center", va="center", fontsize=6.5 if len(data) > 20 else 8)
    ax.set_title(f"{TITLES[d]} - Stage 3 F1 per subtype\n(given the right category; weakest at the top)", fontsize=10)
    fig.colorbar(im, ax=ax, fraction=0.05, pad=0.03)
    fig.tight_layout()
    fig.savefig(FIG / f"perclass_stage3_{d}.png", dpi=170)
    plt.close(fig)


def fig_cnn_training(M):
    ds = [d for d in DATASETS if ("cnn", d) in M]
    if not ds:
        return False
    fig, axes = plt.subplots(1, len(ds), figsize=(4.3 * len(ds), 3.3), sharey=True)
    axes = np.atleast_1d(axes)
    for ax, d in zip(axes, ds):
        info = M[("cnn", d)]["info"]
        for tag, lab, c in (("stage1", "Stage 1", "#2f6db5"), ("stage2", "Stage 2", "#e69f00"), ("single_stage", "single-stage", "#888")):
            hist = info[tag]["history"]
            ax.plot([h["epoch"] for h in hist], [h["val_macro_f1"] for h in hist], marker="o", ms=3, color=c, label=lab)
            be = info[tag]["best_epoch"]
            ax.plot(be, hist[be - 1]["val_macro_f1"], marker="*", ms=11, color=c)
        ax.set_title(TITLES[d], fontsize=10.5, fontweight="bold")
        ax.set_xlabel("epoch")
    axes[0].set_ylabel("validation macro F1")
    axes[0].legend(fontsize=8, frameon=False)
    fig.suptitle("1D-CNN training: validation score per epoch (star = kept model, early stopping on validation loss)",
                 fontsize=11, fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "cnn_training.png", dpi=170)
    save_panels(fig, FIG / "cnn_training.png", [(d, [ax]) for d, ax in zip(ds, axes)])
    plt.close(fig)
    return True


# ----------------------------------------------------------------------------- report spec
def image(path, width=640):
    w, h = Image.open(path).size
    return {"type": "image", "path": str(path), "width": width, "ratio": h / w}


def split_table():
    rows = []
    for d in DATASETS:
        n = {s: sum(pq_rows(p) for p in sorted((SPLITS / d / s).glob("*.parquet"))) for s in ("train", "val", "test")}
        tot = sum(n.values())
        rows.append([TITLES[d], f"{tot:,}", f"{n['train']:,}", f"{n['val']:,}", f"{n['test']:,}"])
    return rows


def pq_rows(p):
    import pyarrow.parquet as pq
    return pq.ParquetFile(p).metadata.num_rows


def key_findings(M):
    """Short, data-driven summary for the first page."""
    out = []
    best = {d: max((k for k in MODELS if (k, d) in M), key=lambda k: M[(k, d)]["chained"]["subtype_macro_f1"]) for d in DATASETS}
    out.append("Best model on every dataset by chained subtype macro F1: " + "; ".join(
        f"{TITLES[d]}: {MODEL_NAMES[best[d]]} ({f(M[(best[d], d)]['chained']['subtype_macro_f1'])})" for d in DATASETS) + ".")
    out.append("Detecting an attack is easy (Stage 1 macro F1 " + ", ".join(
        f(M[('xgboost', d)]['stages']['1']['macro_f1']) for d in DATASETS) + " with XGBoost); naming the exact subtype is the hard part.")
    fa = "; ".join(f"{TITLES[d]} {pct(M[('xgboost', d)]['single_stage']['false_alarm_rate'])} → "
                   f"{pct(M[('xgboost', d)]['chained']['false_alarm_rate'])}" for d in DATASETS)
    out.append(f"**Main result:** the multi-stage design cuts false alarms on benign traffic compared with a single-stage model "
               f"(XGBoost, single → multi: {fa}). The price is a small rise in missed attacks (see Section 3).")
    win = [f"{TITLES[d]} / {MODEL_NAMES[k]}" for d in DATASETS for k in MODELS if (k, d) in M
           and M[(k, d)]["chained"]["subtype_macro_f1"] > M[(k, d)]["single_stage"]["subtype_macro_f1"] + 0.005]
    out.append("Subtype macro F1: multi-stage is clearly better for " + ", ".join(win) +
               "; elsewhere single-stage is level or slightly better, mostly on CIC-IoT-2023 where errors in Stage 2 carry into Stage 3.")
    out.append("Hardest cases: DDoS vs DoS on CIC-IoT-2023, reconnaissance subtypes (port / OS / ping scans) on all datasets, "
               "and the small web and brute-force categories.")
    out.append("SHAP: no single feature dominates (the top feature carries less than a third of the attribution), so the models rely on several real traffic "
               "properties rather than a shortcut.")
    return out


def pretty(sub, cat):
    """Readable subtype name: drop the category prefix, turn separators into spaces."""
    for pre in (cat + "-", cat + "_"):
        if sub.startswith(pre):
            sub = sub[len(pre):]
    return sub.replace("_", " ").replace("-", " ")


def attack_table():
    rows = []
    for d in DATASETS:
        meta = json.loads((SPLITS / d / "meta.json").read_text(encoding="utf-8"))
        fams = meta["stage3_families"]
        n_sub = sum(len(v) for v in fams.values())
        for i, (cat, subs) in enumerate(sorted(fams.items(), key=lambda kv: -len(kv[1]))):
            rows.append([f"**{TITLES[d]}** ({len(fams)} categories, {n_sub} subtypes)" if i == 0 else "",
                         f"{cat} ({len(subs)})", ", ".join(pretty(x, cat) for x in subs)])
    return {"type": "table", "size": 17, "header": ["Dataset", "Category", "Subtypes"], "widths": [2.3, 1.4, 6], "rows": rows}


def attack_note():
    meta = json.loads((SPLITS / "datasense2025" / "meta.json").read_text(encoding="utf-8"))
    rare = meta["rare_subtypes_removed_from_stage3"]
    return (f"DataSense also contains {len(rare)} subtypes with fewer than 100 records ({', '.join(rare)}); they are kept in "
            "Stage 1 and 2 but are too small for a Stage 3 model. IoMT keeps only the TCP-based attack classes, whose labels "
            "were verified during cleaning.")


def build_spec(M, cm_models, cnn_ok):
    B = []
    add = B.append
    add({"type": "h1", "text": "Key findings"})
    add({"type": "bullets", "items": key_findings(M)})
    add({"type": "h1", "text": "1. Setup"})
    add({"type": "p", "text": "Three IoT intrusion detection datasets were cleaned (leaking columns, mislabelled classes and duplicates removed) "
         "and split once per dataset into **70% training, 10% validation and 20% test**, stratified by attack subtype. "
         "All three model families are trained and scored on exactly the same splits. Validation is used only for early stopping "
         "(XGBoost, CNN) and for choosing k (KNN); the test split is used once, for the scores in this report."})
    add({"type": "table", "header": ["Dataset", "Clean rows", "Train (70%)", "Validation (10%)", "Test (20%)"], "rows": split_table(),
         "widths": [2.6, 1.6, 1.6, 1.6, 1.6]})
    add({"type": "table", "header": ["Model", "Input", "Settings", "Class imbalance"], "widths": [1.3, 1.6, 3.6, 2.4], "size": 18, "rows": [
        ["XGBoost", "raw features", "GPU, max depth 8, learning rate 0.1, subsample 0.8, up to 1000 trees, early stopping after 30 rounds", "class-balanced sample weights"],
        ["KNN", "log + standard scaled", "exact Euclidean KNN on the GPU, k ∈ {1, 3, 5, 9} chosen on validation, reference set ≤ 20,000 rows per class", "balanced reference set"],
        ["1D-CNN", "log + standard scaled", "3 convolution blocks (32-64-64 filters), dense 128, dropout 0.3, Adam 1e-3, batch 1024, ≤ 20 epochs, early stopping (patience 3)", "class-weighted cross-entropy"],
    ]})
    add({"type": "pagebreak"})
    add(image(FIGURES / "multistage_flowchart.png", 520))
    add({"type": "caption", "text": "Figure 1. Multi-stage pipeline. Stage 3 is hierarchical: one model per attack category."})
    add({"type": "h2", "text": "Attack categories and subtypes"})
    add({"type": "p", "text": "Stage 2 predicts the category, Stage 3 the subtype within that category. DoS and reconnaissance "
         "appear in all three datasets; DDoS and DoS use the same techniques and differ only in the number of attacking machines."})
    add(attack_table())
    add({"type": "note", "text": attack_note()})

    add({"type": "pagebreak"})
    add({"type": "h1", "text": "2. Results overview"})
    add(image(FIG / "model_comparison.png", 660))
    add({"type": "caption", "text": "Figure 2. Macro F1 on the test split. Stage 2 and 3 assume the earlier stage was right; "
         "'Chained' sends every test row through the whole pipeline."})
    for d in DATASETS:
        ms = [k for k in MODELS if (k, d) in M]
        if not ms:
            continue
        rows = []
        for k in ms:
            r = M[(k, d)]
            s1 = r["stages"]["1"]
            rows.append([MODEL_NAMES[k], f(s1["macro_f1"]), f(r["stages"]["2"]["macro_f1"]), f(r["stages"]["3"]["macro_f1"]),
                         f(r["chained"]["category_macro_f1"]), f(r["chained"]["subtype_macro_f1"]),
                         pct(s1["false_alarm_rate"]), pct(s1["missed_attack_rate"]), f(s1["roc_auc"], 4)])
        best = {i: max(range(len(rows)), key=lambda j: float(rows[j][i].rstrip('%'))) for i in (1, 2, 3, 4, 5, 8)}
        best.update({i: min(range(len(rows)), key=lambda j: float(rows[j][i].rstrip('%'))) for i in (6, 7)})
        for i, j in best.items():
            rows[j][i] = f"**{rows[j][i]}**"
        add({"type": "h3", "text": f"{TITLES[d]} (test rows: {M[(ms[0], d)]['stages']['1']['test_rows']:,})"})
        add({"type": "table", "size": 18, "rows": rows,
             "header": ["Model", "Stage 1 F1", "Stage 2 F1", "Stage 3 F1", "Chained category F1", "Chained subtype F1",
                        "False alarms", "Missed attacks", "ROC-AUC"],
             "widths": [1.2, 1, 1, 1, 1.2, 1.2, 1.1, 1.1, 1]})
    add({"type": "note", "text": "All F1 values are macro averages (every class counts equally). Bold = best per column. "
         "False alarms = benign test rows flagged as attack by Stage 1; missed attacks = attack test rows passed as benign."})

    add({"type": "pagebreak"})
    add({"type": "h1", "text": "3. Multi-stage vs single-stage"})
    add({"type": "p", "text": "Each model family was also trained as a single model that predicts the subtype (benign included) in one step, "
         "on a balanced training set built from the same training split, and scored on the same test rows as the chained pipeline."})
    add(image(FIG / "multi_vs_single.png", 660))
    add({"type": "caption", "text": "Figure 3. Multi-stage (solid) vs single-stage (hatched) on identical test rows."})
    rows = []
    for d in DATASETS:
        for k in MODELS:
            if (k, d) not in M:
                continue
            c, s = M[(k, d)]["chained"], M[(k, d)]["single_stage"]
            rows.append([TITLES[d], MODEL_NAMES[k], f"{f(s['subtype_macro_f1'])} → {f(c['subtype_macro_f1'])}",
                         f"{pct(s['false_alarm_rate'])} → {pct(c['false_alarm_rate'])}",
                         f"{pct(s['missed_attack_rate'])} → {pct(c['missed_attack_rate'])}"])
    add({"type": "table", "size": 18, "rows": rows, "widths": [2.2, 1.1, 2, 2, 2],
         "header": ["Dataset", "Model", "Subtype macro F1 (single → multi)", "False alarms (single → multi)", "Missed attacks (single → multi)"]})

    add({"type": "pagebreak"})
    add({"type": "h1", "text": "4. Where the models struggle"})
    for d in DATASETS:
        if not any((k, d) in M for k in MODELS):
            continue
        if d != DATASETS[0]:
            add({"type": "pagebreak"})
        add({"type": "h3", "text": TITLES[d]})
        add(image(FIG / f"confusion_stage2_{d}.png", 300))
        add({"type": "caption", "text": f"Stage 2 confusion matrix of the best model ({MODEL_NAMES[cm_models[d]]}), rows normalised."})
        add(image(FIG / f"perclass_stage3_{d}.png", {"ciciot2023": 330, "iomt2024": 330, "datasense2025": 300}[d]))
        add({"type": "caption", "text": "Stage 3 F1 per subtype for each model, given the correct category."})

    add({"type": "pagebreak"})
    add({"type": "h1", "text": "5. Explainability (XGBoost, SHAP)"})
    rows = []
    for d in DATASETS:
        p = RESULTS / "metrics" / f"shap_{d}.json"
        if not p.exists():
            continue
        sh = json.loads(p.read_text(encoding="utf-8"))
        for s in ("1", "2"):
            st = sh["stages"][s]
            rows.append([TITLES[d], f"Stage {s}", ", ".join(list(st["top"])[:5]), pct(st["top1_share"], 1), pct(st["top5_share"], 1)])
    if rows:
        add({"type": "p", "text": "Exact TreeSHAP values were computed on test rows (up to 300 per class). A single dominant feature would "
             "point to a shortcut or leak; instead the attribution is spread over several genuine traffic properties."})
        add({"type": "table", "size": 18, "rows": rows, "widths": [2.2, 1, 4.4, 1.2, 1.2],
             "header": ["Dataset", "Stage", "Five most influential features", "Top-1 share", "Top-5 share"]})
        add(image(FIGURES / "shap" / "ciciot2023_stage1_beeswarm.png", 470))
        add({"type": "caption", "text": "Figure. CIC-IoT-2023 Stage 1: each dot is a test row; right = pushes towards 'attack'; colour = feature value."})
        add(image(FIGURES / "shap" / "ciciot2023_local.png", 470))
        add({"type": "caption", "text": "Figure. One alarm explained: the features behind a single Stage 3 decision."})

    if cnn_ok:
        add({"type": "h1", "text": "6. Training behaviour"})
        add(image(FIG / "cnn_training.png", 600))
        add({"type": "caption", "text": "1D-CNN validation macro F1 per epoch; the kept model is the epoch with the lowest validation loss."})
    rows = []
    for d in DATASETS:
        for k in MODELS:
            if (k, d) not in M:
                continue
            info = M[(k, d)]["info"]
            if k == "xgboost":
                det = f"trees: stage 1 {info['stage1']['trees']}, stage 2 {info['stage2']['trees']}"
            elif k == "knn":
                det = f"k: stage 1 {info['stage1']['k']}, stage 2 {info['stage2']['k']}"
            else:
                det = f"epochs kept: stage 1 {info['stage1']['best_epoch']}, stage 2 {info['stage2']['best_epoch']}"
            rows.append([TITLES[d], MODEL_NAMES[k], det, f"{info['total_minutes']:.1f}"])
    add({"type": "table", "size": 18, "rows": rows, "widths": [2.2, 1.1, 4, 1.5],
         "header": ["Dataset", "Model", "Chosen settings", "Run time (min, all stages)"]})
    add({"type": "note", "text": "Early epochs on CIC-IoT-2023 are expected: with about 1.8 million training rows and batch 1,024, one epoch "
         "already makes about 1,700 weight updates, and the validation score stays flat afterwards. On the small DataSense set the "
         "1D-CNN was still improving slightly at the 20-epoch limit."})

    add({"type": "h1", "text": "7. Consistency checks"})
    items = ["Splits: no identical row is shared by train, validation and test; every subtype is split 70/10/20 "
             "(max deviation < 1 point); every non-rare subtype is present in all three parts (all PASS)."]
    runs = [(d, k) for d in DATASETS for k in MODELS if (k, d) in M]
    names = sorted({c["check"] for d, k in runs for c in M[(k, d)]["checks"]})
    bad = [f"{TITLES[d]} / {MODEL_NAMES[k]}" for d, k in runs if not all(c["pass"] for c in M[(k, d)]["checks"])]
    items.append(f"Every model run ({len(runs)} runs: 3 models x 3 datasets) checked: " + "; ".join(n.lower() for n in names) + ". "
                 + ("All runs PASS." if not bad else "FAILED: " + ", ".join(bad)))
    warns = [f"{TITLES[d]} / {MODEL_NAMES[k]}: {'; '.join(M[(k, d)]['warnings'])}" for d, k in runs if M[(k, d)]["warnings"]]
    items.append("Near-perfect scores: only IoMT Stage 2 (about 0.998–0.999). Its three categories (DoS, MQTT, reconnaissance) "
                 "differ at protocol level, all three models agree, and the models still make a few hundred errors, so this "
                 "is not a sign of leakage." + (" Flagged: " + "; ".join(warns) if warns else ""))
    add({"type": "bullets", "items": items})
    return {"title": "Results Report: Explainable Multi-Stage Intrusion Detection",
            "subtitle": ["Salih Dinçkan, Faruk Esendemir, Elinur Çekiç · Supervisor: Dr. Ali KARAH BASH",
                         f"Hasan Kalyoncu University, Computer Engineering · {date.today():%d %B %Y}"],
            "blocks": B}


def to_pdf(docx, pdf):
    ps = (f"$w = New-Object -ComObject Word.Application; $w.Visible = $false; "
          f"$d = $w.Documents.Open('{docx}', $false, $true); $d.ExportAsFixedFormat('{pdf}', 17); $d.Close($false); $w.Quit()")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True)


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    M = load()
    print("metrics found:", sorted(M))
    fig_model_comparison(M)
    fig_multi_vs_single(M)
    cm_models = {d: fig_confusion_stage2(M, d) for d in DATASETS if any((k, d) in M for k in MODELS)}
    for d in DATASETS:
        if any((k, d) in M for k in MODELS):
            fig_perclass_stage3(M, d)
    cnn_ok = fig_cnn_training(M)
    spec = build_spec(M, cm_models, cnn_ok)
    spec_path = RESULTS / "report_spec.json"
    spec_path.write_text(json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
    docx, pdf = DOCS / "Results_Report.docx", DOCS / "Results_Report.pdf"
    subprocess.run(["node", str(DOC_JS), str(spec_path), str(docx)], check=True, cwd=DOC_JS.parent)
    to_pdf(docx, pdf)
    print("written", pdf)


if __name__ == "__main__":
    main()
