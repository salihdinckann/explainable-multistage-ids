"""
Save every panel of a multi-panel matplotlib figure as its own image.

The report shows one dataset (or one model) per figure so that the text stays readable. Each panel is cut from the
drawn figure with its own axis labels, title and legend: a y-axis label or legend that exists only on the first panel
is copied to the others before cutting, and a figure-level legend is attached to every panel.
"""
from pathlib import Path

from matplotlib.transforms import Bbox

DPI = 230


def save_panels(fig, base, groups, pad=0.06):
    """groups: list of (label, [axes]) -> files <base>_<label>.png. Returns the written paths."""
    base = Path(base)
    all_axes = [ax for _, axs in groups for ax in axs]
    first = all_axes[0]
    ylab = first.get_ylabel()
    leg = first.get_legend()
    fig_leg = fig.legends[0] if fig.legends else None
    added = []
    # copy a y-label only from an axis in the same row (rows can measure different things)
    labelled = [a for a in all_axes if a.get_ylabel()]
    for ax in all_axes:
        if ax.get_ylabel() or ax.name == "polar":
            continue
        y0 = ax.get_position().y0
        same_row = [a for a in labelled if abs(a.get_position().y0 - y0) < 0.02]
        lab = same_row[0].get_ylabel() if same_row else None
        if lab:
            ax.set_ylabel(lab)
            ax.yaxis.set_tick_params(labelleft=True)
    for _, axs in groups:
        ax = axs[0]
        if ax.get_legend() is None:
            src = leg if leg is not None else fig_leg
            if src is not None:
                handles = getattr(src, "legend_handles", None) or getattr(src, "legendHandles", [])
                labels = [t.get_text() for t in src.get_texts()]
                added.append(ax.legend(handles, labels, fontsize=7.5, frameon=False,
                                       loc="best" if fig_leg is None else "lower left"))
    if fig_leg is not None:
        fig_leg.set_visible(False)
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    paths = []
    others = [a for a in fig.axes]
    hidden_text = [t for t in fig.texts if t.get_visible()]
    if fig._suptitle is not None and fig._suptitle.get_visible():
        hidden_text.append(fig._suptitle)
    for label, axs in groups:
        boxes = [ax.get_tightbbox(renderer) for ax in axs]
        bb = Bbox.union(boxes).transformed(fig.dpi_scale_trans.inverted())
        bb = Bbox.from_extents(bb.x0 - pad, bb.y0 - pad, bb.x1 + pad, bb.y1 + pad)
        # hide every other axis (and colorbars of others) so neighbours do not bleed into the crop
        keep = set(axs)  # colorbars inside this panel's box stay visible (centre test below)
        state = {a: a.get_visible() for a in others}
        for a in others:
            if a in keep:
                continue
            ab = a.get_tightbbox(renderer)
            if ab is None:
                continue
            ab = ab.transformed(fig.dpi_scale_trans.inverted())
            cx, cy = (ab.x0 + ab.x1) / 2, (ab.y0 + ab.y1) / 2
            inside = bb.x0 <= cx <= bb.x1 and bb.y0 <= cy <= bb.y1
            if not inside:
                a.set_visible(False)
        for t in hidden_text:
            t.set_visible(False)
        path = base.with_name(f"{base.stem}_{label}.png")
        fig.savefig(path, dpi=DPI, bbox_inches=bb, facecolor="white")
        paths.append(path)
        for a, v in state.items():
            a.set_visible(v)
        for t in hidden_text:
            t.set_visible(True)
    if fig_leg is not None:
        fig_leg.set_visible(True)
    for lg in added:
        lg.remove()
    return paths
