"""
Revision step 5: the new results report (a separate file; the main report and the first results report stay as they are).

Run: python src/19_revision_report.py
Needs the outputs of 14-18 in results/revision/. Every number in the tables and almost every number in the text is read
from these files.
Output: results/revision/figures/*.png, docs/Revision_Results_Report.docx and .pdf
"""
import collections
import importlib
import json
import subprocess
from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from config import RESULTS, ROOT

old = importlib.import_module("08_results_report")
exp = importlib.import_module("16_revision_experiments")
REV, FIG, DOCS = RESULTS / "revision", RESULTS / "revision" / "figures", ROOT / "docs"
DATASETS = ["ciciot2023", "iomt2024", "datasense2025"]
T = {"ciciot2023": "CIC-IoT-2023", "iomt2024": "IoMT CIC-BCCC 2024", "datasense2025": "DataSense CIC-IIoT 2025"}
SHORT = {"ciciot2023": "CIC-IoT-2023", "iomt2024": "IoMT", "datasense2025": "DataSense"}
CONFIGS = [("ciciot2023", "random"), ("iomt2024", "random"), ("iomt2024", "time"),
           ("datasense2025", "random"), ("datasense2025", "time"), ("datasense2025", "device")]
NAME = {"flat_class": "Single-stage, equal class weights", "flat_hier": "Single-stage, hierarchical weights",
        "flat_cnn": "Single-stage 1D-CNN", "hard_class": "Multi-stage, equal class weights",
        "hard_hier": "Multi-stage, hard routing", "soft_raw": "Soft routing", "soft_cal": "Soft routing + calibration",
        "adaptive_flat": "Adaptive, XGBoost verifier", "adaptive_cnn": "Adaptive, 1D-CNN verifier",
        "random_flat": "Random referral, XGBoost verifier", "random_cnn": "Random referral, 1D-CNN verifier",
        "full_flat": "Verify all, XGBoost verifier", "full_cnn": "Verify all, 1D-CNN verifier"}
ABBR = {"flat_class": "single (class)", "flat_hier": "single (hier)", "hard_class": "multi (class)", "hard_hier": "multi hard",
        "soft_raw": "soft", "soft_cal": "soft + cal.", "adaptive_flat": "adaptive XGB", "adaptive_cnn": "adaptive CNN",
        "random_flat": "random XGB", "random_cnn": "random CNN", "full_flat": "all XGB", "full_cnn": "all CNN"}
BLUE, ORANGE, GREEN, INK, MUTED, GRID = "#2f6db5", "#d55e00", "#009e73", "#222222", "#666666", "#e3e3e3"
RARE = ["ddos_connect-flood", "ddos_mqtt-publish-flood", "dos_connect-flood", "dos_mqtt-publish-flood", "web_sql-injection"]
MAIN = str(exp.MAIN)
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": MUTED,
                     "text.color": INK, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})


# ----------------------------------------------------------------------------- data access
def read(name):
    return json.loads((REV / name).read_text(encoding="utf-8"))


RUNS = collections.defaultdict(list)
for p in sorted((REV / "runs").glob("*.json")):
    r = json.loads(p.read_text(encoding="utf-8"))
    RUNS[(r["dataset"], r["protocol"])].append(r)
STATS, XAI, LAT, SPL = read("stats.json")["results"], read("xai.json"), read("latency.json"), read("splits.json")
EXPECTED = {("ciciot2023", "random"): 3}
for c in CONFIGS:
    if len(RUNS[c]) != EXPECTED.get(c, 5):
        raise SystemExit(f"{c}: {len(RUNS[c])} runs found")
if not all(all(r["checks"].values()) for R in RUNS.values() for r in R):
    raise SystemExit("a run has a failed consistency check")


def label(cfg):
    return f"{SHORT[cfg[0]]}, {cfg[1]}"


def arr(cfg, f):
    return np.array([f(r) for r in RUNS[cfg]], dtype=float)


def at(cfg, v, metric, target=MAIN):
    return arr(cfg, lambda r: r["variants"][v]["at"][target][metric])


def far_roc(cfg, v, target=MAIN):
    return arr(cfg, lambda r: r["variants"][v]["far_at_tpr"][target])


def pct(x, n=2):
    return f"{100 * x:.{n}f}%"


def ms(x, n=3):
    return f"{x.mean():.{n}f} ± {x.std(ddof=1):.{n}f}"


def msp(x, n=2):
    return f"{100 * x.mean():.{n}f} ± {100 * x.std(ddof=1):.{n}f}"


def pair(cfg, a, b):
    return next(p for p in STATS["_".join(cfg)]["pairs"] if (p["A"], p["B"]) == (a, b))


def diff(cfg, a, b, metric, points=False, n=None):
    """'+0.0095 [+0.0083, +0.0106]'; points=True gives percentage points."""
    d = pair(cfg, a, b)[metric]
    k, n = (100, n or 2) if points else (1, n or 4)
    return f"{k * d['diff']:+.{n}f} [{k * d['ci'][0]:+.{n}f}, {k * d['ci'][1]:+.{n}f}]"


def clear(cfg, a, b, metric):
    lo, hi = pair(cfg, a, b)[metric]["ci"]
    return lo > 0 or hi < 0


def per_class(cfg, v):
    """F1 and recall per class: (runs, classes) arrays; the device folds are pooled into one confusion matrix."""
    C = np.array([r["variants"][v]["confusion"] for r in RUNS[cfg]])
    if cfg[1] == "device":
        C = C.sum(0, keepdims=True)
    f = np.array([exp.f1_from(c) for c in C])
    rec = np.array([np.diag(c) / np.maximum(c.sum(1), 1) for c in C])
    return f, rec


# ----------------------------------------------------------------------------- figures
def save(fig, name):
    fig.tight_layout()
    path = FIG / f"{name}.png"
    fig.savefig(path, dpi=200, facecolor="white")
    plt.close(fig)
    return path


def axes(w=6.4, h=3.5, grid="y"):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.grid(axis=grid, color=GRID, lw=0.7)
    ax.set_axisbelow(True)
    return fig, ax


def fig_default(d):
    cfg = (d, "random")
    fig, ax = axes()
    for i, (pol, txt, col) in enumerate((("class", "equal class weights", ORANGE), ("hier", "hierarchical weights", BLUE))):
        vals = [100 * arr(cfg, lambda r: r["default"][f"{v}_{pol}"]["false_alarm"]).mean() for v in ("flat", "hard")]
        bars = ax.bar(np.arange(2) + (i - 0.5) * 0.36, vals, 0.34, color=col, label=txt)
        for b, v in zip(bars, vals):
            ax.text(b.get_x() + b.get_width() / 2, v * 1.08, f"{v:.2f}%", ha="center", va="bottom", fontsize=8.5)
    ax.set_yscale("log")
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo, hi * 4)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:g}")
    ax.set_xticks(range(2), ["Single-stage", "Multi-stage"])
    ax.set_ylabel("false alarms on benign traffic (%)")
    ax.set_title(f"{T[d]}: false alarms with the default decision rule", fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    return save(fig, f"default_{d}")


def fig_matched(d):
    cfg = (d, "random")
    fig, ax = axes()
    x = np.arange(len(exp.TARGETS))
    for v, col, mk, dx in (("flat_class", ORANGE, "s", -0.06), ("flat_hier", GREEN, "^", 0), ("hard_hier", BLUE, "o", 0.06)):
        m = np.array([far_roc(cfg, v, str(t)) for t in exp.TARGETS]) * 100
        ax.errorbar(x + dx, m.mean(1), yerr=m.std(1, ddof=1), color=col, marker=mk, ms=6.5, lw=2, capsize=3, label=NAME[v])
    ax.set_xticks(x, [f"{100 * t:g}%" for t in exp.TARGETS])
    ax.set_ylim(bottom=0)
    ax.set_xlabel("attack detection rate (the same for every model)")
    ax.set_ylabel("false alarms (%)")
    ax.set_title(f"{T[d]}: false alarms at the same detection rate", fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    return save(fig, f"matched_{d}")


def fig_forest(a, b, metric, title, xlabel, name, points=False):
    fig, ax = axes(6.4, 3.4, grid="x")
    k = 100 if points else 1
    for i, cfg in enumerate(CONFIGS):
        d = pair(cfg, a, b)[metric]
        lo, hi, v, yy = k * d["ci"][0], k * d["ci"][1], k * d["diff"], len(CONFIGS) - i
        col = BLUE if (lo > 0 or hi < 0) else MUTED
        ax.plot([lo, hi], [yy, yy], color=col, lw=2, solid_capstyle="butt")
        ax.plot(v, yy, "o" if col == BLUE else "D", color=col, ms=7, mec="white", mew=1)
    ax.axvline(0, color=INK, lw=1)
    ax.set_yticks(range(1, len(CONFIGS) + 1), [label(c) for c in reversed(CONFIGS)])
    ax.set_ylim(0.4, len(CONFIGS) + 0.6)
    ax.set_xlabel(xlabel.replace(" (", chr(10) + "("))
    ax.set_title(title, fontsize=10, loc="left")
    return save(fig, name)


def fig_reliability(d):
    cfg = (d, "random")
    fig, ax = axes(4.6, 3.9, grid="both")
    ax.plot([0, 1], [0, 1], color=MUTED, lw=1, ls="--", label="perfect calibration")
    for key, txt, col, mk in (("subtype_raw", "before", ORANGE, "s"), ("subtype_cal", "after temperature scaling", BLUE, "o")):
        R = [r["reliability"][key] for r in RUNS[cfg]]
        n = np.array([x["n"] for x in R], float)
        tot = n.sum(0)
        ok = tot >= 50
        conf = (np.array([x["conf"] for x in R]) * n).sum(0)[ok] / tot[ok]
        freq = (np.array([x["freq"] for x in R]) * n).sum(0)[ok] / tot[ok]
        ax.plot(conf, freq, color=col, marker=mk, ms=6, lw=2, label=txt)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("confidence in the predicted subtype")
    ax.set_ylabel("share of correct predictions")
    ax.set_title(f"{T[d]}: subtype confidence", fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8.5, loc="upper left")
    return save(fig, f"reliability_{d}")


def fig_budget(d):
    cfg = (d, "random")
    fig, ax = axes()
    for ver, col, mk in (("flat", BLUE, "o"), ("cnn", ORANGE, "s")):
        keys = [f"adaptive_{ver}" + ("" if q == exp.BUDGET else f"@{q}") for q in exp.BUDGETS] + [f"full_{ver}"]
        x = [100 * arr(cfg, lambda r: r["variants"][k]["referred_share"]).mean() for k in keys]
        ax.plot(x, [at(cfg, k, "subtype_macro_f1").mean() for k in keys], color=col, marker=mk, ms=6.5, lw=2,
                label=f"{'XGBoost' if ver == 'flat' else '1D-CNN'} verifier")
    ax.axhline(at(cfg, "hard_hier", "subtype_macro_f1").mean(), color=MUTED, ls="--", lw=1.5, label="no verification (hard routing)")
    ax.axhline(at(cfg, "flat_hier", "subtype_macro_f1").mean(), color=GREEN, ls=":", lw=2, label="single-stage, hierarchical weights")
    ax.set_xlabel("records sent to the verifier (%)")
    ax.set_ylabel("subtype macro F1")
    ax.set_title(f"{T[d]}: benefit of verification against its cost", fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
    return save(fig, f"budget_{d}")


def fig_generalisation(d):
    cfgs = [c for c in CONFIGS if c[0] == d]
    fig, ax = axes()
    for i, (v, col) in enumerate((("flat_hier", GREEN), ("hard_hier", BLUE), ("adaptive_flat", ORANGE))):
        m = [at(c, v, "subtype_macro_f1") for c in cfgs]
        xs = np.arange(len(cfgs)) + (i - 1) * 0.27
        ax.bar(xs, [x.mean() for x in m], 0.25, color=col, label=NAME[v], yerr=[x.std(ddof=1) for x in m],
               error_kw={"lw": 1, "capsize": 2, "ecolor": INK})
        for xx, vals in zip(xs, m):
            ax.text(xx, 0.03, f"{vals.mean():.3f}", ha="center", va="bottom", fontsize=8, color="white", fontweight="bold")
    ax.set_xticks(range(len(cfgs)), [f"{c[1]} split" for c in cfgs])
    ax.set_ylim(0, 1)
    ax.set_ylabel("subtype macro F1")
    ax.set_title(f"{T[d]}: harder splits lower the scores", fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    return save(fig, f"generalisation_{d}")


def fig_shap(d):
    s = XAI[d]["shap"]["stage1"]
    top = s["top10"][::-1]
    M = 100 * np.array([[sh[f] for f in top] for sh in s["share_by_seed"].values()])
    fig, ax = axes(6.6, 3.7, grid="x")
    ax.barh(range(len(top)), M.mean(0), color=BLUE, height=0.65)
    ax.hlines(range(len(top)), M.min(0), M.max(0), color=INK, lw=1.5)
    ax.set_yticks(range(len(top)), top, fontsize=8)
    ax.set_xlabel("share of the total mean |SHAP| (%)")
    ax.set_title(f"{SHORT[d]}: stage 1 importance ({len(M)} seeds)", fontsize=10, loc="left")
    return save(fig, f"shap_{d}")


PIPES = ["flat_hier", "hard_hier", "soft_cal", "adaptive_flat", "full_flat", "adaptive_cnn"]


def lat(d, device, v):
    return next(r for r in LAT[d]["results"] if r["device"] == device and r["pipeline"] == v)


def fig_latency(d):
    fig, ax = axes(6.4, 3.2, grid="x")
    vals = [lat(d, "cpu", v)["batch_10000"]["records_per_second"] / 1000 for v in PIPES][::-1]
    ax.barh(range(len(PIPES)), vals, color=BLUE, height=0.6)
    for i, v in enumerate(vals):
        ax.text(v + max(vals) * 0.01, i, f"{v:.0f}", va="center", fontsize=8.5)
    ax.set_yticks(range(len(PIPES)), [NAME[v] for v in PIPES[::-1]], fontsize=8.5)
    ax.set_xlim(0, max(vals) * 1.1)
    ax.set_xlabel("thousand records per second (CPU, batches of 10,000)")
    ax.set_title(f"{T[d]}: throughput", fontsize=10, loc="left")
    return save(fig, f"latency_{d}")


# ----------------------------------------------------------------------------- report
class Report:
    def __init__(self):
        self.b, self.nf, self.nt = [], 0, 0

    def add(self, kind, text):
        self.b.append({"type": kind, "text": text})

    def bullets(self, *items):
        self.b.append({"type": "bullets", "items": list(items)})

    def table(self, title, header, rows, widths=None, size=17):
        self.nt += 1
        self.add("p", f"**Table {self.nt}.** {title}")
        self.b.append({"type": "table", "header": header, "rows": [[str(c) for c in r] for r in rows], "size": size,
                       **({"widths": widths} if widths else {})})

    def figure(self, path, caption, width=470):
        self.nf += 1
        w, h = Image.open(path).size
        self.b.append({"type": "image", "path": str(path), "width": width, "ratio": h / w})
        self.add("caption", f"Figure {self.nf}. {caption}")


def build():
    R = Report()
    CIC, IR, IT, DR, DT, DD = CONFIGS
    f1 = "subtype_macro_f1"
    dflt = lambda cfg, v, m: arr(cfg, lambda r: r["default"][v][m]).mean()

    # ---------------- Summary
    R.add("h1", "1. Summary")
    R.add("p", "This report answers the seven points of the supervisor's review with new experiments. The first results are "
          "unchanged and serve as the baseline; all new results come from new scripts and files. Results that did not "
          "improve are reported as well.")
    gain_a = at(CIC, "adaptive_flat", f1).mean() - at(CIC, "hard_hier", f1).mean()
    gain_f = at(CIC, "full_flat", f1).mean() - at(CIC, "hard_hier", f1).mean()
    R.bullets(
        "**The earlier false-alarm advantage came mainly from class weights and the decision threshold, not from the "
        f"multi-stage design.** With the default decision rule, changing only the class weights of the single-stage model "
        f"lowers its false alarms from {pct(dflt(CIC, 'flat_class', 'false_alarm'))} to {pct(dflt(CIC, 'flat_hier', 'false_alarm'))} "
        f"on CIC-IoT-2023 and from {pct(dflt(DR, 'flat_class', 'false_alarm'))} to {pct(dflt(DR, 'flat_hier', 'false_alarm'))} on "
        f"DataSense, but missed attacks rise ({pct(dflt(CIC, 'flat_class', 'missed'))} to {pct(dflt(CIC, 'flat_hier', 'missed'))}, and "
        f"{pct(dflt(DR, 'flat_class', 'missed'))} to {pct(dflt(DR, 'flat_hier', 'missed'))}). The earlier gap is "
        "therefore not evidence of an effect of the architecture.",
        "**With the same training rows and weights, and at the same detection rate, no design wins everywhere.** At 99% "
        f"detection on the random splits, false alarms (single-stage / multi-stage) are {pct(far_roc(CIC, 'flat_hier').mean())} / "
        f"{pct(far_roc(CIC, 'hard_hier').mean())} on CIC-IoT-2023, {pct(far_roc(DR, 'flat_hier').mean())} / "
        f"{pct(far_roc(DR, 'hard_hier').mean())} on DataSense and {pct(far_roc(IR, 'flat_hier').mean(), 3)} / "
        f"{pct(far_roc(IR, 'hard_hier').mean(), 3)} on IoMT. At 99% detection, the paired intervals show a clear multi-stage advantage in false alarms "
        "only on CIC-IoT-2023 and on the DataSense time split. On CIC-IoT-2023 and the IoMT time split, its subtype macro F1 is "
        "clearly lower (Section 4).",
        "**Soft routing helps little.** It gives a clear and useful macro F1 gain only on CIC-IoT-2023 "
        f"({diff(CIC, 'soft_raw', 'hard_hier', f1)}). Temperature scaling does not improve the routing decisions.",
        "**Adaptive verification with XGBoost helps the multi-stage pipeline in three of six settings.** Compared with hard "
        f"routing, macro F1 changes by {diff(CIC, 'adaptive_flat', 'hard_hier', f1)} on CIC-IoT-2023, "
        f"{diff(DT, 'adaptive_flat', 'hard_hier', f1)} on the DataSense time split and {diff(IT, 'adaptive_flat', 'hard_hier', f1)} on "
        f"the IoMT time split; on the IoMT time split, missed attacks also rise. On CIC-IoT-2023 it reaches {100 * gain_a / gain_f:.0f}% of "
        f"the gain of verifying every record while referring {pct(arr(CIC, lambda r: r['variants']['adaptive_flat']['referred_share']).mean(), 1)} "
        "of them. Against the fair single-stage model, its only clear macro F1 gain is on CIC-IoT-2023 and is very small "
        f"({diff(CIC, 'adaptive_flat', 'flat_hier', f1)}). The 1D-CNN verifier lowers macro F1 on all random splits.",
        "**Random splits overstate how well the models generalise.** The macro F1 of the multi-stage model falls from "
        f"{at(DR, 'hard_hier', f1).mean():.3f} (random) to {at(DT, 'hard_hier', f1).mean():.3f} (time) and "
        f"{at(DD, 'hard_hier', f1).mean():.3f} (new devices, mean of the folds) on DataSense, and from {at(IR, 'hard_hier', f1).mean():.3f} "
        f"to {at(IT, 'hard_hier', f1).mean():.3f} (time) on IoMT. On these harder splits, thresholds chosen on validation data also "
        "miss more attacks than the 1% target.",
        "**Some limits come from the data.** CIC-IoT-2023 has no device, session or time information. In DataSense and IoMT, "
        "benign and attack traffic never share a recording day, so a recording-day effect cannot be ruled out (Section 11).")
    R.table("Supervisor's points, what was done and what was found.", ["#", "Point", "Status", "Main finding", "Section"], [
        ["1", "Adaptive routing, second model", "Done", "Gain over hard routing in 3 of 6 settings; almost none over the fair single-stage model", "7"],
        ["2", "Calibration, thresholds, same detection rate", "Done", "Most of the earlier false-alarm gap disappears; stage 1 probabilities are usually better calibrated", "3–5"],
        ["3", "Soft routing", "Done", "Useful gain only on CIC-IoT-2023", "6"],
        ["4", "Device, session or time split; training-only preprocessing", "Partly possible",
         "Scores fall clearly; CIC-IoT-2023 cannot be tested and no split proves transfer to new sessions", "8, 11"],
        ["5", "Equal training, ablation, paired comparisons, intervals", "Done", "Identical rows and weights; paired 95% intervals", "2–7, App. B"],
        ["6", "Rare classes, denominators, 3.10% / 3.06%", "Done", "The two rates use different test rows; all 50 subtypes are now covered", "9, App. A"],
        ["7", "SHAP stability, LIME, speed", "Done", "SHAP ranking is mostly stable; LIME is less stable and fits stage 1 poorly", "10"],
    ], [0.35, 2.4, 1.1, 4.2, 0.95])

    # ---------------- Setup
    R.add("h1", "2. Experimental setup")
    R.add("h2", "2.1 Data and splits")
    R.add("p", "The cleaning steps of DataSense and IoMT were repeated while keeping device, host and time information as metadata, "
          "never as model input. The result is identical to the stored clean data, and the baseline 70/10/20 split was also "
          "reproduced exactly; the script stops if either check fails.")
    R.table("Splits and number of runs.", ["Split", "Datasets", "How it is made", "Runs"], [
        ["random", "All three", "Baseline 70/10/20 split, stratified by subtype", "5 seeds (CIC-IoT-2023: 3)"],
        ["time", "DataSense, IoMT", f"Inside every subtype, ordered by time: first 70% train, next 10% validation, last 20% test. Training and "
         f"validation rows within 5 s (DataSense) or 10 s (IoMT) before the next part are removed", "5 seeds"],
        ["device", "DataSense", "38 devices in 5 disjoint folds: 3 train, 1 validation, 1 test; every device is tested once", "5 folds"],
    ], [0.8, 1.5, 5, 1.7])
    R.add("p", "The seeds change the model training (tree sampling, network initialisation and batch order) but not the data split or "
          "the training rows. The ± values in this report are standard deviations over seeds, or over the five folds for "
          "the device split. They are not confidence intervals.")
    R.table("Rows per part (seed 42; fold 0 for the device split).",
            ["Setting", "Training", "Early stopping", "Calibration", "Selection", "Test"],
            [[label(c)] + [f"{RUNS[c][0]['rows'][k]:,}" for k in ("pool", "es", "cal", "sel", "test")] for c in CONFIGS], [2, 1.2, 1.2, 1.2, 1.2, 1.2])
    R.add("p", "Training rows are limited to about 100,000 per attack subtype on CIC-IoT-2023 and 100,000 on IoMT, and benign rows to "
          "500,000 on CIC-IoT-2023. DataSense uses all its training rows. Test data are never resampled. For the device split, "
          "early-stopping, calibration and selection rows are different rows from the same validation devices; the "
          "training and test devices are separate.")
    R.add("h2", "2.2 Equal conditions for both designs")
    R.bullets(
        "**Same training data:** single-stage and multi-stage models learn from the same rows with the same row weights. A stage of "
        "the multi-stage model uses only the rows of its own task (for example, attacks only for stage 2).",
        "**Same model settings:** all compared XGBoost models use the same hyperparameters and early-stopping rule. The number of trees is "
        "chosen on separate early-stopping rows; a model with fewer than 20 such rows uses a fixed 100 trees.",
        "**Two weight policies, both used for both designs:** Equal class weights give every subtype, including benign, the same total "
        "weight, which is close to the old single-stage setting. Hierarchical weights give benign and attack 50% each, then split "
        "the attack weight equally over categories and their subtypes. Inside a category both policies are identical, so "
        "stage 3 is trained once.",
        "**Validation is divided into three separate parts** for early stopping, calibration, and the choice of thresholds and referral "
        "limits. No decision uses the test data.",
        "**Preprocessing:** the scaler and the search for constant features use training rows only (no constant feature was left in "
        "any run). Duplicates were removed before splitting, so rows with identical features **and** label cannot appear in both training and test (identical features with different labels can). The earlier "
        "decision to remove IAT, Number and Weight from CIC-IoT-2023 was made with a sample from before the split. It only "
        "removes suspicious features, but it was not based on training data alone.")
    R.add("h2", "2.3 Metrics and uncertainty")
    R.bullets(
        "**Denominators:** false-alarm rate = benign test rows flagged as attack / all benign test rows. Missed-attack rate = attack test "
        "rows labelled benign / all attack test rows. All subtypes, including rare ones, are included for every model.",
        "**Macro F1:** the mean F1 of all subtypes with test rows, benign included. A wrong benign/attack decision also counts as an error.",
        "**Same detection rate:** test ROC values use the threshold at which each model detects exactly the target share of the test "
        "attacks. They compare ranking quality and cannot be used as a deployed threshold. Selected threshold values use "
        "the threshold from the selection rows, as in real use. The 99% main target and the 10% referral "
        "budget were fixed before these runs, but after a first diagnostic that had already compared the saved baseline models on the "
        "same random test rows (src/14); 95%, 98% and 99.5% are also reported.",
        "**Intervals:** paired bootstrap with 1,000 resamples; both models are scored on the same resampled rows. DataSense and IoMT resample "
        "whole recordings within each subtype (device and subtype, or subtype and minute). Subtypes with fewer than five "
        "recordings are resampled by row. The device split resamples whole devices within each fold. CIC-IoT-2023 has no recording "
        "information, so its rows are resampled and **its intervals are too narrow**. They cover seed 42 "
        "(all five folds for the device split), so the point differences can differ slightly from the seed means in other tables.",
        "**Reading the intervals:** a difference is called clear when its 95% interval does not include zero. The intervals are not "
        "corrected for the number of comparisons, so a clear difference that appears in only one setting is weak evidence. "
        "McNemar's test with Holm's correction is in Appendix B, but it assumes independent rows and is only descriptive.")

    # ---------------- Weights
    R.add("h1", "3. Class weights or architecture?")
    R.add("p", "The first comparison used each model's default rule: the most likely class for the single-stage model and P(attack) ≥ 0.5 for "
          "stage 1. The single-stage model gave benign traffic only one class share out of all the subtypes, while stage 1 gave it half "
          "of the total weight. Here both designs are tested with both weight policies.")
    rows = []
    for c in CONFIGS:
        for v in ("flat_class", "flat_hier", "hard_class", "hard_hier"):
            rows.append([label(c), "Single-stage" if v.startswith("flat") else "Multi-stage", "equal class" if v.endswith("class") else "hierarchical",
                         msp(arr(c, lambda r: r["default"][v]["false_alarm"])), msp(arr(c, lambda r: r["default"][v]["missed"])),
                         ms(arr(c, lambda r: r["default"][v][f1]))])
    R.table("Default decision rule, both designs and both weight policies (mean ± SD).",
            ["Setting", "Design", "Weights", "False alarms (%)", "Missed attacks (%)", "Subtype macro F1"], rows, [1.9, 1.3, 1.2, 1.5, 1.5, 1.5], 16)
    for d in DATASETS:
        R.figure(fig_default(d), f"{T[d]}, random split: false alarms with the default rule (logarithmic scale). The bars in each group use "
                 "the same design and training rows; only the weights differ.", 430)
    R.add("p", "Hierarchical weights lower false alarms for the single-stage design in all six settings. For the multi-stage design they do so in five; the "
          f"exception is the IoMT time split ({pct(dflt(IT, 'hard_class', 'false_alarm'))} to {pct(dflt(IT, 'hard_hier', 'false_alarm'))}). "
          "Missed attacks rise for both designs in every setting. With equal class "
          "weights, the multi-stage design even has **more** false alarms than the single-stage one in every setting. With hierarchical "
          "weights, it still has more false alarms but fewer missed attacks. The large gap in the first report compared models "
          "with different weights and different detection rates, so it does not show an effect of the architecture.")

    # ---------------- Same detection rate
    R.add("h1", "4. Comparison at the same detection rate")
    rows = []
    for c in CONFIGS:
        for t in exp.TARGETS:
            rows.append([label(c), f"{100 * t:g}%"] + [msp(far_roc(c, v, str(t)), 3 if c[0] == "iomt2024" else 2) for v in ("flat_class", "flat_hier", "hard_class", "hard_hier")])
    R.table("False alarms (%) at the same detection rate (test ROC, mean ± SD; for the device split, mean of the folds).",
            ["Setting", "Detection", "Single, equal class", "Single, hierarchical", "Multi, equal class", "Multi, hierarchical"], rows,
            [1.9, 0.9, 1.6, 1.6, 1.6, 1.6], 16)
    for d in DATASETS:
        R.figure(fig_matched(d), f"{T[d]}, random split: false alarms when all models detect the same share of attacks (mean ± SD over seeds).", 430)
    R.table("Multi-stage (hard routing) minus single-stage, both with hierarchical weights: difference with 95% paired interval. Bold: clear difference.",
            ["Setting", "Subtype macro F1", "False alarms at 99% detection, points", "Missed attacks, selected threshold, points"],
            [[label(c)] + [(f"**{diff(c, 'hard_hier', 'flat_hier', m, p)}**" if clear(c, 'hard_hier', 'flat_hier', m) else diff(c, 'hard_hier', 'flat_hier', m, p))
                           for m, p in ((f1, False), ("far_at_99", True), ("missed", True))] for c in CONFIGS], [1.8, 2.3, 2.6, 2.8], 16)
    R.figure(fig_forest("hard_hier", "flat_hier", "far_at_99", "Multi-stage minus single-stage (hierarchical weights)",
                        "difference in false alarms at 99% detection (points; negative = multi-stage better)", "forest_far", True),
             "Difference in false alarms at 99% detection, with 95% paired intervals. Blue circles: the interval does not include zero; "
             "grey diamonds: no clear difference.")
    R.figure(fig_forest("hard_hier", "flat_hier", f1, "Multi-stage minus single-stage (hierarchical weights)",
                        "difference in subtype macro F1 (positive = multi-stage better)", "forest_f1"),
             "Difference in subtype macro F1 for the same comparison.")
    R.add("p", "The multi-stage design has clearly fewer false alarms at 99% detection on CIC-IoT-2023 "
          f"({diff(CIC, 'hard_hier', 'flat_hier', 'far_at_99', True)} points) and on the DataSense time split "
          f"({diff(DT, 'hard_hier', 'flat_hier', 'far_at_99', True)} points). In the other four settings there is no clear difference at 99% detection. Its macro F1 is "
          "clearly lower on CIC-IoT-2023 and on the IoMT time split. At the selected thresholds it misses clearly fewer attacks on the IoMT "
          f"time split ({diff(IT, 'hard_hier', 'flat_hier', 'missed', True)} points) and raises clearly fewer false alarms in the device "
          f"folds ({diff(DD, 'hard_hier', 'flat_hier', 'false_alarm', True)} points). The multi-stage design can still be useful because of its modular "
          "decisions, but the results do not support a general accuracy advantage. On DataSense, reaching 99% detection costs "
          f"about {pct(far_roc(DR, 'hard_hier').mean(), 0)} false alarms on the random split, compared with "
          f"{pct(far_roc(DR, 'hard_hier', '0.95').mean(), 2)} at 95% detection. A high detection target is therefore expensive on this dataset.")

    # ---------------- Calibration and thresholds
    R.add("h1", "5. Probability calibration and thresholds")
    R.add("h2", "5.1 Calibration")
    R.add("p", "The stage 1 score is calibrated with Platt scaling at the real class ratio. The category, subtype and verifier probabilities use "
          "temperature scaling, fitted with hierarchical weights. ECE (expected calibration error) and the Brier score are measured "
          "on the test rows; lower is better. Platt scaling keeps the order of the scores, so it **cannot change** the ROC curve or the "
          "result at a fixed detection rate. It makes the probabilities easier to interpret and lets scores of different models be averaged.")
    cal = lambda c, a, s, m: arr(c, lambda r: r["calibration"][a][s][m])
    R.table("Calibration on the test rows (mean over the runs).",
            ["Setting", "Stage 1 ECE, before → after", "Stage 1 Brier, before → after", "Subtype ECE, before → after"],
            [[label(c), f"{cal(c, 'stage1', 'raw', 'ece').mean():.4f} → {cal(c, 'stage1', 'cal', 'ece').mean():.4f}",
              f"{cal(c, 'stage1', 'raw', 'brier').mean():.5f} → {cal(c, 'stage1', 'cal', 'brier').mean():.5f}",
              f"{cal(c, 'subtype_given_attack', 'raw', 'ece').mean():.4f} → {cal(c, 'subtype_given_attack', 'cal', 'ece').mean():.4f}"]
             for c in CONFIGS], [1.9, 2.4, 2.4, 2.4])
    better1 = sum(cal(c, "stage1", "cal", "ece").mean() < cal(c, "stage1", "raw", "ece").mean() for c in CONFIGS)
    better2 = sum(cal(c, "subtype_given_attack", "cal", "ece").mean() < cal(c, "subtype_given_attack", "raw", "ece").mean() for c in CONFIGS)
    R.add("p", f"Calibration lowers the mean stage 1 ECE in {better1} of 6 settings, but the mean subtype ECE in only {better2} of 6. One likely "
          "reason is that the temperatures are fitted with equal weight for rare and common attacks (to fit the macro F1 goal), while ECE uses "
          "the real class distribution. Temperatures are also unreliable for categories with few calibration rows: on the DataSense time "
          f"split, the web model averages {arr(DT, lambda r: r['temperature']['s3_web']).mean():.2f}, which is at the edge of the search range.")
    for d in DATASETS:
        R.figure(fig_reliability(d), f"{T[d]}, random split: confidence of soft routing in the predicted subtype, for true attack records. "
                 "Runs are combined; bins with fewer than 50 records are hidden.", 330)
    R.add("h2", "5.2 Do the chosen thresholds still work on the test data?")
    R.table("Multi-stage model: detection rate on the test rows when the threshold is chosen on the selection rows (mean; range over the runs).",
            ["Setting", "Target 95%", "Target 98%", "Target 99%", "Target 99.5%", "False alarms at the 99% target"],
            [[label(c)] + [f"{100 * (1 - x).mean():.2f}% ({100 * (1 - x).min():.1f}–{100 * (1 - x).max():.1f})"
                           for x in (at(c, "hard_hier", "missed", str(t)) for t in exp.TARGETS)] +
             [f"{msp(at(c, 'hard_hier', 'false_alarm'))}%"] for c in CONFIGS], [1.8, 1.5, 1.5, 1.5, 1.5, 1.5], 15)
    R.add("p", "On the random splits the detection rate stays very close to the target. It drops on the time and device splits: at the 99% target, "
          f"the mean detection rate is {pct(1 - at(DT, 'hard_hier', 'missed').mean())} (DataSense time), "
          f"{pct(1 - at(IT, 'hard_hier', 'missed').mean())} (IoMT time) and {pct(1 - at(DD, 'hard_hier', 'missed').mean())} (DataSense device). "
          f"In the device folds, false alarms range from {pct(at(DD, 'hard_hier', 'false_alarm').min(), 1)} to "
          f"{pct(at(DD, 'hard_hier', 'false_alarm').max(), 1)}. A threshold chosen on validation data therefore did not transfer reliably to these harder splits.")

    # ---------------- Soft routing
    R.add("h1", "6. Soft routing")
    R.add("p", "Hard routing follows only the most likely category, so a category error cannot be corrected in stage 3. Soft routing compares "
          "all subtypes with P(attack) × P(category) × P(subtype | category). Every subtype belongs to one category, and P(attack) "
          "is the same for all subtypes of a record. Because subtype probabilities add up to one within each category, P(attack) remains the "
          "detection score, so **soft routing changes the subtype but not the false-alarm or missed-attack rates**.")
    R.table("Subtype macro F1 at the selected 99% threshold (mean ± SD) and paired differences. Bold: clear difference.",
            ["Setting", "Hard", "Soft", "Soft + calibration", "Soft − hard", "Calibrated soft − hard"],
            [[label(c)] + [ms(at(c, v, f1)) for v in ("hard_hier", "soft_raw", "soft_cal")] +
             [f"**{diff(c, v, 'hard_hier', f1)}**" if clear(c, v, "hard_hier", f1) else diff(c, v, "hard_hier", f1)
              for v in ("soft_raw", "soft_cal")] for c in CONFIGS], [1.6, 1.4, 1.4, 1.4, 2, 2], 15)
    R.figure(fig_forest("soft_raw", "hard_hier", f1, "Soft routing minus hard routing", "difference in subtype macro F1 (positive = soft routing better)",
                        "forest_soft"), "Effect of soft routing on subtype macro F1, with 95% paired intervals.")
    R.add("p", "Soft routing without calibration gives a clear gain on CIC-IoT-2023 "
          f"({diff(CIC, 'soft_raw', 'hard_hier', f1)}). Elsewhere the effect is unclear or too small to matter. Temperature scaling reduces "
          f"this gain on CIC-IoT-2023 ({diff(CIC, 'soft_cal', 'soft_raw', f1)}) and gives no meaningful improvement in any setting. The "
          "baseline analysis found identical feature vectors with different labels, for example in DDoS and DoS floods; routing cannot "
          "separate these records.")

    # ---------------- Adaptive
    R.add("h1", "7. Adaptive routing with a second model")
    R.add("p", "A record is sent to a second model (the verifier) if its stage 1 score is close to the threshold, or if it exceeds the stage 1 threshold but the "
          "confidence in its hard-routed subtype is low. For detection, the calibrated log-odds of stage 1 and the verifier are averaged. For the "
          "subtype, soft-routing and verifier probabilities are averaged. All other records keep the hard route. Two verifiers are "
          "compared, a single-stage XGBoost and a single-stage 1D-CNN, both trained with the same rows and hierarchical weights. Each of "
          "the two rules refers about 10% (of all records, or of detected records), so the combined share is higher. "
          "Two controls are used: referring records at random at the same rates, and verifying every record.")
    for d in DATASETS:
        cs = [c for c in CONFIGS if c[0] == d]
        if d == DATASETS[0]:
            R.b.append({"type": "pagebreak"})
        vs = ["flat_hier", "hard_hier", "soft_cal", "adaptive_flat", "random_flat", "full_flat", "adaptive_cnn", "random_cnn", "full_cnn"]
        R.table(f"{T[d]}: ablation at the selected 99% threshold (mean ± SD).",
                ["Split", "Variant", "Referred", "Macro F1", "Category F1", "False alarms (%)", "Missed (%)"],
                [[c[1], NAME[v], "–" if "referred_share" not in RUNS[c][0]["variants"][v] else
                  pct(arr(c, lambda r: r["variants"][v]["referred_share"]).mean(), 1), ms(at(c, v, f1)), ms(at(c, v, "category_macro_f1")),
                  msp(at(c, v, "false_alarm")), msp(at(c, v, "missed"))] for c in cs for v in vs], [0.8, 2.8, 0.9, 1.5, 1.5, 1.5, 1.4], 15)
    prs = (("adaptive_flat", "hard_hier"), ("adaptive_flat", "random_flat"), ("adaptive_flat", "full_flat"), ("adaptive_flat", "flat_hier"),
           ("adaptive_cnn", "hard_hier"))
    R.table("Paired differences in subtype macro F1 with 95% intervals. Bold: clear difference.",
            ["Setting"] + [f"{ABBR[a]} − {ABBR[b]}" for a, b in prs],
            [[label(c)] + [f"**{diff(c, a, b, f1)}**" if clear(c, a, b, f1) else diff(c, a, b, f1) for a, b in prs] for c in CONFIGS],
            [1.5] + [1.7] * 5, 14)
    R.figure(fig_forest("adaptive_flat", "hard_hier", f1, "Adaptive (XGBoost verifier) minus hard routing",
                        "difference in subtype macro F1 (positive = adaptive better)", "forest_adaptive"),
             "Effect of adaptive verification compared with hard routing, with 95% paired intervals.")
    R.figure(fig_forest("adaptive_flat", "flat_hier", f1, "Adaptive (XGBoost verifier) minus fair single-stage model",
                        "difference in subtype macro F1 (positive = adaptive better)", "forest_adaptive_flat"),
             "Effect of adaptive verification compared with the single-stage model with the same weights.")
    for d in DATASETS:
        R.figure(fig_budget(d), f"{T[d]}, random split: subtype macro F1 for different referral budgets (1–50%, and all records on the right). "
                 "The vertical axis does not start at zero. These test results are descriptive; the 10% budget was fixed beforehand.", 440)
    R.bullets(
        "**XGBoost verifier:** it clearly improves macro F1 over hard routing on CIC-IoT-2023 and on both time splits, also compared with "
        "random referral. This means choosing records by confidence works there. The other three settings show no clear change.",
        f"**Cost in errors:** on the IoMT time split, missed attacks change by {diff(IT, 'adaptive_flat', 'hard_hier', 'missed', True)} points "
        f"compared with hard routing. In the DataSense device folds, missed attacks change by {diff(DD, 'adaptive_flat', 'hard_hier', 'missed', True)} points "
        f"and false alarms by {diff(DD, 'adaptive_flat', 'hard_hier', 'false_alarm', True)} points. On the DataSense time split, "
        f"false alarms change by {diff(DT, 'adaptive_flat', 'hard_hier', 'false_alarm', True)} points at the selected threshold.",
        "**Compared with the fair single-stage model:** only CIC-IoT-2023 shows a clear macro F1 gain, and it is tiny. The gain over "
        "hard routing is therefore not a clear advantage over using the single-stage model alone.",
        "**1D-CNN verifier:** it lowers macro F1 on all three random splits and gives a clear gain only on the IoMT time split. "
        "A different but weaker second model is therefore not automatically a good verifier.",
        "**Pre-fixed settings:** the 10% budget was not adjusted using test results. The verifier was not selected with the test data either; "
        "both verifiers are reported in full.")

    # ---------------- Generalisation
    R.add("h1", "8. Generalisation to later traffic and new devices")
    rows = []
    for c in CONFIGS:
        for v in ("flat_hier", "hard_hier", "adaptive_flat"):
            rows.append([label(c), NAME[v], ms(at(c, v, f1)), ms(at(c, v, "category_macro_f1")), msp(far_roc(c, v), 3 if c[0] == "iomt2024" else 2)])
    R.table("Results by split (mean ± SD). F1 uses the selected 99% threshold; false alarms are at 99% detection on the test ROC.",
            ["Setting", "Model", "Subtype macro F1", "Category macro F1", "False alarms at 99% detection (%)"], rows, [1.8, 2.6, 1.6, 1.6, 2.1], 16)
    for d in ("datasense2025", "iomt2024"):
        R.figure(fig_generalisation(d), f"{T[d]}: subtype macro F1 for each split. Error bars are standard deviations over seeds, or over "
                 "folds for the device split; they are not confidence intervals.", 440)
    single = SPL["datasense2025"]["subtypes_on_one_device"]
    cl = RUNS[DD][0]["classes"]
    fp = per_class(DD, "hard_hier")[0][0]
    fr = per_class(DR, "hard_hier")[0].mean(0)
    multi_dev = [i for i, s in enumerate(cl) if s not in single]
    R.add("p", f"In DataSense, {len(single)} of the {len(cl)} subtypes were recorded on one device only: all five web attacks (on edge1) and four rare "
          "flood subtypes. When that device is in the test fold, these subtypes are not in the training data and their exact name cannot be "
          f"predicted. After combining the five folds, the multi-stage macro F1 is {fp.mean():.3f} for all subtypes and {fp[multi_dev].mean():.3f} without these "
          f"{len(single)}. On the random split, the same two averages are {fr.mean():.3f} and {fr[multi_dev].mean():.3f}. The drop remains for the "
          f"{len(multi_dev)} subtypes recorded on several devices, so missing classes alone do not explain it. This value is still affected by records of "
          "unseen subtypes that are assigned to these classes, and the fold mean in Table 14 averages only the classes present in each fold.")
    if cl != RUNS[DR][0]["classes"] or fr[multi_dev].mean() <= fp[multi_dev].mean():
        raise SystemExit("device comparison changed: update the text")
    rows = []
    for r in RUNS[DD]:
        C, b = np.array(r["variants"]["hard_hier"]["confusion"]), cl.index("benign")
        for s in r["subtypes_not_in_training"]:
            n, miss = int(C[cl.index(s)].sum()), int(C[cl.index(s), b])
            rows.append([f"{r['seed'] + 1}", s, n, n - miss, pct((n - miss) / n, 1)])
    R.table("Attacks that were not in the training data (device split, multi-stage, selected threshold): still detected as an attack?",
            ["Fold", "Subtype", "Test rows", "Detected as attack", "Detection rate"], rows, [0.7, 3, 1.3, 1.8, 1.5])
    R.add("p", "All unseen flood attacks are flagged as attacks, but detection of unseen web attacks varies widely: from every XSS row to fewer than "
          "one in five backdoor-upload rows. High detection of known attacks therefore does not guarantee detection of new ones. Each subtype "
          "comes from a single recording on one device, so these rates should not be generalised.")
    top = SPL["iomt2024"]["hosts"]["dos_tcp_flood"]
    R.add("p", "**Limits of these splits.** The time split tests later rows of the same subtypes. Many attacks were recorded in only one session, so "
          "training and test rows often come from the same session, and it **does not prove transfer to a new session**. On IoMT, a host-based split "
          f"would be misleading: {pct(top['top_src'][1], 1)} of the DoS TCP flood rows have the same source address. Holding it out would "
          "remove almost all training examples of this attack. CIC-IoT-2023 has no information for either split.")

    # ---------------- Rare
    R.add("h1", "9. Rare classes and consistent denominators")
    st = json.loads((RESULTS / "metrics" / "xgboost_datasense2025.json").read_text(encoding="utf-8"))
    s1, ch = st["stages"]["1"], st["chained"]
    n_att = RUNS[DR][0]["variants"]["hard_hier"]["at"][MAIN]["attack_rows"]
    n_core = n_att - (s1["test_rows"] - ch["test_rows"])
    m1, m2 = s1["missed_attack_rate"] * n_att, ch["missed_attack_rate"] * n_core
    if abs(m1 - round(m1)) > 1e-6 or abs(m2 - round(m2)) > 1e-6:
        raise SystemExit(f"denominators do not reproduce the stored rates: {m1}, {m2}")
    R.add("h2", "9.1 Why 3.10% and 3.06%?")
    R.add("p", f"Both baseline values are correct, but they use different test rows. **{pct(s1['missed_attack_rate'])}** is the stage 1 rate: "
          f"{round(m1)} missed out of all {n_att:,} attack rows. **{pct(ch['missed_attack_rate'])}** is the rate of the chained pipeline: "
          f"{round(m2)} missed out of {n_core:,} attack rows, because the {n_att - n_core} rows of the five rare subtypes were left out of the "
          "chained evaluation. In the new experiments every model is scored on all rows, so each rate has one denominator.")
    R.add("h2", "9.2 Results for the five rare subtypes")
    R.add("p", "The baseline left these five subtypes out of stage 3 and the single-stage model, although stages 1 and 2 were trained with them. Now all "
          "of them are trained, predicted and evaluated in every design.")
    c0, rows = RUNS[DR][0]["counts"], []
    res = {v: per_class(DR, v) for v in ("flat_hier", "hard_hier", "adaptive_flat")}
    cl0 = RUNS[DR][0]["classes"]
    for s in RARE:
        i = cl0.index(s)
        rows.append([s, c0["pool"][s], sum(c0[k].get(s, 0) for k in ("es", "cal", "sel")), c0["test"][s]] +
                    [f"{res[v][0][:, i].mean():.2f}" for v in res] + [f"{res['hard_hier'][1][:, i].mean():.2f}"])
    R.table("DataSense, random split, selected 99% threshold (mean over 5 seeds).",
            ["Rare subtype", "Train", "Validation", "Test", "F1, single", "F1, multi", "F1, adaptive", "Recall, multi"], rows,
            [2.6, 0.8, 1, 0.7, 1, 1, 1.1, 1.1])
    R.add("p", "The four rare flood subtypes score well on the random split, but web_sql-injection does not. **These values are very uncertain:** the "
          "test set has only 12 or 18 rows per subtype, so for the 12-row subtypes one row changes recall by about 8 points. Each of the five comes "
          "from one recording, so high random-split scores may partly reflect similar rows from the same recording. They are not evidence of "
          "generalisation; on new devices these subtypes cannot be learned (Section 8). Counts and F1 for every class are in Appendix A.")

    # ---------------- XAI and latency
    R.add("h1", "10. Explainability and speed")
    R.add("h2", "10.1 Stability of SHAP")
    R.add("p", "SHAP importance was computed for the stage 1 and stage 2 multi-stage models (hierarchical weights, random split) of every seed, using "
          f"the same test rows (up to {XAI['ciciot2023']['rows_per_class']} per class). Rankings were compared using Spearman's correlation over all features "
          "and the overlap of the top 10 features (Jaccard index: 1 = the same features).")
    rows = []
    for d in DATASETS:
        for st_ in ("stage1", "stage2"):
            s = XAI[d]["shap"][st_]
            bs, bh = s["between_seeds"], s["between_row_halves"]
            rows.append([SHORT[d], st_[-1], len(XAI[d]["seeds"]), f"{bs['spearman_mean']:.3f} ({bs['spearman_min']:.3f})",
                         f"{bs['top10_jaccard_mean']:.2f} ({bs['top10_jaccard_min']:.2f})", f"{bh['spearman_mean']:.3f}",
                         f"{bh['top10_jaccard_mean']:.2f}", pct(s["top1_share"], 1)])
    R.table("Stability of SHAP between training seeds, mean (minimum), and between random halves of the explained rows (seed 42).",
            ["Dataset", "Stage", "Seeds", "Seeds: Spearman", "Seeds: top-10 overlap", "Halves: Spearman", "Halves: top-10", "Top feature share"],
            rows, [1.5, 0.6, 0.6, 1.6, 1.6, 1.2, 1, 1.2], 16)
    for d in DATASETS:
        R.figure(fig_shap(d), f"{T[d]}: the ten most important stage 1 features. Bars show the mean over seeds; lines show the smallest "
                 "and largest value.", 440)
    R.add("p", "The full rankings are very similar between seeds. The top 10 is less stable for stage 1 on DataSense "
          f"(mean overlap {XAI['datasense2025']['shap']['stage1']['between_seeds']['top10_jaccard_mean']:.2f}). Small rank differences near the "
          "end of that list should therefore not be interpreted. **Stable SHAP values do not prove that there is no data leakage.** If a leaking "
          "feature is always present, SHAP will rank it consistently. The evidence on leakage comes from removing "
          "suspicious features, checking for duplicate rows and using harder splits, and Section 11 lists the risks that remain.")
    R.add("h2", "10.2 LIME")
    L = XAI["ciciot2023"]["lime"]
    R.add("p", f"LIME was applied to the stage 1 model (seed 42) on {L['records']} test records per dataset, half benign and half attack. Every record was "
          f"explained {L['repeats']} times with different random seeds and {L['samples']:,} samples each. The deletion test replaces "
          "the five most important features with their training medians. A larger change away from the predicted class (in log-odds) means "
          "that the chosen features mattered more.")
    R.table("LIME results and comparison with SHAP (stage 1).",
            ["Dataset", "Local fit (median R²)", "Top-5 overlap between repeats", "Top-5 overlap with SHAP", "Deletion: SHAP", "Deletion: LIME", "Deletion: random", "Seconds per record"],
            [[SHORT[d]] + [f"{XAI[d]['lime'][k]:.2f}" for k in ("local_fit_r2_median", "top5_jaccard_between_repeats", "top5_jaccard_with_shap",
                                                               "deletion_shap", "deletion_lime", "deletion_random", "seconds_per_explanation")] for d in DATASETS],
            [1.4, 1.1, 1.3, 1.3, 1.1, 1.1, 1.1, 1.1], 16)
    R.add("p", "Features chosen by either method matter much more than random features. In the deletion test, SHAP is stronger than LIME on "
          "DataSense and IoMT, and LIME is slightly stronger on CIC-IoT-2023. However, LIME's simple local model fits stage 1 poorly, "
          "especially on CIC-IoT-2023, and repeated runs often choose different top-5 features. The two methods also agree on only a few of "
          "the top five. A deterministic TreeSHAP explanation is therefore the better main method for XGBoost, and LIME is best "
          "used as a second view. LIME covers only stage 1 and 60 records per dataset; stages 2 and 3 "
          "were not tested. Replacing features with medians can create unrealistic records, so this test is approximate.")
    R.add("h2", "10.3 Inference speed")
    R.add("p", f"Times cover the full decision from a ready feature matrix and exclude packet capture and feature extraction. Hardware: "
          f"{LAT['ciciot2023']['gpu']} and a laptop processor with 16 logical cores. Each pipeline runs only the models each record needs, and all "
          "pipelines gave exactly the same decisions as the experiments on 10,000 random test rows per dataset. The median (p50) and 95th "
          "percentile (p95) are over 300 single records; throughput is the median of 10 batches of 10,000 records. Calls before timing "
          "are not counted. The computer was almost idle just before and after the test.")
    for dev, txt in (("cpu", "CPU"), ("cuda", "GPU")):
        R.table(f"Speed on the {txt}.", ["Dataset", "Pipeline", "1 record, p50 (ms)", "1 record, p95 (ms)", "10,000-record batches (records/s)"],
                [[SHORT[d], NAME[v], f"{lat(d, dev, v)['batch_1']['p50_ms']:.2f}", f"{lat(d, dev, v)['batch_1']['p95_ms']:.2f}",
                  f"{lat(d, dev, v)['batch_10000']['records_per_second']:,.0f}"] for d in DATASETS for v in PIPES], [1.5, 3, 1.4, 1.4, 2.1], 16)
    for d in DATASETS:
        R.figure(fig_latency(d), f"{T[d]}: CPU throughput with batches of 10,000 records.", 430)
    ca, cf = (lat("ciciot2023", "cuda", v)["batch_10000"]["records_per_second"] for v in ("adaptive_flat", "full_flat"))
    R.add("p", "For single records the CPU is faster than the GPU for every pipeline and dataset, probably because of the fixed cost of each GPU call. The GPU helps in many of the large-batch cases. On the CPU, adaptive verification with XGBoost always processes more records "
          "per second than verifying everything. On the GPU this is not always true: on CIC-IoT-2023 it processes "
          f"{ca:,.0f} records/s, compared with {cf:,.0f} for verifying everything, probably because "
          "small groups are handled separately. Fewer referred records therefore do not always mean a faster system. The p95 of "
          "adaptive pipelines is also high, because a referred record needs extra models.")

    # ---------------- Limits
    R.add("h1", "11. Limitations")
    days = {d: SPL[d]["days"] for d in ("datasense2025", "iomt2024")}
    if any(SPL[d]["days_shared_by_benign_and_attack"] for d in days):
        raise SystemExit("benign and attack share a day: update the text")
    R.bullets(
        f"**Recording day:** DataSense benign traffic is all from {days['datasense2025']['benign'][0]}, while its attacks are from "
        f"{days['datasense2025']['attack'][0]} to {days['datasense2025']['attack'][-1]}. IoMT benign traffic is from "
        f"{' and '.join(days['iomt2024']['benign'])}, and its attacks are from five other days. A model may learn recording conditions as "
        "well as attack behaviour. None of the new splits can separate these effects; it would require benign and attack traffic "
        "recorded under the same conditions.",
        "**CIC-IoT-2023:** there is no device, session or time information in the files used, so generalisation could not be tested. Its "
        "intervals treat rows as independent and are too narrow.",
        "**Sessions:** the time split often uses the same session for training and testing. A true session split is not possible for "
        "attacks with a single recording.",
        "**Device folds:** these five results share training devices and contain different devices and attacks. Their SD mixes these "
        "effects and is not a confidence interval. Only five folds and one training seed were used.",
        "**What the intervals cover:** they keep the trained model (seed 42, or the five device-fold models) and the selected thresholds fixed. They do not include "
        "uncertainty from training or from choosing thresholds. For the device split, the first version resampled each device and subtype "
        "separately. It gave some invalid (NaN) and unrealistically narrow intervals, so it was replaced with resampling whole "
        "devices after the first results had been seen. The point estimates did not change. For subtypes with fewer than five recordings, "
        "row-level resampling also makes them too narrow.",
        "**Preprocessing:** duplicates were removed before splitting, and the choice of features removed from CIC-IoT-2023 "
        "was made before the split (Section 2.2).",
        "**Scope:** the fair comparison uses XGBoost in both designs. The 1D-CNN was tested only as a single-stage model and "
        "verifier. KNN and a multi-stage 1D-CNN were not repeated under the new protocol. Model settings were not tuned.",
        "**Adaptive rule:** the rule was tested with its threshold at 99% detection; the other budgets are descriptive results, "
        "not proof of a best setting.")

    # ---------------- Checks
    R.add("h1", "12. Checks and files")
    names = list(RUNS[CIC][0]["checks"])
    R.bullets(f"All {sum(len(RUNS[c]) for c in CONFIGS)} runs passed these checks: " + "; ".join(n[0].lower() + n[1:] for n in names) + ".",
              "The statistics script recomputed the point estimates from the saved predictions, and they matched the experiment results in all six settings.",
              "SHAP values plus the bias were compared with the raw output of the seed-42 stage 1 model (largest difference: "
              f"{max(XAI[d]['shap_additivity_max_error'] for d in DATASETS):.1e} log-odds).",
              "Code: src/15_revision_splits.py (splits), src/16_revision_experiments.py (experiments), src/17_revision_stats.py (intervals), "
              "src/18_revision_xai_latency.py (SHAP, LIME and speed), src/19_revision_report.py (this report). Results: results/revision/. "
              "src/14_matched_operating_point.py is the first diagnostic on the saved baseline models; its results are not used in this report.")

    # ---------------- Appendix A
    R.b.append({"type": "pagebreak"})
    R.add("h1", "Appendix A. Number of rows and F1 for every class")
    R.add("p", "Row counts and the first three F1 columns are for the random split: mean over seeds, at the selected 99% threshold. "
          "'Validation' is the total number of early-stopping, calibration and selection rows used. Time and device values are for the "
          "multi-stage model; the device value combines the five folds. Different splits have different test rows, so their F1 values are not "
          "measured on the same records. An asterisk (*) marks classes with fewer than 100 test rows in the random split.")
    for d in DATASETS:
        c = (d, "random")
        rr, cls_ = RUNS[c][0], RUNS[c][0]["classes"]
        F = {v: per_class(c, v)[0].mean(0) for v in ("flat_hier", "hard_hier", "adaptive_flat")}
        extra = [x for x in CONFIGS if x[0] == d and x[1] != "random"]
        E = {x: (RUNS[x][0]["classes"], per_class(x, "hard_hier")[0].mean(0)) for x in extra}
        rows = []
        for s in sorted(cls_, key=lambda z: (z != "benign", rr["sub_cat"][z], z)):
            i, cnt = cls_.index(s), rr["counts"]
            n_test = cnt["test"].get(s, 0)
            rows.append([s + (" *" if n_test < 100 else ""), f"{cnt['pool'].get(s, 0):,}", f"{sum(cnt[k].get(s, 0) for k in ('es', 'cal', 'sel')):,}",
                         f"{n_test:,}"] + [f"{F[v][i]:.3f}" for v in F] + [f"{E[x][1][E[x][0].index(s)]:.3f}" for x in extra])
        R.table(f"{T[d]}: rows and F1 per class.", ["Class", "Train", "Validation", "Test", "Single", "Multi", "Adaptive"] +
                [f"Multi, {x[1]}" for x in extra], rows, [3, 1.1, 1.1, 1.1, 0.85, 0.85, 0.95] + [1.05] * len(extra), 15)

    # ---------------- Appendix B
    R.b.append({"type": "pagebreak"})
    R.add("h1", "Appendix B. All paired comparisons")
    R.add("p", "Each row shows model A minus model B with a 95% paired bootstrap interval. The false-alarm and missed-attack differences use the selected "
          "99% threshold. 'FAR at 99%' is the false-alarm difference at 99% detection on the test ROC. Rates are in percentage points. "
          "The last column is the Holm-adjusted McNemar p-value for subtype correctness within each setting. It assumes independent rows, "
          "which is not true for DataSense and IoMT. With millions of rows, CIC-IoT-2023 gives small p-values even for tiny differences, so "
          "use the differences and their size to judge importance.")
    for c in CONFIGS:
        s = STATS["_".join(c)]
        by = s["subtypes_resampled_by_rows"]
        unit = ("rows" if s["clusters"] is None else f"{s['clusters']} devices" if c[1] == "device" else
                f"{s['clusters']} recordings" + (f"; {len(by)} subtypes by row" if by else ""))
        rows = []
        for p in s["pairs"]:
            ph = p["mcnemar"]["p_holm"]
            rows.append([f"{ABBR[p['A']]} − {ABBR[p['B']]}", diff(c, p["A"], p["B"], f1)] +
                        [diff(c, p["A"], p["B"], m, True) for m in ("false_alarm", "missed", "far_at_99")] + ["< 0.001" if ph < 0.001 else f"{ph:.3f}"])
        R.table(f"{T[c[0]]}, {c[1]} split ({s['test_rows']:,} test rows; resampled units: {unit}).",
                ["A − B", "Macro F1", "False alarms", "Missed attacks", "FAR at 99%", "p (Holm)"], rows, [2.3, 2.1, 1.9, 1.9, 1.9, 0.9], 13)
    return {"title": "Revision Results Report: Explainable Multi-Stage Intrusion Detection",
            "subtitle": ["New experiments based on the supervisor's review",
                         "Salih Dinçkan, Faruk Esendemir, Elinur Çekiç · Supervisor: Dr. Ali KARABAŞ",
                         f"Hasan Kalyoncu University, Computer Engineering · {date.today():%d %B %Y}"], "blocks": R.b}


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    spec_path = REV / "report_spec.json"
    spec_path.write_text(json.dumps(build(), indent=1, ensure_ascii=False), encoding="utf-8")
    docx, pdf = DOCS / "Revision_Results_Report.docx", DOCS / "Revision_Results_Report.pdf"
    subprocess.run(["node", str(old.DOC_JS), str(spec_path), str(docx)], check=True, cwd=old.DOC_JS.parent)
    old.to_pdf(docx, pdf)
    print("written", pdf)


if __name__ == "__main__":
    main()
