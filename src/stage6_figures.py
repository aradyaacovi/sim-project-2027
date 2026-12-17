"""Stage 6 - graph checks of the output analysis.

Run: python src/stage6_figures.py  ->  notes/stage6_figures/
  precision_vs_n.png   delta/|mean| of each measure after n runs, with the line gamma'.
                       The curve must cross gamma' close to the number of runs we chose.
  measures_hist.png    histogram of each measure over all the runs, with the fitted
                       normal density (the picture behind the chi-square normality test).
"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats
from output_analysis import OutputAnalysis, MEASURES, GAMMA, gamma_prime, half_width

OUT = os.path.join(os.path.dirname(__file__), "..", "notes", "stage6_figures")
COLORS = ["#257de0", "#f47230", "#00b894"]


def precision_curve(study, name, start=5):
    x = study.values(name)
    ns = np.arange(start, len(x) + 1)
    rel = [half_width(x[:n].std(ddof=1), n, study.alpha_i) / abs(x[:n].mean()) for n in ns]
    return ns, np.array(rel)


def plot_precision(study):
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for color, name in zip(COLORS, study.measures):
        ns, rel = precision_curve(study, name)
        ax.plot(ns, rel, color=color, lw=1.6, label=MEASURES[name])
    ax.axhline(gamma_prime(GAMMA), color="black", ls="--", lw=1.2,
               label=f"gamma' = {GAMMA}/(1+{GAMMA}) = {gamma_prime(GAMMA):.4f}")
    for row, step in enumerate(study.history):
        ax.axvline(step["n"], color="gray", ls=":", lw=1)
        ax.text(step["n"], 0.52 - 0.05 * row, f" n = {step['n']}", color="gray", fontsize=9)
    ax.set_xlabel("number of runs n")
    ax.set_ylabel("relative precision  delta / |mean|")
    ax.set_ylim(0, 0.6)
    ax.set_title("Relative precision of each measure as runs are added (joint 90%, Bonferroni)")
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "precision_vs_n.png"), dpi=150)
    plt.close(fig)


def plot_histograms(study):
    fig, axes = plt.subplots(1, len(study.measures), figsize=(13, 4))
    for ax, color, name in zip(axes, COLORS, study.measures):
        x = study.values(name)
        mu, sd = x.mean(), x.std(ddof=1)
        ax.hist(x, bins=20, density=True, color=color, alpha=0.6, edgecolor="white")
        grid = np.linspace(x.min(), x.max(), 200)
        ax.plot(grid, stats.norm.pdf(grid, mu, sd), color="black", lw=1.4,
                label=f"N({mu:.2f}, {sd:.2f}^2)")
        test = study.normality(name)
        ax.set_title(f"{MEASURES[name]}\nchi2 = {test['statistic']:.2f} < {test['critical']:.2f}"
                     if test["normal"] else MEASURES[name], fontsize=10)
        ax.set_xlabel("value in one run (day)")
        ax.legend(fontsize=8)
    axes[0].set_ylabel("density")
    fig.suptitle(f"Current state, {len(study.runs)} runs", fontsize=11)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "measures_hist.png"), dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    study = OutputAnalysis()
    study.plan()
    plot_precision(study)
    plot_histograms(study)
    print("saved to", os.path.abspath(OUT))
