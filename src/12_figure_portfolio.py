"""
Figure and table portfolio for the thesis / interim report.

Builds a wide set of figures and tables from the saved splits, models, predictions and metrics (no retraining), and a
catalog PDF that shows every item with a caption so the authors can choose what goes into the report.

Run: python src/12_figure_portfolio.py           (needs 04, 06 for all models, 07)
Output:
  results/figures/portfolio/P##_<name>.png
  results/tables/T##_<name>.csv
  docs/Figure_Portfolio.pdf (+ .docx)
"""
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import xgboost as xgb
from matplotlib.patches import FancyBboxPatch
from sklearn.metrics import f1_score, roc_curve

from panels import save_panels
from config import FIGURES, MODELS, RANDOM_STATE, RESULTS, ROOT

SRC = Path(__file__).resolve().parent


def _load(mod, file):
    spec = importlib.util.spec_from_file_location(mod, SRC / file)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


rr = _load("rr", "08_results_report.py")     # titles, colours, report renderer
tm = _load("tm", "06_train_models.py")       # CNN network definition

SPLITS = ROOT / "data" / "splits"
OUT = FIGURES / "portfolio"
TAB = RESULTS / "tables"
DS = ["ciciot2023", "iomt2024", "datasense2025"]
MS = ["xgboost", "knn", "cnn"]
T, MN, COL = rr.TITLES, rr.MODEL_NAMES, rr.COLORS
INK, MUTED, GRID = "#1f2328", "#57606a", "#d0d7de"
SEQ = "Blues"
DPI = 170
M = rr.load()
META = {d: json.loads((SPLITS / d / "meta.json").read_text(encoding="utf-8")) for d in DS}
CATALOG = []   # (kind, path, title, caption, width)

plt.rcParams.update({"font.size": 9, "axes.edgecolor": "#8c959f", "axes.titleweight": "bold", "axes.titlesize": 10,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False,
                     "legend.frameon": False, "figure.facecolor": "white"})


def save(fig, name, title, caption, width=600, section="Results", split=None):
    """Save the figure; with split=[labels], also save every panel as <name>_<label>.png (one panel per axis)."""
    path = OUT / f"{name}.png"
    fig.savefig(path, dpi=DPI, bbox_inches="tight")
    if split:
        axes = [a for a in fig.axes if a.get_label() != "<colorbar>"]
        save_panels(fig, path, [(lab, [ax]) for lab, ax in zip(split, axes)])
    plt.close(fig)
    CATALOG.append(("fig", section, path, title, caption, width))
    print("  figure", name, flush=True)


def table(df, name, title, caption, section="Results", widths=None, show=True):
    path = TAB / f"{name}.csv"
    df.to_csv(path, index=False)
    if show:
        CATALOG.append(("tab", section, df, title, caption, widths))
    print("  table ", name, flush=True)


def ygrid(ax):
    ax.yaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)


def split_cols(d, split, cols):
    return pd.concat([pd.read_parquet(p, columns=cols) for p in sorted((SPLITS / d / split).glob("*.parquet"))],
                     ignore_index=True)


def pretty(s):
    return s.replace("_", " ").replace("-", " ")


# ============================================================================ DATA
def data_figures():
    print("data figures", flush=True)
    counts = {}
    for d in DS:
        parts = {s: split_cols(d, s, ["category", "subtype"]) for s in ("train", "val", "test")}
        counts[d] = parts

    # P01 category distribution (log scale), one panel per dataset
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.6))
    for ax, d in zip(axes, DS):
        allc = pd.concat(counts[d].values())["category"].value_counts().sort_values()
        colors = ["#8c959f" if c == "benign" else "#2f6db5" for c in allc.index]
        ax.barh(allc.index, allc.values, color=colors, height=0.65)
        ax.set_xscale("log")
        ax.set_title(T[d])
        for y, v in enumerate(allc.values):
            ax.text(v * 1.15, y, f"{v:,}", va="center", fontsize=7, color=MUTED)
        ax.set_xlim(right=allc.max() * 12)
        ax.xaxis.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.set_xlabel("records (log scale)")
    fig.suptitle("Records per category after cleaning (benign in grey): the classes span four orders of magnitude",
                 fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P01_category_distribution", "Category distribution",
         "Number of clean records per category, log scale. The imbalance (e.g. millions of DDoS records versus a few "
         "thousand web or brute-force records in CIC-IoT-2023) is why macro F1, class caps and class weights are used.",
         section="Data", split=DS)

    # P02 subtype distribution per dataset
    for i, d in enumerate(DS):
        sub = pd.concat(counts[d].values())["subtype"].value_counts().sort_values()
        h = max(3.2, 0.17 * len(sub) + 1)
        fig, ax = plt.subplots(figsize=(7.5, h))
        cats = {s: c for c, subs in META[d]["stage3_families"].items() for s in subs}
        rare = set(META[d]["rare_subtypes_removed_from_stage3"])
        colors = ["#8c959f" if s == "benign" else ("#c0392b" if s in rare else "#2f6db5") for s in sub.index]
        ax.barh([pretty(s) for s in sub.index], sub.values, color=colors, height=0.7)
        ax.set_xscale("log")
        ax.xaxis.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", labelsize=7)
        ax.set_xlabel("records (log scale)")
        ax.set_title(f"{T[d]}: records per subtype" + (" (red = too rare for Stage 3)" if rare else ""))
        fig.tight_layout()
        save(fig, f"P02{'abc'[i]}_subtype_distribution_{d}", f"Subtype distribution – {T[d]}",
             f"Clean records per subtype in {T[d]} (log scale)." +
             (" Red bars: subtypes with fewer than 100 records, kept for Stage 1 and 2 only." if rare else ""),
             width=480, section="Data")

    # P03 cleaning funnel from the cleaning reports
    steps = {}
    for d in DS:
        md = (RESULTS / "reports" / f"{d}_cleaning_report.md").read_text(encoding="utf-8")
        md = md[md.index("Row cleaning steps"):]
        md = md[:md.index("\n## ")]
        rows = re.findall(r"^\| ([^|]+) \| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \| ([^|]+) \|$", md, re.M)
        steps[d] = [(r[0].strip(), int(r[1].replace(",", "")), int(r[2].replace(",", "")), int(r[3].replace(",", "")))
                    for r in rows if r[0].strip() not in ("Rows",)]
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.4))
    for ax, d in zip(axes, DS):
        st = [s for s in steps[d] if s[2] > 0]
        raw, clean = steps[d][0][1], steps[d][-1][3]
        labels = ["raw"] + [s[0] for s in st] + ["clean"]
        vals = [raw] + [-s[2] for s in st] + [clean]
        bottoms, run = [], raw
        for j, v in enumerate(vals):
            if j == 0 or j == len(vals) - 1:
                bottoms.append(0)
            else:
                run += v
                bottoms.append(run)
        heights = [abs(v) for v in vals]
        colors = ["#2f6db5"] + ["#c0392b"] * len(st) + ["#009e73"]
        ax.bar(range(len(vals)), heights, bottom=bottoms, color=colors, width=0.6)
        for j, (b, hgt, v) in enumerate(zip(bottoms, heights, vals)):
            txt = f"{v:,}" if j in (0, len(vals) - 1) else f"−{abs(v):,}\n({abs(v) / raw:.1%})"
            ax.text(j, b + hgt + raw * 0.02, txt, ha="center", va="bottom", fontsize=7, color=INK)
        ax.set_xticks(range(len(vals)), [l.replace(" rows", "").replace("Non-TCP attack", "non-TCP\nattack") for l in labels],
                      fontsize=7.5)
        ax.set_ylim(0, raw * 1.22)
        ax.set_title(T[d])
        ax.ticklabel_format(axis="y", style="plain")
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(
            lambda v, _, big=raw > 1e6: f"{v / 1e6:g} M" if big else f"{v / 1e3:g} k"))
        ygrid(ax)
    fig.suptitle("Cleaning steps: rows removed at each step (red) from raw (blue) to clean (green) data",
                 fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P03_cleaning_waterfall", "Cleaning waterfall",
         "Rows removed at every cleaning step. Exact duplicates are the largest group in CIC-IoT-2023 and IoMT; in "
         "DataSense most removed rows are empty time windows with no packets.", section="Data", split=DS)
    rows = []
    for d in DS:
        for s in steps[d]:
            rows.append([T[d], s[0], f"{s[1]:,}", f"{s[2]:,}", f"{s[3]:,}"])
    table(pd.DataFrame(rows, columns=["Dataset", "Step", "Before", "Removed", "After"]), "T01_cleaning_steps",
          "Cleaning steps", "Rows before and after every cleaning step (from the cleaning reports).", section="Data",
          widths=[2.2, 2.4, 1.6, 1.6, 1.6])

    # P04 leakage test and P05 identical vectors (CIC-IoT-2023 cleaning report)
    md = (RESULTS / "reports" / "ciciot2023_cleaning_report.md").read_text(encoding="utf-8")
    leak = re.findall(r"^\| ([^|]+) \| (0\.\d+) \| (0\.\d+) \| (0\.\d+) \|$", md, re.M)
    lk = pd.DataFrame(leak, columns=["features", "acc", "f1", "bin"]).astype({"acc": float, "f1": float, "bin": float})
    fig, ax = plt.subplots(figsize=(7.5, 3.3))
    lab = [l.replace(" (normal feature, for comparison)", "\n(normal feature)") for l in lk["features"]]
    colors = ["#c0392b" if l.strip() in ("IAT", "Number", "Weight") else ("#8c959f" if "+ IAT" in l else "#2f6db5")
              for l in lk["features"]]
    ax.barh(lab[::-1], lk["f1"][::-1], color=colors[::-1], height=0.6)
    for y, v in enumerate(lk["f1"][::-1]):
        ax.text(v + 0.01, y, f"{v:.3f}", va="center", fontsize=8)
    ax.set_xlim(0, 1.05)
    ax.set_xlabel("34-class macro F1 of a decision tree using only these features")
    ax.set_title("Leakage test on CIC-IoT-2023: IAT alone beats all 43 real traffic features")
    ax.xaxis.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    fig.tight_layout()
    save(fig, "P04_leakage_test_ciciot", "Leakage test (CIC-IoT-2023)",
         "A decision tree trained on single columns (300,000-row sample). IAT alone reaches macro F1 0.86 across 34 classes, "
         "more than all 43 genuine features together (0.59), because it encodes when each attack was captured. IAT, Number "
         "and Weight were therefore removed.", width=520, section="Data")

    ident = re.findall(r"^\| ((?:[A-Za-z_-]+ \+ )+[A-Za-z_-]+) \| ([\d,]+) \|$", md, re.M)
    if ident:
        idf = pd.DataFrame(ident, columns=["labels", "vectors"])
        idf["vectors"] = idf["vectors"].str.replace(",", "").astype(int)
        idf = idf[idf["vectors"] >= 100]
        fig, ax = plt.subplots(figsize=(7.5, 2.6))
        ax.barh(idf["labels"][::-1], idf["vectors"][::-1], color="#2f6db5", height=0.6)
        for y, v in enumerate(idf["vectors"][::-1]):
            ax.text(v * 1.01, y, f"{v:,}", va="center", fontsize=8)
        ax.set_xlim(0, idf["vectors"].max() * 1.15)
        ax.set_xlabel("identical feature vectors that carry two or more different labels")
        ax.set_title("CIC-IoT-2023: DDoS and DoS often produce exactly the same feature vector")
        ax.xaxis.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", labelsize=7.5)
        fig.tight_layout()
        save(fig, "P05_identical_vectors_ddos_dos", "Identical vectors across labels",
             "Feature vectors that occur in the data with more than one label. Tens of thousands of DDoS and DoS records "
             "are indistinguishable by their features, which puts a hard ceiling on DDoS/DoS separation for any model.",
             width=520, section="Data")

    # P06 split check: share of every subtype in train / val / test
    rows = []
    for d in DS:
        c = {s: counts[d][s]["subtype"].value_counts() for s in ("train", "val", "test")}
        tot = c["train"].add(c["val"], fill_value=0).add(c["test"], fill_value=0)
        for sub, n in tot.items():
            rows.append([d, sub, n, c["train"].get(sub, 0) / n, c["val"].get(sub, 0) / n, c["test"].get(sub, 0) / n])
    sp = pd.DataFrame(rows, columns=["dataset", "subtype", "n", "train", "val", "test"])
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.2), sharey=True)
    for ax, (s, target, colr) in zip(axes, [("train", .7, "#2f6db5"), ("val", .1, "#e69f00"), ("test", .2, "#009e73")]):
        for j, d in enumerate(DS):
            q = sp[sp["dataset"] == d]
            ax.scatter(q["n"], (q[s] - target) * 100, s=14, color=["#2f6db5", "#e69f00", "#009e73"][j], label=T[d],
                       alpha=0.85, edgecolors="white", linewidths=0.4)
        ax.axhline(0, color=MUTED, lw=1)
        ax.set_xscale("log")
        ax.set_title(f"{s} share − {target:.0%}")
        ax.set_xlabel("subtype size (records, log)")
        ygrid(ax)
    axes[0].set_ylabel("deviation (percentage points)")
    axes[0].legend(fontsize=7.5, loc="lower right")
    fig.suptitle("Every subtype is split 70 / 10 / 20: deviations stay well below one percentage point",
                 fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P06_split_check", "Split check",
         "Deviation of each subtype's train, validation and test share from 70 / 10 / 20, plotted against subtype size. "
         f"Largest deviation for subtypes with at least 100 records: "
         f"{sp.loc[sp['n'] >= 100, ['train', 'val', 'test']].sub([.7, .1, .2]).abs().max().max() * 100:.2f} points; "
         "the few points further out are subtypes with fewer than 100 records, which cannot be split more exactly.",
         section="Data", split=["train", "val", "test"])

    # P07 feature correlation heat map (train sample)
    for i, d in enumerate(DS):
        feats = META[d]["features"]
        smp = pd.read_parquet(sorted((SPLITS / d / "train").glob("*.parquet"))[0], columns=feats)
        smp = smp.sample(min(len(smp), 200_000), random_state=RANDOM_STATE)
        corr = np.log1p(smp.clip(lower=0).astype(np.float64)).corr(method="pearson").fillna(0)
        n = len(feats)
        fig, ax = plt.subplots(figsize=(0.16 * n + 2.5, 0.16 * n + 1.6))
        im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(n), feats, rotation=90, fontsize=5.5)
        ax.set_yticks(range(n), feats, fontsize=5.5)
        fig.colorbar(im, ax=ax, fraction=0.03, label="Pearson r on log(1 + x)")
        ax.set_title(f"{T[d]}: correlation between features (training sample)")
        fig.tight_layout()
        save(fig, f"P07{'abc'[i]}_feature_correlation_{d}", f"Feature correlation – {T[d]}",
             "Correlation of the features after log(1 + x) on a training sample. Dark red / blue blocks are groups of "
             "features that carry similar information (e.g. packet-size statistics).", width=470, section="Data")


# ============================================================================ METHOD
def method_figures():
    print("method figures", flush=True)
    # P08 hierarchy trees
    for i, d in enumerate(DS):
        fams = META[d]["stage3_families"]
        n = sum(len(v) for v in fams.values())
        fig, ax = plt.subplots(figsize=(8.5, max(3, 0.2 * n + 0.8)))
        ax.axis("off")
        ys = np.linspace(1, 0, n)
        k = 0
        ax.text(0.0, 0.5, "attack\n(Stage 1)", ha="center", va="center", fontsize=9, fontweight="bold",
                bbox=dict(boxstyle="round,pad=0.4", fc="#e7f0fd", ec="#2f6db5"))
        for cat, subs in fams.items():
            yy = ys[k:k + len(subs)]
            cy = yy.mean()
            ax.plot([0.07, 0.3], [0.5, cy], color=GRID, lw=1)
            ax.text(0.36, cy, f"{cat} ({len(subs)})", ha="center", va="center", fontsize=8.5, fontweight="bold",
                    bbox=dict(boxstyle="round,pad=0.3", fc="#f6f8fa", ec="#8c959f"))
            for y, s in zip(yy, subs):
                ax.plot([0.42, 0.55], [cy, y], color=GRID, lw=0.8)
                ax.text(0.56, y, pretty(s), va="center", fontsize=7, color=INK)
            k += len(subs)
        ax.text(0.36, 1.06, "Stage 2: category", ha="center", fontsize=8.5, color=MUTED)
        ax.text(0.56, 1.06, "Stage 3: subtype (one model per category)", fontsize=8.5, color=MUTED)
        ax.set_xlim(-0.08, 1.0)
        ax.set_ylim(-0.04, 1.1)
        ax.set_title(f"{T[d]}: class hierarchy used by the pipeline", loc="left")
        save(fig, f"P08{'abc'[i]}_hierarchy_{d}", f"Class hierarchy – {T[d]}",
             f"Category and subtype hierarchy of {T[d]}. Stage 2 picks the category; the Stage 3 model of that category "
             "picks the subtype.", width=500, section="Method")

    # P09 CNN architecture
    n_feat = len(META["ciciot2023"]["features"])
    layers = [("Input", f"1 × F\n(F = {n_feat} / 71 / 64)"), ("Conv1D 32\nkernel 3\nBN + ReLU", "32 × F"),
              ("Conv1D 64\nkernel 3\nBN + ReLU", "64 × F"), ("MaxPool 2", "64 × F/2"),
              ("Conv1D 64\nkernel 3\nBN + ReLU", "64 × F/2"),
              ("Adaptive\nMaxPool 8", "64 × 8"), ("Flatten +\nDropout 0.3", "512"), ("Dense 128\nReLU", "128"),
              ("Dense C\nsoftmax", "C classes")]
    fig, ax = plt.subplots(figsize=(13, 2.6))
    ax.axis("off")
    w, gap = 1.25, 0.3
    for j, (name, shape) in enumerate(layers):
        x = j * (w + gap)
        fc = "#e7f0fd" if "Conv" in name else ("#eaf5ea" if "Dense" in name else "#f6f8fa")
        ax.add_patch(FancyBboxPatch((x, 0.35), w, 1.0, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec="#8c959f"))
        ax.text(x + w / 2, 0.85, name, ha="center", va="center", fontsize=7.3, fontweight="bold")
        ax.text(x + w / 2, 0.12, shape, ha="center", va="center", fontsize=7.5, color=MUTED)
        if j < len(layers) - 1:
            ax.annotate("", xy=(x + w + gap - 0.03, 0.85), xytext=(x + w + 0.03, 0.85),
                        arrowprops=dict(arrowstyle="-|>", color="#8c959f", lw=1.1))
    ax.set_xlim(-0.1, len(layers) * (w + gap))
    ax.set_ylim(-0.1, 1.5)
    ax.set_title("1D-CNN architecture (output shape under each block; F = number of features, C = number of classes)",
                 loc="left")
    save(fig, "P09_cnn_architecture", "1D-CNN architecture",
         "The feature vector is treated as a one-channel 1-D signal. Three convolution blocks learn local patterns between "
         "neighbouring features; adaptive max pooling makes the head independent of the number of features. Trained with "
         "class-weighted cross-entropy, Adam (1e-3), batch 1,024, up to 20 epochs, early stopping on validation loss.",
         width=620, section="Method")

    # T02 chosen settings per stage
    rows = []
    for d in DS:
        for k in MS:
            info = M[(k, d)]["info"]
            for tag, v in info.items():
                if not isinstance(v, dict) or "train_rows" not in v:
                    continue
                det = (f"{v['trees']} trees" if k == "xgboost" else f"k = {v['k']}" if k == "knn"
                       else f"epoch {v['best_epoch']} of {v['epochs_run']}")
                rows.append([T[d], MN[k], tag.replace("stage3_", "S3 ").replace("stage", "Stage ").replace("single_stage", "single"),
                             f"{v['train_rows']:,}", v["classes"], det, f"{v['train_seconds']:.0f}"])
    table(pd.DataFrame(rows, columns=["Dataset", "Model", "Model part", "Train rows", "Classes", "Chosen setting", "Seconds"]),
          "T02_model_settings_per_stage", "Chosen settings per model part",
          "Training rows, number of classes, the setting selected on the validation split and training time for every "
          "trained model part (Stage 1, Stage 2, each Stage 3 family, single-stage).", section="Method", show=False)

    # P10 KNN k selection
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.2), sharey=True)
    for ax, d in zip(axes, DS):
        info = M[("knn", d)]["info"]
        for tag, v in info.items():
            if isinstance(v, dict) and "val_macro_f1_by_k" in v:
                ks = [int(x) for x in v["val_macro_f1_by_k"]]
                f1s = list(v["val_macro_f1_by_k"].values())
                main = tag in ("stage1", "stage2", "single_stage")
                ax.plot(ks, f1s, marker="o", ms=4 if main else 2.5, lw=2 if main else 0.8,
                        color={"stage1": "#2f6db5", "stage2": "#e69f00", "single_stage": "#57606a"}.get(tag, GRID),
                        label={"stage1": "Stage 1", "stage2": "Stage 2", "single_stage": "single-stage"}.get(tag))
        ax.set_xticks([1, 3, 5, 9])
        ax.set_title(T[d])
        ax.set_xlabel("k")
        ygrid(ax)
    axes[0].set_ylabel("validation macro F1")
    axes[0].legend(fontsize=7.5, loc="lower left")
    fig.suptitle("KNN: choice of k on the validation split (thin grey lines = Stage 3 family models)",
                 fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P10_knn_k_selection", "KNN k selection",
         "Validation macro F1 for k ∈ {1, 3, 5, 9} for every KNN model part. The curves are flat: the choice of k changes "
         "the score by only a few points, so KNN's weaker results are not a tuning issue.", section="Method", split=DS)


# ============================================================================ RESULTS (scores, errors)
def stage1_probabilities():
    """Stage 1 attack probabilities on the full test split for XGBoost and 1D-CNN."""
    out = {}
    for d in DS:
        feats = META[d]["features"]
        test = split_cols(d, "test", feats + ["is_attack"])
        y = test["is_attack"].to_numpy()
        X = test[feats].to_numpy(np.float32)
        clf = xgb.XGBClassifier()
        clf.load_model(MODELS / "xgboost" / d / "stage1.json")
        p_x = clf.predict_proba(X)[:, META[d]["classes"]["stage1"].index("1")]
        sc = joblib.load(SPLITS / d / "scaler.joblib")["scaler"]
        Xs = sc.transform(np.log1p(np.clip(X.astype(np.float64), 0, None))).astype(np.float32)
        net = tm.Net(2).to(tm.DEVICE)
        net.load_state_dict(torch.load(MODELS / "cnn" / d / "stage1.pt", map_location=tm.DEVICE))
        net.eval()
        with torch.no_grad():
            p_c = np.concatenate([torch.softmax(net(torch.tensor(Xs[i:i + 65536], device=tm.DEVICE)), 1)[:, 1].cpu().numpy()
                                  for i in range(0, len(Xs), 65536)])
        # sanity: these probabilities must reproduce the stored false-alarm rates
        for k, p in (("xgboost", p_x), ("cnn", p_c)):
            far = ((p >= 0.5) & (y == 0)).sum() / (y == 0).sum()
            ref = M[(k, d)]["stages"]["1"]["false_alarm_rate"]
            if abs(far - ref) > 1e-6:
                sys.exit(f"CONSISTENCY CHECK FAILED: {k} {d} false-alarm rate {far:.6f} != stored {ref:.6f}")
        out[d] = (y, p_x, p_c)
        print(f"  stage-1 probabilities {d}: {len(y):,} rows, match stored metrics", flush=True)
    return out


def result_figures(P):
    print("result figures", flush=True)
    # P11 ROC curves (log FPR axis), KNN as an operating point
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.6), sharey=True)
    for ax, d in zip(axes, DS):
        y, p_x, p_c = P[d]
        for k, p in (("xgboost", p_x), ("cnn", p_c)):
            fpr, tpr, _ = roc_curve(y, p)
            auc = M[(k, d)]["stages"]["1"]["roc_auc"]
            ax.plot(np.clip(fpr, 1e-5, 1), tpr, color=COL[k], lw=2, label=f"{MN[k]} (AUC {auc:.4f})")
        s1 = M[("knn", d)]["stages"]["1"]
        ax.plot(max(s1["false_alarm_rate"], 1e-5), 1 - s1["missed_attack_rate"], marker="D", ms=8, color=COL["knn"],
                ls="none", label=f"KNN operating point (AUC {s1['roc_auc']:.4f})")
        for k in ("xgboost", "cnn"):
            s = M[(k, d)]["stages"]["1"]
            ax.plot(max(s["false_alarm_rate"], 1e-5), 1 - s["missed_attack_rate"], marker="o", ms=7, color=COL[k],
                    mec="white", mew=1.5, ls="none")
        ax.set_xscale("log")
        ax.set_xlim(1e-5, 1)
        ax.set_ylim(0.8, 1.002)
        ax.set_title(T[d])
        ax.set_xlabel("false-alarm rate (log scale)")
        ygrid(ax)
        ax.legend(fontsize=7, loc="lower right")
    axes[0].set_ylabel("detection rate (recall on attacks)")
    fig.suptitle("Stage 1 ROC curves; dots = operating point at threshold 0.5", fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P11_roc_stage1", "ROC curves (Stage 1)",
         "ROC curves of the Stage 1 models on the full test split, with the false-alarm axis on a log scale so the "
         "low-alarm region is visible. Dots mark the operating point at the default threshold 0.5. KNN outputs neighbour "
         "votes (k = 1 on some sets), so it is shown as a single point.", split=DS)

    # P12 threshold trade-off for XGBoost
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.3), sharey=True)
    th = np.linspace(0.01, 0.99, 99)
    for ax, d in zip(axes, DS):
        y, p_x, _ = P[d]
        ben, att = p_x[y == 0], p_x[y == 1]
        far = [(ben >= t).mean() * 100 for t in th]
        mis = [(att < t).mean() * 100 for t in th]
        ax.plot(th, far, color="#c0392b", lw=2, label="false alarms (% of benign)")
        ax.plot(th, mis, color="#2f6db5", lw=2, label="missed attacks (% of attacks)")
        ax.axvline(0.5, color=MUTED, lw=1, ls="--")
        ax.set_yscale("log")
        ax.set_title(T[d])
        ax.set_xlabel("decision threshold on P(attack)")
        ygrid(ax)
    axes[0].set_ylabel("rate (%, log scale)")
    axes[0].legend(fontsize=7.5, loc="upper center")
    fig.suptitle("XGBoost Stage 1: moving the threshold trades false alarms for missed attacks (dashed = 0.5 used)",
                 fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P12_threshold_tradeoff", "Threshold trade-off",
         "False-alarm and missed-attack rates of the XGBoost Stage 1 model for every decision threshold. A network operator "
         "can move the threshold to the balance they need without retraining; the report uses 0.5.", split=DS)

    # P13 Stage 2 confusion matrices of all models
    for i, d in enumerate(DS):
        fig, axes = plt.subplots(1, 3, figsize=(12.5, 4.0))
        for ax, k in zip(axes, MS):
            s2 = M[(k, d)]["stages"]["2"]
            cm = np.array(s2["confusion"], float)
            cmn = cm / cm.sum(1, keepdims=True)
            ax.imshow(cmn, cmap=SEQ, vmin=0, vmax=1)
            n = len(s2["classes"])
            for a in range(n):
                for b in range(n):
                    ax.text(b, a, f"{cmn[a, b]:.2f}", ha="center", va="center", fontsize=6.5 if n > 4 else 8,
                            color="white" if cmn[a, b] > 0.6 else INK)
            ax.set_xticks(range(n), s2["classes"], rotation=45, ha="right", fontsize=7)
            ax.set_yticks(range(n), s2["classes"], fontsize=7)
            ax.set_title(f"{MN[k]} (macro F1 {s2['macro_f1']:.3f})")
            ax.set_xlabel("predicted")
        axes[0].set_ylabel("true category")
        fig.suptitle(f"{T[d]} – Stage 2 confusion matrices, rows normalised (share of each true category)",
                     fontweight="bold", fontsize=10.5)
        fig.tight_layout()
        save(fig, f"P13{'abc'[i]}_confusion_stage2_all_models_{d}", f"Stage 2 confusion, all models – {T[d]}",
             "Row-normalised Stage 2 confusion matrices for the three models. The same off-diagonal cells light up for every "
             "model, so the difficult pairs come from the data rather than from one model.", split=MS)

    # P14 chained category confusion including benign (XGBoost)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), gridspec_kw={"width_ratios": [8, 4, 8]})
    for ax, d in zip(axes, DS):
        c = M[("xgboost", d)]["chained"]
        cm = np.array(c["category_confusion"], float)
        cmn = cm / cm.sum(1, keepdims=True)
        labels = c["category_classes"]
        ax.imshow(cmn, cmap=SEQ, vmin=0, vmax=1)
        for a in range(len(labels)):
            for b in range(len(labels)):
                ax.text(b, a, f"{cmn[a, b]:.2f}" if cmn[a, b] >= 0.005 else "·", ha="center", va="center", fontsize=6.5,
                        color="white" if cmn[a, b] > 0.6 else INK)
        ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right", fontsize=7)
        ax.set_yticks(range(len(labels)), labels, fontsize=7)
        ax.set_title(T[d])
    fig.suptitle("End-to-end (chained) category confusion of XGBoost, benign included; · = below 0.005",
                 fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P14_chained_confusion_xgboost", "Chained confusion (XGBoost)",
         "Confusion of the full pipeline at category level, benign included. The benign row shows false alarms, the benign "
         "column shows attacks that Stage 1 let through. On CIC-IoT-2023 Stage 1 passes most brute-force and web records and "
         "about 40% of reconnaissance and spoofing records as benign: these small categories are under-represented in the "
         "attack class of the Stage 1 training set, so the overall missed-attack rate (1.35%), which is dominated by millions "
         "of flood records, hides a real weakness on rare attack types.", split=DS)

    # P15 radar chart per dataset
    axes_lab = ["Stage 1 F1", "Stage 2 F1", "Stage 3 F1", "chained\nsubtype F1", "1 − false\nalarm rate", "1 − missed\nattack rate"]
    fig, axs = plt.subplots(1, 3, figsize=(13, 4.3), subplot_kw={"polar": True})
    ang = np.linspace(0, 2 * np.pi, len(axes_lab), endpoint=False).tolist()
    for ax, d in zip(axs, DS):
        for k in MS:
            r = M[(k, d)]
            v = [r["stages"]["1"]["macro_f1"], r["stages"]["2"]["macro_f1"], r["stages"]["3"]["macro_f1"],
                 r["chained"]["subtype_macro_f1"], 1 - r["chained"]["false_alarm_rate"], 1 - r["chained"]["missed_attack_rate"]]
            ax.plot(ang + ang[:1], v + v[:1], color=COL[k], lw=2, label=MN[k])
            ax.fill(ang + ang[:1], v + v[:1], color=COL[k], alpha=0.06)
        ax.set_xticks(ang, axes_lab, fontsize=7.5)
        ax.set_ylim(0.5, 1.0)
        ax.set_yticks([0.6, 0.8, 1.0], ["0.6", "0.8", "1.0"], fontsize=6.5, color=MUTED)
        ax.set_title(T[d], pad=14)
    axs[0].legend(fontsize=7.5, loc="lower left", bbox_to_anchor=(-0.25, -0.15))
    fig.suptitle("Model profiles (outer = better; radial axis starts at 0.5)", fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P15_radar_models", "Model profiles (radar)",
         "Six scores per model on one chart. XGBoost encloses the largest area on every dataset; the CNN is close on "
         "detection but weaker on subtype classification; KNN is weakest. The radial axis starts at 0.5.", split=DS)

    # P16 run time vs score
    fig, ax = plt.subplots(figsize=(7, 3.6))
    marks = {"ciciot2023": "o", "iomt2024": "s", "datasense2025": "^"}
    for d in DS:
        for k in MS:
            r = M[(k, d)]
            ax.scatter(r["info"]["total_minutes"], r["chained"]["subtype_macro_f1"], s=70, color=COL[k], marker=marks[d],
                       edgecolors="white", linewidths=1, zorder=3)
    ax.set_xscale("log")
    ax.set_xlabel("total run time for all stages incl. evaluation (minutes, log)")
    ax.set_ylabel("chained subtype macro F1")
    ygrid(ax)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], color=COL[k], marker="o", ls="none", label=MN[k]) for k in MS] + \
        [Line2D([], [], color=MUTED, marker=marks[d], ls="none", label=T[d]) for d in DS]
    ax.legend(handles=h, fontsize=7.5, loc="lower right", ncol=2)
    ax.set_title("Cost and quality: time grows with data size, XGBoost stays on top")
    fig.tight_layout()
    save(fig, "P16_runtime_vs_score", "Run time versus score",
         "Total run time (training of all stages and evaluation on the full test split, GPU) against the end-to-end "
         "subtype score. Colour = model, marker = dataset.", width=480)

    # P17 error decomposition along the chain + T03
    rows, fig = [], None
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.5), sharey=True)
    parts = ["correct", "missed by Stage 1", "wrong category (Stage 2)", "wrong subtype (Stage 3)"]
    pcol = ["#009e73", "#c0392b", "#e69f00", "#8c959f"]
    for ax, d in zip(axes, DS):
        for j, k in enumerate(MS):
            pr = pd.read_parquet(RESULTS / "predictions" / k / f"{d}.parquet")
            a = pr[pr["is_attack"] == 1]
            miss = (a["chain_category"] == "benign").mean()
            wcat = ((a["chain_category"] != "benign") & (a["chain_category"] != a["category"])).mean()
            wsub = ((a["chain_category"] == a["category"]) & (a["chain_subtype"] != a["subtype"])).mean()
            ok = (a["chain_subtype"] == a["subtype"]).mean()
            vals = [ok, miss, wcat, wsub]
            left = 0
            for v, c in zip(vals, pcol):
                ax.barh(j, v * 100, left=left, color=c, height=0.6, edgecolor="white", linewidth=1)
                if v >= 0.04:
                    ax.text(left + v * 50, j, f"{v:.0%}", ha="center", va="center", fontsize=7.5,
                            color="white" if c != "#8c959f" else INK)
                left += v * 100
            rows.append([T[d], MN[k], f"{ok:.2%}", f"{miss:.2%}", f"{wcat:.2%}", f"{wsub:.2%}"])
        ax.set_yticks(range(3), [MN[k] for k in MS])
        ax.set_xlim(0, 100)
        ax.set_title(T[d])
        ax.set_xlabel("% of attack test records")
        ax.invert_yaxis()
    fig.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in pcol], parts, ncol=4, fontsize=8, loc="lower center",
               bbox_to_anchor=(0.5, -0.06))
    fig.suptitle("Where do end-to-end errors on attack records come from?", fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P17_error_decomposition", "Error decomposition along the chain",
         "Every attack test record ends in exactly one bucket: correct subtype, missed by Stage 1, wrong category in "
         "Stage 2, or right category but wrong subtype in Stage 3. On CIC-IoT-2023 most errors arise in Stage 2 "
         "(mainly DDoS/DoS); on IoMT and DataSense in Stage 3 (similar scan types).", split=DS)
    table(pd.DataFrame(rows, columns=["Dataset", "Model", "Correct", "Missed by Stage 1", "Wrong category", "Wrong subtype"]),
          "T03_error_decomposition", "Error decomposition (attack records)",
          "Share of attack test records in each outcome of the chained pipeline.", widths=[2.2, 1.2, 1.3, 1.6, 1.6, 1.6])

    # P18 most confused subtype pairs (XGBoost, chained) + T04
    rows = []
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 3.6))
    for ax, d in zip(axes, DS):
        pr = pd.read_parquet(RESULTS / "predictions" / "xgboost" / f"{d}.parquet")
        wrong = pr[pr["chain_subtype"] != pr["subtype"]]
        n_true = pr["subtype"].value_counts()
        pairs = wrong.groupby(["subtype", "chain_subtype"]).size().sort_values(ascending=False).head(8)
        lab = [f"{pretty(a)} → {pretty(b)}" for a, b in pairs.index]
        share = [v / n_true[a] * 100 for (a, b), v in pairs.items()]
        ax.barh(lab[::-1], list(pairs.values)[::-1], color="#2f6db5", height=0.6)
        for y, (v, s) in enumerate(zip(list(pairs.values)[::-1], share[::-1])):
            ax.text(v * 1.02, y, f"{v:,} ({s:.0f}%)", va="center", fontsize=6.8)
        ax.set_xlim(0, pairs.max() * 1.45)
        ax.tick_params(axis="y", labelsize=6.8)
        ax.set_title(T[d])
        ax.set_xlabel("test records")
        for (a, b), v in pairs.items():
            rows.append([T[d], pretty(a), pretty(b), f"{v:,}", f"{v / n_true[a]:.1%}"])
    fig.suptitle("Most frequent end-to-end mistakes of XGBoost (true → predicted; % of that true subtype)",
                 fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P18_top_confusions", "Most confused subtype pairs",
         "The eight most frequent true → predicted mistakes of the XGBoost pipeline per dataset. DDoS ↔ DoS variants of "
         "the same flood dominate CIC-IoT-2023; benign ↔ attack and scan types dominate the others.", split=DS)
    table(pd.DataFrame(rows, columns=["Dataset", "True subtype", "Predicted as", "Records", "Share of true subtype"]),
          "T04_top_confusions", "Most confused subtype pairs (XGBoost)", "True → predicted pairs with the most records.",
          widths=[2.2, 2.6, 2.6, 1.2, 1.4])

    # P19 F1 versus class size (Stage 3)
    fig, axes = plt.subplots(1, 3, figsize=(12.5, 3.4), sharey=True)
    for ax, d in zip(axes, DS):
        for k in MS:
            pc = M[(k, d)]["stages"]["3"]["per_class"]
            ax.scatter([v["support"] for v in pc.values()], [v["f1"] for v in pc.values()], s=18, color=COL[k],
                       label=MN[k], alpha=0.85, edgecolors="white", linewidths=0.4)
        ax.set_xscale("log")
        ax.set_title(T[d])
        ax.set_xlabel("test records of the subtype (log)")
        ygrid(ax)
    axes[0].set_ylabel("Stage 3 F1")
    axes[0].legend(fontsize=7.5, loc="lower right")
    fig.suptitle("Small subtypes are harder, but size is not the whole story (scan types are hard at any size)",
                 fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P19_f1_vs_class_size", "F1 versus subtype size",
         "Stage 3 F1 of every subtype against its number of test records. Small subtypes tend to score lower, but some "
         "large reconnaissance subtypes are also hard because their traffic looks alike.", split=DS)

    # P20 per-family Stage 3 macro F1
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.3), sharey=True, gridspec_kw={"width_ratios": [6, 3, 7]})
    for ax, d in zip(axes, DS):
        fams = {c: s for c, s in META[d]["stage3_families"].items() if len(s) > 1}
        x = np.arange(len(fams))
        for j, k in enumerate(MS):
            pc = M[(k, d)]["stages"]["3"]["per_class"]
            v = [np.mean([pc[s]["f1"] for s in subs]) for subs in fams.values()]
            ax.bar(x + (j - 1) * 0.26, v, 0.24, color=COL[k], label=MN[k])
        ax.set_xticks(x, list(fams), fontsize=8)
        ax.set_title(T[d])
        ax.set_ylim(0, 1.05)
        ygrid(ax)
    axes[0].set_ylabel("macro F1 inside the family")
    axes[0].legend(fontsize=7.5, loc="lower left")
    fig.suptitle("Stage 3 per family: floods are easy, reconnaissance and web families are hard",
                 fontweight="bold", fontsize=10.5)
    fig.tight_layout()
    save(fig, "P20_stage3_per_family", "Stage 3 per family",
         "Macro F1 of each Stage 3 family model (families with one subtype need no model and are left out), given the "
         "correct category.", split=DS)

    # P21 multi-stage vs single-stage per subtype (XGBoost)
    for i, d in enumerate(DS):
        pr = pd.read_parquet(RESULTS / "predictions" / "xgboost" / f"{d}.parquet")
        labels = sorted(pr["subtype"].unique())
        f_multi = f1_score(pr["subtype"], pr["chain_subtype"], labels=labels, average=None, zero_division=0)
        f_single = f1_score(pr["subtype"], pr["single_subtype"], labels=labels, average=None, zero_division=0)
        delta = pd.Series(f_multi - f_single, index=labels).sort_values()
        fig, ax = plt.subplots(figsize=(7.5, max(3, 0.17 * len(labels) + 1)))
        ax.barh([pretty(s) for s in delta.index], delta.values,
                color=["#2f6db5" if v >= 0 else "#c0392b" for v in delta.values], height=0.7)
        ax.axvline(0, color=MUTED, lw=1)
        ax.tick_params(axis="y", labelsize=7)
        ax.xaxis.grid(True, color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.set_xlabel("F1 multi-stage − F1 single-stage (XGBoost)")
        ax.set_title(f"{T[d]}: which classes gain (blue) or lose (red) from the multi-stage design")
        fig.tight_layout()
        save(fig, f"P21{'abc'[i]}_multi_vs_single_per_class_{d}", f"Multi vs single per class – {T[d]}",
             "Difference in F1 between the chained multi-stage pipeline and the single-stage model for every class, "
             "XGBoost, same test rows. Blue bars: classes that the multi-stage design classifies better.", width=470)

    # T05 per-class appendix tables (all models, Stage 3 + chained)
    for d in DS:
        rows = []
        pcs = {k: M[(k, d)]["stages"]["3"]["per_class"] for k in MS}
        ch = {k: M[(k, d)]["chained"]["subtype_per_class"] for k in MS}
        for s in sorted(pcs["xgboost"]):
            x = pcs["xgboost"][s]
            rows.append([pretty(s), f"{x['support']:,}", f"{x['precision']:.3f}", f"{x['recall']:.3f}", f"{x['f1']:.3f}",
                         f"{pcs['knn'][s]['f1']:.3f}", f"{pcs['cnn'][s]['f1']:.3f}",
                         f"{ch['xgboost'].get(s, {}).get('f1', float('nan')):.3f}"])
        table(pd.DataFrame(rows, columns=["Subtype", "Test rows", "XGB P", "XGB R", "XGB F1", "KNN F1", "CNN F1",
                                          "XGB chained F1"]),
              f"T05_per_class_{d}", f"Per-subtype scores – {T[d]}",
              "Stage 3 precision (P), recall (R) and F1 for every subtype given the correct category, for the three models, "
              "and the end-to-end (chained) F1 of XGBoost.", section="Appendix",
              widths=[3.2, 1.3, 1, 1, 1, 1, 1, 1.4])


# ============================================================================ EXPLAINABILITY
def xai_figures():
    print("explainability figures", flush=True)
    for i, d in enumerate(DS):
        meta = META[d]
        feats = meta["features"]
        test = split_cols(d, "test", feats + ["is_attack", "category", "subtype"])
        att = test[test["is_attack"] == 1]
        smp = pd.concat([g.sample(min(len(g), 300), random_state=RANDOM_STATE) for _, g in att.groupby("category")])
        b = xgb.Booster()
        b.load_model(MODELS / "xgboost" / d / "stage2.json")
        rng = (0, int(b.attr("best_iteration")) + 1)
        sv = b.predict(xgb.DMatrix(smp[feats]), pred_contribs=True, iteration_range=rng)[..., :-1]   # rows, classes, feats
        cls2 = meta["classes"]["stage2"]
        # P22 mean |SHAP| per category (own class output, rows of that category)
        mat = pd.DataFrame({c: np.abs(sv[(smp["category"] == c).to_numpy(), j, :]).mean(0) for j, c in enumerate(cls2)},
                           index=feats)
        top = mat.sum(1).sort_values(ascending=False).index[:12]
        m = mat.loc[top]
        m = m / m.max(0)
        fig, ax = plt.subplots(figsize=(0.75 * len(cls2) + 3.5, 4.6))
        im = ax.imshow(m.values, cmap=SEQ, vmin=0, vmax=1, aspect="auto")
        ax.set_xticks(range(len(cls2)), cls2, rotation=30, ha="right")
        ax.set_yticks(range(len(top)), top, fontsize=7.5)
        for a in range(len(top)):
            for c in range(len(cls2)):
                ax.text(c, a, f"{m.values[a, c]:.2f}", ha="center", va="center", fontsize=6.5,
                        color="white" if m.values[a, c] > 0.6 else INK)
        fig.colorbar(im, ax=ax, fraction=0.04, label="importance (1 = most important for that category)")
        ax.set_title(f"{T[d]} – Stage 2: which features identify each category (mean |SHAP|)")
        fig.tight_layout()
        save(fig, f"P22{'abc'[i]}_shap_per_category_{d}", f"SHAP per category – {T[d]}",
             "Mean absolute SHAP value of the twelve most important features for each attack category (XGBoost Stage 2, "
             "up to 300 test records per category), scaled so that 1 is the most important feature of that category. "
             "Different categories rely on different features.", width=470, section="Explainability")

        # P23 dependence plots for the top 3 Stage 1 features
        b1 = xgb.Booster()
        b1.load_model(MODELS / "xgboost" / d / "stage1.json")
        r1 = (0, int(b1.attr("best_iteration")) + 1)
        s1 = pd.concat([g.sample(min(len(g), 1500), random_state=RANDOM_STATE) for _, g in test.groupby("is_attack")])
        v1 = b1.predict(xgb.DMatrix(s1[feats]), pred_contribs=True, iteration_range=r1)[:, :-1]
        top3 = np.argsort(-np.abs(v1).mean(0))[:3]
        fig, axes = plt.subplots(1, 3, figsize=(12, 3.2))
        for ax, f in zip(axes, top3):
            xv = s1[feats[f]].to_numpy(float)
            ax.scatter(xv, v1[:, f], s=6, c=np.where(s1["is_attack"] == 1, "#c0392b", "#2f6db5"), alpha=0.5, linewidths=0)
            ax.axhline(0, color=MUTED, lw=0.8)
            if np.nanmin(xv) >= 0 and np.nanmax(xv) > 100 * (np.nanmedian(xv) + 1e-9):
                ax.set_xscale("symlog", linthresh=1)
                ax.set_xlim(left=-0.3)
            ax.set_xlabel(feats[f])
            ygrid(ax)
        axes[0].set_ylabel("SHAP value (+ = towards attack)")
        from matplotlib.lines import Line2D
        axes[2].legend(handles=[Line2D([], [], color="#2f6db5", marker="o", ls="none", label="benign record"),
                                Line2D([], [], color="#c0392b", marker="o", ls="none", label="attack record")],
                       fontsize=7.5, loc="best")
        fig.suptitle(f"{T[d]} – Stage 1 dependence plots: how the value of each top feature moves the decision",
                     fontweight="bold", fontsize=10.5)
        fig.tight_layout()
        save(fig, f"P23{'abc'[i]}_shap_dependence_{d}", f"SHAP dependence – {T[d]}",
             "For the three most important Stage 1 features: feature value (x) against its SHAP contribution (y) for "
             "1,500 benign and 1,500 attack test records. The shape shows the threshold-like rules the model learned.",
             section="Explainability", split=["f1", "f2", "f3"])

    # P24 a misclassified DDoS record explained (CIC-IoT-2023, Stage 2)
    d = "ciciot2023"
    meta = META[d]
    feats, cls2 = meta["features"], meta["classes"]["stage2"]
    test = split_cols(d, "test", feats + ["is_attack", "category", "subtype"])
    cand = test[test["subtype"] == "ddos-udp_flood"].sample(20_000, random_state=RANDOM_STATE)
    clf = xgb.XGBClassifier()
    clf.load_model(MODELS / "xgboost" / d / "stage2.json")
    pred = np.asarray(cls2)[clf.predict_proba(cand[feats]).argmax(1)]
    wrong = cand[pred == "dos"]
    right = cand[pred == "ddos"]
    if len(wrong) and len(right):
        b = clf.get_booster()
        rng = (0, int(b.attr("best_iteration")) + 1)
        jd, js = cls2.index("ddos"), cls2.index("dos")
        fig, axes = plt.subplots(1, 2, figsize=(12, 3.8))
        for ax, (row, ttl) in zip(axes, [(right.iloc[[0]], "correct: DDoS-UDP flood → DDoS"),
                                         (wrong.iloc[[0]], "mistake: DDoS-UDP flood → DoS")]):
            c = b.predict(xgb.DMatrix(row[feats]), pred_contribs=True, iteration_range=rng)[0, :, :-1]
            diff = pd.Series(c[jd] - c[js], index=feats)          # >0 favours DDoS over DoS
            top = diff.reindex(diff.abs().sort_values(ascending=False).index[:8])[::-1]
            ax.barh([f"{f} = {row[f].iloc[0]:.3g}" for f in top.index], top.values,
                    color=["#2f6db5" if v > 0 else "#c0392b" for v in top.values], height=0.6)
            ax.axvline(0, color=MUTED, lw=1)
            ax.tick_params(axis="y", labelsize=7.5)
            ax.set_xlabel("SHAP(DDoS) − SHAP(DoS)   (blue → DDoS, red → DoS)")
            ax.set_title(ttl)
        fig.suptitle("CIC-IoT-2023: why one UDP flood is called DDoS and a similar one DoS (XGBoost Stage 2)",
                     fontweight="bold", fontsize=10.5)
        fig.tight_layout()
        save(fig, "P24_misclassified_explained", "A mistake explained",
             f"Two DDoS-UDP flood test records: one classified correctly, one taken for DoS ({len(wrong) / len(cand):.0%} of "
             "20,000 sampled DDoS-UDP records). Bars show which features pushed the model towards DDoS (blue) or DoS (red). "
             "The mistaken record has a much shorter flow duration (0.02 instead of 0.52), which the model associates with "
             "single-source DoS traffic; all other packet statistics are identical, which is why DDoS and DoS overlap.",
             section="Explainability")

    # Existing SHAP figures of all datasets
    for d in DS:
        for nm, ttl, cap in ((f"{d}_stage1_beeswarm.png", "SHAP beeswarm, Stage 1",
                              "Each dot is a test record; right = pushes towards attack; colour = feature value."),
                             (f"{d}_stage2_importance.png", "SHAP importance, Stage 2",
                              "Mean |SHAP| over all categories for the Stage 2 model."),
                             (f"{d}_local.png", "Local SHAP explanation",
                              "One correctly classified alarm of the largest Stage 3 family explained.")):
            p = FIGURES / "shap" / nm
            if p.exists():
                CATALOG.append(("fig", "Explainability", p, f"{ttl} – {T[d]}", cap, 430))


# ============================================================================ CATALOG
def build_catalog():
    blocks = []
    a = blocks.append
    a({"type": "p", "text": "This portfolio collects every figure and table produced from the experiments, so the authors can "
       "choose what goes into the interim report, the thesis and the paper. Figures are in results/figures/portfolio/, "
       "tables as CSV in results/tables/. Numbers (P## / T##) match the file names. All values come from the saved "
       "results; nothing was retrained."})
    sections = ["Data", "Method", "Results", "Explainability", "Appendix"]
    n = 0
    for sec in sections:
        items = [c for c in CATALOG if c[1] == sec]
        if not items:
            continue
        a({"type": "pagebreak"})
        a({"type": "h1", "text": sec})
        for kind, _, obj, title, cap, extra in items:
            n += 1
            if kind == "fig":
                name = Path(obj).stem.split("_")[0] if Path(obj).parent.name == "portfolio" else Path(obj).name
                a({"type": "h3", "text": f"{title}  [{name}]"})
                a(rr.image(obj, extra))
                a({"type": "caption", "text": cap})
            else:
                a({"type": "h3", "text": title})
                a({"type": "p", "text": cap})
                df = obj
                a({"type": "table", "size": 16, "header": list(df.columns), "rows": df.astype(str).values.tolist(),
                   "widths": extra or [1] * len(df.columns)})
    spec = {"title": "Figure and Table Portfolio", "subtitle": [
        "Explainable Multi-Stage Intrusion Detection · Salih Dinçkan, Faruk Esendemir, Elinur Çekiç",
        "Supervisor: Dr. Ali KARAH BASH · Hasan Kalyoncu University"], "blocks": blocks}
    sp = RESULTS / "portfolio_spec.json"
    sp.write_text(json.dumps(spec, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    docx, pdf = ROOT / "docs" / "Figure_Portfolio.docx", ROOT / "docs" / "Figure_Portfolio.pdf"
    subprocess.run(["node", str(rr.DOC_JS), str(sp), str(docx)], check=True, cwd=rr.DOC_JS.parent)
    rr.to_pdf(docx, pdf)
    print("written", pdf, f"({n} items)")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[1:])
    if not only or "data" in only:
        data_figures()
    if not only or "method" in only:
        method_figures()
    if not only or "results" in only:
        result_figures(stage1_probabilities())
    if not only or "xai" in only:
        xai_figures()
    if not only or "catalog" in only:
        build_catalog()
