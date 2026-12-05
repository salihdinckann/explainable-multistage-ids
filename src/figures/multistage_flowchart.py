"""Draw the multi-stage detection flowchart used in the progress report and the thesis.

Output: results/figures/multistage_flowchart.png
Run: python src/figures/multistage_flowchart.py
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from config import FIGURES

INK, QUIET, EDGE = "#1f2328", "#57606a", "#8c959f"
ACCENT, ACCENT_FILL = "#1f6feb", "#e7f0fd"
NOTE_FILL, GOOD_FILL = "#f6f8fa", "#eaf5ea"
LINE = 3.1  # vertical distance between text lines inside a box

fig, ax = plt.subplots(figsize=(10, 12.4))
ax.set_xlim(0, 100)
ax.set_ylim(-3, 117)
ax.axis("off")


def box(x, y, w, h, title, lines=(), fill="white", edge=EDGE, lw=1.2, title_size=11.5, ink_lines=1):
    """Rounded box with a bold title and centred lines; the first `ink_lines` lines are dark, the rest grey."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                facecolor=fill, edgecolor=edge, linewidth=lw))
    cx = x + w / 2
    ax.text(cx, y + h - 2.4, title, ha="center", va="top", fontsize=title_size, fontweight="bold", color=INK)
    for i, line in enumerate(lines):
        ax.text(cx, y + h - 6.6 - LINE * i, line, ha="center", va="top", fontsize=9.2,
                color=INK if i < ink_lines else QUIET)


def arrow(x1, y1, x2, y2, label=None, lx=0.0, ly=0.0):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=EDGE, lw=1.3, shrinkA=0, shrinkB=0, mutation_scale=14))
    if label:
        ax.text((x1 + x2) / 2 + lx, (y1 + y2) / 2 + ly, label, fontsize=9.5, color=QUIET, ha="center")


ax.text(50, 115.5, "Multi-stage intrusion detection: benign traffic leaves at Stage 1,",
        ha="center", fontsize=13, fontweight="bold", color=INK)
ax.text(50, 112.3, "only attacks are classified further", ha="center", fontsize=13, fontweight="bold", color=INK)

# Input and preprocessing
box(10, 99.5, 54, 10, "Network traffic record", ["one flow (IoMT) or one traffic window (CIC-IoT, DataSense)"])
arrow(37, 99.5, 37, 95.6)
box(10, 79, 54, 16.6, "Preprocessing", [
    "leaking columns removed (IP, port, time, IAT)",
    "43 / 71 / 64 traffic features per dataset",
    "log(1 + x) + standard scaling for KNN and CNN"])
arrow(37, 79, 37, 77.0)

# Stage 1 decision
ax.add_patch(Polygon([(17, 68), (37, 76.8), (57, 68), (37, 59.2)], closed=True, facecolor="white", edgecolor=EDGE, lw=1.2))
ax.text(37, 70.2, "STAGE 1", ha="center", fontsize=11.5, fontweight="bold", color=INK)
ax.text(37, 66.6, "Benign or attack?", ha="center", fontsize=10, color=INK)
ax.text(37, 63.6, "2 classes", ha="center", fontsize=9, color=QUIET)
arrow(57, 68, 69.6, 68, "benign", ly=1.2)
box(70, 61.5, 27, 13, "Benign traffic", ["no alarm", "the pipeline ends here"], fill=GOOD_FILL)
arrow(37, 59.2, 37, 56.0, "attack", lx=5.5, ly=-0.4)

# Stage 2 and 3
box(10, 39, 54, 16.6, "STAGE 2: attack category", [
    "CIC-IoT-2023: 7  |  IoMT: 3  |  DataSense: 7 classes",
    "e.g. DDoS, DoS, Mirai, Recon, Spoofing,",
    "MQTT, Web attack, Brute force"])
arrow(37, 39, 37, 36.0)
box(10, 19, 54, 16.6, "STAGE 3: attack subtype", [
    "one model per category: only the subtypes",
    "of the category chosen in Stage 2",
    "e.g. DDoS → DDoS-SYN Flood, DDoS-UDP Flood ..."])
arrow(37, 19, 37, 16.0)

# Output
box(10, -1, 54, 16.6, "Alarm: category + subtype + reason", [
    "SHAP shows which features drove the decision,",
    "e.g. many SYN flags, no ACK, high packet rate",
    "→ DDoS-SYN Flood"], fill=ACCENT_FILL, edge=ACCENT, lw=2, ink_lines=3)

# Model panel, tied to all three stages by one dashed bracket
box(70, 24, 27, 30, "Models at every stage", [
    "KNN", "XGBoost", "1D-CNN", "",
    "trained separately per stage,", "compared by macro F1", "on the same test split"],
    fill=NOTE_FILL, title_size=10.5, ink_lines=3)
dash = dict(color=EDGE, lw=1, ls=(0, (3, 3)))
ax.plot([67, 67], [63.6, 27.3], **dash)
ax.plot([67, 47.6], [63.6, 63.6], **dash)   # lower-right edge of the Stage 1 diamond
ax.plot([67, 64.4], [47.3, 47.3], **dash)   # Stage 2
ax.plot([67, 64.4], [27.3, 27.3], **dash)   # Stage 3
ax.plot([67, 69.6], [39, 39], **dash)       # model panel

# Data use
box(70, -1, 27, 20, "Data use", [
    "train 70%: learning",
    "validation 10%: early stopping,",
    "choice of k",
    "test 20%: final scores only"], fill=NOTE_FILL, title_size=10, ink_lines=4)

FIGURES.mkdir(parents=True, exist_ok=True)
out = FIGURES / "multistage_flowchart.png"
fig.savefig(out, dpi=200, bbox_inches="tight", facecolor="white")
print(f"saved {out}")
