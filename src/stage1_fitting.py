"""Stage 1 - distribution fitting for diagnosis time and complex repair time.

Run from the project folder:  python src/stage1_fitting.py
Uses only methods from the course: histogram, MLE, chi-square GOF, adjusted KS.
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
    """mu_hat = sample mean, sigma_hat^2 = S^2(n) (the course KS table uses N(X_bar, S^2(n)))."""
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
                observed=observed.tolist(), expected=float(n / k))


# ---------- Kolmogorov-Smirnov with the adjusted statistic from the formula sheet ----------
def ks_test(x, cdf, kind):
    """kind = 'expo' : (sqrt(n)+0.26+0.5/sqrt(n)) * (D_n - 0.2/n), critical 1.094 at alpha 5%
       kind = 'normal': (sqrt(n)-0.01+0.85/sqrt(n)) * D_n,           critical 0.895 at alpha 5%"""
    xs = np.sort(x)
    n = len(xs)
    F = cdf(xs)
    i = np.arange(1, n + 1)
    d_plus = np.max(i / n - F)
    d_minus = np.max(F - (i - 1) / n)
    d = max(d_plus, d_minus)
    r = np.sqrt(n)
    if kind == "expo":
        stat, critical = (r + 0.26 + 0.5 / r) * (d - 0.2 / n), 1.094
    else:
        stat, critical = (r - 0.01 + 0.85 / r) * d, 0.895
    return dict(D=d, statistic=stat, critical=critical, reject=stat > critical)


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


def main():
    results = {}
    path = data_file()                          # upload once, used for both sheets
    # ---- diagnosis: exponential candidate ----
    x = load_column("Assessment Duration", path)
    lam = mle_exponential(x)
    cdf = lambda v: cdf_exponential(v, lam)
    results["diagnosis"] = dict(
        n=len(x), mean=x.mean(), std=x.std(ddof=1), lam=lam,
        chi2=chi_square_test(x, lambda p: -np.log(1 - p) / lam, cdf, 1, 10),
        ks=ks_test(x, cdf, "expo"))
    make_plots(x, "Diagnosis", cdf, lambda v: lam * np.exp(-lam * v),
               lambda p: -np.log(1 - p) / lam, f"Expo(lambda={lam:.4f})", "diagnosis_expo.png")
    # ---- complex repair: normal candidate ----
    y = load_column("Complex Repair Durations", path)
    mu, sd = mle_normal(y)
    cdf = lambda v: cdf_normal(v, mu, sd)
    results["complex"] = dict(
        n=len(y), mean=y.mean(), std=sd, mu=mu, sigma=sd,
        chi2=chi_square_test(y, lambda p: stats.norm.ppf(p, mu, sd), cdf, 2, 10),
        ks=ks_test(y, cdf, "normal"))
    make_plots(y, "Complex repair", cdf, lambda v: stats.norm.pdf(v, mu, sd),
               lambda p: stats.norm.ppf(p, mu, sd), f"N({mu:.2f}, {sd:.2f}^2)", "complex_normal.png")
    # ---- extra check: would a normal also fit the diagnosis data? (expected: no) ----
    m2, s2 = mle_normal(x)
    results["diagnosis_normal_check"] = ks_test(x, lambda v: cdf_normal(v, m2, s2), "normal")
    return results


if __name__ == "__main__":
    for k, v in main().items():
        print(k, v)
