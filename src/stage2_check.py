"""Stage 2 - check that every sampler produces its target distribution.

Run from the project folder:  python src/stage2_check.py
For each variable: 10,000 samples, sample mean vs the mean computed by hand,
chi-square goodness of fit at alpha 5% (all parameters known: dof = k - 1),
and a histogram against the theoretical density.
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

sys.path.insert(0, "src")
from sampler import Sampler, DIAGNOSIS_LAMBDA, COMPLEX_MU, COMPLEX_SIGMA, P_URGENT, \
    DEVICE_TYPES, DEVICE_PROBS, CRATE_SIZES, CRATE_PROBS

ALPHA = 0.05
N = 10_000
FIG_DIR = "notes/stage2_figures"


# ---------- theoretical CDFs and densities (written from the requirements) ----------
def cdf_short(x):
    x = np.asarray(x, dtype=float)
    return np.select([x < 4, x < 8, x < 12, x <= 16],
                     [0.0, (x - 4) ** 3 / 576, 1 / 9 + (x - 8) / 12,
                      4 / 9 + 5 / 9 * (1 - ((16 - x) / 4) ** 2)], 1.0)


def pdf_short(x):
    return np.select([(x >= 4) & (x < 8), (x >= 8) & (x < 12), (x >= 12) & (x <= 16)],
                     [(x - 4) ** 2 / 192, 1 / 12 + 0 * x, 5 * (16 - x) / 72], 0.0)


def cdf_qa(t):
    t = np.asarray(t, dtype=float)
    return np.select([t < 2, t < 4, t < 6, t <= 10],
                     [0.0, (t - 2) ** 3 / 16, 1 / 2 + (t - 4) / 8,
                      3 / 4 + 1 / 4 * (1 - ((10 - t) / 4) ** 2)], 1.0)


def pdf_qa(t):
    return np.select([(t >= 2) & (t < 4), (t >= 4) & (t < 6), (t >= 6) & (t <= 10)],
                     [3 * (t - 2) ** 2 / 16, 1 / 8 + 0 * t, (10 - t) / 32], 0.0)


def cdf_uniform(a, b):
    return lambda x: np.clip((np.asarray(x) - a) / (b - a), 0, 1)


def pdf_uniform(a, b):
    return lambda x: np.where((x >= a) & (x <= b), 1 / (b - a), 0.0)


def cdf_positive_normal(mu, s):
    p0 = stats.norm.cdf(0, mu, s)
    return lambda x: np.clip((stats.norm.cdf(x, mu, s) - p0) / (1 - p0), 0, 1)


# name, sampler method, cdf, pdf, plotting range, mean computed by hand
CONTINUOUS = [
    ("intake U(1,3)", "intake_time", cdf_uniform(1, 3), pdf_uniform(1, 3), (1, 3), 2.0),
    ("diagnosis Exp(0.2293)", "diagnosis_time",
     lambda x: 1 - np.exp(-DIAGNOSIS_LAMBDA * np.maximum(x, 0)),
     lambda x: DIAGNOSIS_LAMBDA * np.exp(-DIAGNOSIS_LAMBDA * x), (0, 25), 1 / DIAGNOSIS_LAMBDA),
    ("short repair f_R", "short_repair_time", cdf_short, pdf_short, (4, 16), 311 / 27),
    ("complex repair N(21.62,4.88)", "complex_repair_time",
     lambda x: stats.norm.cdf(x, COMPLEX_MU, COMPLEX_SIGMA),
     lambda x: stats.norm.pdf(x, COMPLEX_MU, COMPLEX_SIGMA), (5, 38), COMPLEX_MU),
    ("QA f_Q", "qa_time", cdf_qa, pdf_qa, (2, 10), 29 / 6),
    ("packing N(2.5,0.5) > 0", "packing_time", cdf_positive_normal(2.5, 0.5),
     lambda x: stats.norm.pdf(x, 2.5, 0.5), (0.5, 4.5), 2.5),
    ("pickup delay U(10,25)", "pickup_delay", cdf_uniform(10, 25), pdf_uniform(10, 25), (10, 25), 17.5),
    ("pickup service U(1,2.5)", "pickup_service_time", cdf_uniform(1, 2.5), pdf_uniform(1, 2.5),
     (1, 2.5), 1.75),
]


def chi_square(observed, expected, n_params=0):
    stat = np.sum((observed - expected) ** 2 / expected)
    dof = len(observed) - n_params - 1
    critical = stats.chi2.ppf(1 - ALPHA, dof)
    return stat, dof, critical


def check_continuous(x, cdf, lo, hi, k=20):
    """k equal-width classes on [lo, hi]; the outer classes are open to the tails."""
    edges = np.linspace(lo, hi, k + 1)
    inner = edges[1:-1]
    observed = np.bincount(np.searchsorted(inner, x), minlength=k)
    probs = np.diff(np.concatenate([[0.0], cdf(inner), [1.0]]))
    return chi_square(observed, len(x) * probs)


def main():
    np.random.seed(42)          # run 1 -> seed 1*2+40
    s = Sampler()
    rows = []
    fig, axes = plt.subplots(3, 4, figsize=(18, 11))
    axes = axes.ravel()

    for i, (name, method, cdf, pdf, (lo, hi), hand_mean) in enumerate(CONTINUOUS):
        x = np.array([getattr(s, method)() for _ in range(N)])
        stat, dof, crit = check_continuous(x, cdf, lo, hi)
        rows.append((name, hand_mean, x.mean(), stat, dof, crit, x.min()))
        grid = np.linspace(lo, hi, 400)
        axes[i].hist(x, bins=40, range=(lo, hi), density=True, color="#80CEED", edgecolor="black",
                     alpha=0.8, label="sampled")
        axes[i].plot(grid, pdf(grid), color="#E0457B", lw=2, label="theoretical f(x)")
        axes[i].set_title(name); axes[i].legend(fontsize=8)

    # ---------- discrete variables ----------
    discrete = [
        ("device type", "device_type", DEVICE_TYPES, DEVICE_PROBS),
        ("crate size", "crate_size", CRATE_SIZES, CRATE_PROBS),
        ("urgent (p=0.245)", "is_urgent", [False, True], [1 - P_URGENT, P_URGENT]),
    ]
    for j, (name, method, values, probs) in enumerate(discrete):
        draws = [getattr(s, method)() for _ in range(N)]
        observed = np.array([draws.count(v) for v in values])
        stat, dof, crit = chi_square(observed, N * np.array(probs))
        hand_mean = sum(v * p for v, p in zip(values, probs)) if name != "device type" else None
        rows.append((name, hand_mean, np.mean(draws) if hand_mean is not None else None,
                     stat, dof, crit, None))
        ax = axes[len(CONTINUOUS) + j]
        pos = np.arange(len(values))
        ax.bar(pos - 0.2, observed / N, 0.4, color="#80CEED", edgecolor="black", label="sampled")
        ax.bar(pos + 0.2, probs, 0.4, color="#E0457B", label="theoretical")
        ax.set_xticks(pos); ax.set_xticklabels([str(v) for v in values])
        ax.set_title(name); ax.legend(fontsize=8)

    # ---------- private arrivals: expected counts per segment ----------
    days = 2000
    counts = np.zeros((days, 3))
    for d in range(days):
        t = s.next_private_arrival(0.0)
        while t is not None:
            counts[d, 0 if t < 120 else 1 if t < 300 else 2] += 1
            t = s.next_private_arrival(t)
    expected = np.array([120 / 4, 180 / 3, 120 / 5])
    ax = axes[11]
    pos = np.arange(3)
    ax.bar(pos - 0.2, counts.mean(axis=0), 0.4, color="#80CEED", edgecolor="black", label="sampled mean")
    ax.bar(pos + 0.2, expected, 0.4, color="#E0457B", label="theoretical 30/60/24")
    ax.set_xticks(pos); ax.set_xticklabels(["[0,120)", "[120,300)", "[300,420)"])
    ax.set_title(f"private arrivals per segment ({days} days)"); ax.legend(fontsize=8)

    plt.tight_layout(); plt.savefig(f"{FIG_DIR}/samplers_vs_theory.png", dpi=110); plt.close()

    print(f"{'variable':32s} {'hand mean':>10s} {'sample':>8s} {'chi2':>7s} {'dof':>4s} {'crit':>7s}  result")
    for name, hm, sm, stat, dof, crit, mn in rows:
        hm_s = f"{hm:10.4f}" if hm is not None else " " * 10
        sm_s = f"{sm:8.4f}" if sm is not None else " " * 8
        print(f"{name:32s} {hm_s} {sm_s} {stat:7.2f} {dof:4d} {crit:7.2f}  "
              f"{'reject' if stat > crit else 'accept'}" + (f"  min={mn:.3f}" if mn is not None else ""))
    print("arrivals per segment, sample mean:", counts.mean(axis=0).round(2), "expected:", expected,
          "total:", counts.sum(axis=1).mean().round(2), "expected 114")
    return rows


class FixedSampler(Sampler):
    """Sampler fed with given u values, to compare against values computed by hand."""
    def __init__(self, us):
        self.us = list(us)

    def uniform01(self):
        return self.us.pop(0)


def hand_checks():
    """Each line: u values, method, value computed by hand in notes/stage_2.md."""
    cases = [
        ([0.5, 0.75], "short_repair_time", 14.0),            # piece 3: 16 - 4*sqrt(0.25)
        ([0.05, 0.125], "short_repair_time", 6.0),           # piece 1: 4 + 4*0.125^(1/3)
        ([0.3, 0.5], "qa_time", 3.5874),                     # piece 1: 2 + 2*0.5^(1/3)
        ([0.9, 0.75], "qa_time", 8.0),                       # piece 3: 10 - 4*sqrt(0.25)
        ([0.5], "diagnosis_time", np.log(2) / DIAGNOSIS_LAMBDA),   # median = 3.0229
        ([0.5], "crate_size", 4),                            # 0.15 < 0.5 <= 0.50
        ([1 - np.exp(-0.5), 0.0], "complex_repair_time", COMPLEX_MU + COMPLEX_SIGMA),  # y = 1
    ]
    print("hand checks:")
    for us, method, expected in cases:
        got = getattr(FixedSampler(us), method)()
        assert abs(got - expected) < 1e-3, (method, us, got, expected)
        print(f"  {method:20s} u={[round(u, 4) for u in us]} -> {got:.4f} (hand {expected:.4f})")


def repeated_check(n_seeds=100, n=2000):
    """At alpha 5% about 5 of 100 independent tests reject by chance even when the
    sampler is correct. Repeat the test over many seeds and count the rejections."""
    s = Sampler()
    print(f"\nrejections out of {n_seeds} seeds (n={n} each, expected about {ALPHA * n_seeds:.0f}):")
    for name, method, cdf, _, (lo, hi), _ in CONTINUOUS:
        rejections = 0
        for seed in range(n_seeds):
            np.random.seed(seed)
            x = np.array([getattr(s, method)() for _ in range(n)])
            stat, _, crit = check_continuous(x, cdf, lo, hi)
            rejections += stat > crit
        print(f"  {name:32s} {rejections}")


if __name__ == "__main__":
    hand_checks()
    main()
    repeated_check()
