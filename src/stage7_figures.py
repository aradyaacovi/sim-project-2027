"""Stage 7 - graph of the comparison.

Run: python src/stage7_figures.py  ->  notes/stage7_figures/intervals.png
One panel per measure: the paired t interval of every pair of systems (joint 90%).
An interval that does not cross the dashed line at 0 is a significant difference.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from output_analysis import MEASURES
from alternatives import Comparison

OUT = os.path.join(os.path.dirname(__file__), "..", "notes", "stage7_figures")


def plot_intervals(comp, rows, path):
    fig, axes = plt.subplots(1, len(comp.measures), figsize=(14, 3.8))
    for ax, m in zip(axes, comp.measures):
        mine = [r for r in rows if r["measure"] == m]
        for y, r in enumerate(mine):
            color = "#257de0" if r["significant"] else "#9c9c9c"
            ax.plot([r["low"], r["high"]], [y, y], color=color, lw=3)
            ax.plot(r["mean"], y, "o", color="black", ms=4)
        ax.axvline(0, color="black", ls="--", lw=1)
        ax.set_yticks(range(len(mine)))
        ax.set_yticklabels([r["pair"] for r in mine], fontsize=8)
        ax.set_title(MEASURES[m], fontsize=10)
        ax.set_xlabel("difference (first - second)")
    fig.suptitle(f"Paired t intervals with CRN, n = {comp.n}, joint 90% "
                 f"(alpha_i = {comp.alpha_i:.4f})", fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    comp = Comparison()
    comp.plan()
    plot_intervals(comp, comp.intervals(), os.path.join(OUT, "intervals.png"))
    print("saved to", os.path.abspath(OUT))
