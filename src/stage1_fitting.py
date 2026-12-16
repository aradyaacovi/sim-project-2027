"""Stage 1 - distribution fitting for diagnosis time and complex repair time.

Run from the project folder:  python src/stage1_fitting.py
Uses only methods from the course: histogram, MLE, chi-square GOF
(with a bar chart of N_j vs n*p_j and the chi-square density with the rejection region).
"""
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

ALPHA = 0.05
DATA_FILE = "data/samples_for_simulation.xlsx"
FIG_DIR = "notes/stage1_figures"


def data_file():
    """Path of the Excel file. In Colab the grader uploads the original file
    (course forum rule: the data is never typed into the code)."""
    try:
        from google.colab import files          # exists only inside Colab
    except ImportError:
        return DATA_FILE                        # local run: the copy in data/
    uploaded = files.upload()                   # opens the upload dialog
    return next(iter(uploaded))


def load_column(sheet, path=None):
    """Read one sheet; the first cell is stored as text, so convert all to float."""
    df = pd.read_excel(path or DATA_FILE, sheet_name=sheet, header=None)
    values = pd.to_numeric(df.stack(), errors="coerce").dropna().to_numpy(dtype=float)
    assert len(values) == 80, f"expected 80 observations, got {len(values)}"
    return values


# ---------- maximum likelihood (closed forms from the lectures) ----------
def mle_exponential(x):
    """lambda_hat = 1 / sample mean."""
    return 1.0 / x.mean()


def mle_normal(x):
    """mu_hat = sample mean, sigma_hat^2 = S^2(n)."""
    return x.mean(), x.std(ddof=1)


# ---------- theoretical CDFs ----------
def cdf_exponential(x, lam):
    return 1.0 - np.exp(-lam * x)


def cdf_normal(x, mu, sigma):
    return stats.norm.cdf(x, mu, sigma)


# ---------- chi-square goodness of fit (equal-probability classes) ----------
def chi_square_test(x, inverse_cdf, cdf, n_params, k):
    """Classes with equal probability 1/k under the fitted distribution.
    Statistic: sum (N_j - n p_j)^2 / (n p_j), degrees of freedom k - s - 1."""
    n = len(x)
    edges = np.array([inverse_cdf(j / k) for j in range(1, k)])
    observed = np.bincount(np.searchsorted(edges, x), minlength=k)
    expected = np.full(k, n / k)
    stat = np.sum((observed - expected) ** 2 / expected)
    dof = k - n_params - 1
    critical = stats.chi2.ppf(1 - ALPHA, dof)
    return dict(statistic=stat, dof=dof, critical=critical, reject=stat > critical,
                observed=observed.tolist(), expected=float(n / k), edges=edges.tolist())


# ---------- plots ----------
def make_plots(x, name, cdf, pdf, ppf, label, fname):
    fig, ax = plt.subplots(1, 3, figsize=(15, 4.2))
    grid = np.linspace(0, x.max() * 1.05, 400)
    ax[0].hist(x, bins=12, density=True, color="#80CEED", edgecolor="black", alpha=0.8, label="data")
    ax[0].plot(grid, pdf(grid), color="#E0457B", lw=2, label=label)
    ax[0].set_title(f"{name}: histogram vs fitted density"); ax[0].legend()
    xs = np.sort(x)
    ax[1].step(xs, np.arange(1, len(xs) + 1) / len(xs), where="post", color="#4A90D9", label="empirical CDF")
    ax[1].plot(grid, cdf(grid), color="#E0457B", lw=2, label=label)
    ax[1].set_title("empirical CDF vs fitted CDF"); ax[1].legend()
    q = ppf((np.arange(1, len(xs) + 1) - 0.5) / len(xs))
    ax[2].scatter(q, xs, s=14, color="#4A90D9")
    lim = [min(q.min(), xs.min()), max(q.max(), xs.max())]
    ax[2].plot(lim, lim, color="#E0457B"); ax[2].set_title("QQ plot (theoretical vs sample)")
    plt.tight_layout(); plt.savefig(f"{FIG_DIR}/{fname}", dpi=130); plt.close()


def plot_chi_square(chi, name, low, fname):
    """Two panels from an existing chi_square_test result (nothing is recomputed):
    left  - observed N_j vs expected n*p_j in each equal-probability class,
    right - chi-square density with k-s-1 dof, rejection region, critical value, statistic.
    low is the lower end of the first class: "0" (exponential) or "-inf" (normal)."""
    fig, ax = plt.subplots(1, 2, figsize=(15, 4.6))
    k = len(chi["observed"])
    pos = np.arange(1, k + 1)
    # class labels from the edges: [0, a1), [a1, a2), ..., [a9, inf)
    left = [low] + [f"{e:.2f}" for e in chi["edges"]]
    right = [f"{e:.2f}" for e in chi["edges"]] + ["inf"]
    labels = [f"{j}\n[{a},\n{b})" for j, a, b in zip(pos, left, right)]
    w = 0.4
    bars = ax[0].bar(pos - w / 2, chi["observed"], w, color="#80CEED", edgecolor="black",
                     label="observed $N_j$")
    ax[0].bar(pos + w / 2, [chi["expected"]] * k, w, color="#E0457B", edgecolor="black", alpha=0.8,
              label=f"expected $n p_j$ = {chi['expected']:g}")
    ax[0].bar_label(bars, fontsize=8)
    ax[0].set_xticks(pos, labels, fontsize=8)
    ax[0].set_xlabel("class j and its limits [minutes]")
    ax[0].set_ylabel("number of observations")
    ax[0].set_ylim(0, max(max(chi["observed"]), chi["expected"]) + 5)
    ax[0].set_title(f"{name}: observed vs expected counts ({k} equal-probability classes)")
    ax[0].legend(loc="upper center", ncol=2)
    # chi-square density with dof = k - s - 1
    dof, crit, stat = chi["dof"], chi["critical"], chi["statistic"]
    grid = np.linspace(0, max(crit, stat) * 1.6, 500)
    dens = stats.chi2.pdf(grid, dof)
    ax[1].plot(grid, dens, color="#4A90D9", lw=2, label=f"chi-square density, {dof} dof")
    tail = grid >= crit
    ax[1].fill_between(grid[tail], dens[tail], color="#E0457B", alpha=0.35,
                       label=f"rejection region (alpha = {ALPHA:g})")
    ax[1].axvline(crit, color="#E0457B", lw=2, ls="--", label=f"critical value = {crit:.2f}")
    ax[1].axvline(stat, color="black", lw=2, label=f"test statistic = {stat:.2f}")
    ax[1].set_ylim(0, dens.max() * 1.15)
    ax[1].set_xlabel("chi-square value"); ax[1].set_ylabel("density")
    ax[1].set_title(f"{name}: chi-square test, {dof} degrees of freedom")
    ax[1].legend(loc="upper right")
    plt.tight_layout(); plt.savefig(f"{FIG_DIR}/{fname}", dpi=130); plt.close()


def main():
    results = {}
    path = data_file()                          # upload once, used for both sheets
    # ---- diagnosis: exponential candidate ----
    x = load_column("Assessment Duration", path)
    lam = mle_exponential(x)
    cdf = lambda v: cdf_exponential(v, lam)
    results["diagnosis"] = dict(
        n=len(x), mean=x.mean(), std=x.std(ddof=1), lam=lam,
        chi2=chi_square_test(x, lambda p: -np.log(1 - p) / lam, cdf, 1, 10))
    make_plots(x, "Diagnosis", cdf, lambda v: lam * np.exp(-lam * v),
               lambda p: -np.log(1 - p) / lam, f"Expo(lambda={lam:.4f})", "diagnosis_expo.png")
    plot_chi_square(results["diagnosis"]["chi2"], "Diagnosis", "0", "diagnosis_chi2.png")
    # ---- complex repair: normal candidate ----
    y = load_column("Complex Repair Durations", path)
    mu, sd = mle_normal(y)
    cdf = lambda v: cdf_normal(v, mu, sd)
    results["complex"] = dict(
        n=len(y), mean=y.mean(), std=sd, mu=mu, sigma=sd,
        chi2=chi_square_test(y, lambda p: stats.norm.ppf(p, mu, sd), cdf, 2, 10))
    make_plots(y, "Complex repair", cdf, lambda v: stats.norm.pdf(v, mu, sd),
               lambda p: stats.norm.ppf(p, mu, sd), f"N({mu:.2f}, {sd:.2f}^2)", "complex_normal.png")
    plot_chi_square(results["complex"]["chi2"], "Complex repair", "-inf", "complex_chi2.png")
    return results


if __name__ == "__main__":
    for k, v in main().items():
        print(k, v)
