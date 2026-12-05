"""Helper that records cleaning steps and writes a Markdown report."""
from datetime import datetime

import numpy as np
import pandas as pd


def md_table(df: pd.DataFrame) -> str:
    """Convert a DataFrame to a Markdown table (no extra dependency needed)."""
    cols = [str(c) for c in df.columns]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in df.itertuples(index=False):
        cells = [f"{v:,}" if isinstance(v, (int, np.integer)) and not isinstance(v, bool) else str(v) for v in row]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def dist_table(s: pd.Series, name: str) -> pd.DataFrame:
    """Class distribution table: class, count, percentage."""
    vc = s.value_counts()
    return pd.DataFrame({
        name: vc.index,
        "Count": [int(v) for v in vc.values],
        "Share (%)": [f"{100 * v / vc.sum():.2f}" for v in vc.values],
    })


class CleaningReport:
    def __init__(self, dataset_title: str, kind: str = "Cleaning Report"):
        self.title = dataset_title
        self.kind = kind
        self.parts = []
        self.steps = []

    def step(self, name: str, before: int, after: int, reason: str):
        """Record a row-removing step and print it."""
        self.steps.append((name, before, before - after, after, reason))
        print(f"[{name}] removed: {before - after:,}  remaining: {after:,}")

    def h2(self, text):
        self.parts.append(f"\n## {text}\n")

    def h3(self, text):
        self.parts.append(f"\n### {text}\n")

    def text(self, text):
        self.parts.append(text + "\n")

    def table(self, df):
        self.parts.append(md_table(df) + "\n")

    def bullets(self, items):
        self.parts.append("\n".join(f"- {i}" for i in items) + "\n")

    def steps_table(self):
        df = pd.DataFrame(self.steps, columns=["Step", "Before", "Removed", "After", "Reason"])
        return md_table(df)

    def save(self, path):
        head = [f"# {self.kind}: {self.title}\n",
                f"Generated: {datetime.now():%Y-%m-%d %H:%M}\n"]
        path.write_text("\n".join(head + self.parts), encoding="utf-8")
        print(f"Report: {path}")
