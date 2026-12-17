"""Stage 6 - output analysis of the current state (lectures 8 and 9).

Run from the project folder:  python src/output_analysis.py

The lab is a terminating system: every run is one Thursday that starts empty at 0
and ends at closing (480). So there is no warm-up period (Welch is only for
non-terminating systems), and each run is an independent replication.

The algorithm from the end of lecture 9 (terminating system):
    1. run n0 replications, compute the mean and confidence interval of each measure
    2. check how many runs the precision demand needs
    3. run the extra replications
    4. compute the means and confidence intervals from all the runs
Several measures together: Bonferroni, alpha_i = alpha / k for each measure.
Relative precision gamma: compare delta / |mean| to gamma' = gamma / (1 + gamma).
"""
import math
import numpy as np
from scipy import stats
from model import Config
from simulation import run_day

N0 = 20                 # initial (pilot) replications
ALPHA_TOTAL = 0.10      # joint confidence 90% over all the measures
GAMMA = 0.10            # relative precision demanded for the current state
CHI2_ALPHA = 0.05       # normality check, same alpha as in stage 1
CHI2_CLASSES = 10       # equal-probability classes, as in stage 1

# the performance measures (keys of Simulation.report) and how they are shown.
# Chosen like the bank example of lecture 8: the goal of the organization (profit),
# a mean measure of service (time in system) and a proportion (on time).
MEASURES = {
    "net_profit": "Net daily profit (NIS)",
    "mean_time_in_system": "Mean time in system (min)",
    "on_time_rate": "Share of deliveries on time",
}


# ============================================================ formulas (lecture 9)
def half_width(s, n, alpha):
    """delta(alpha, n) = t_{n-1, 1-alpha/2} * S(n) / sqrt(n)"""
    return stats.t.ppf(1 - alpha / 2, n - 1) * s / math.sqrt(n)


def gamma_prime(gamma):
    """The value to compare with when the precision is relative: gamma / (1 + gamma)."""
    return gamma / (1 + gamma)


def runs_needed(mean, s, n0, alpha, gamma):
    """Formula sheet, relative precision: the smallest i (not below n0) with
    t_{i-1, 1-alpha/2} * S(n0) / sqrt(i) / |X(n0)| <= gamma'.  n*(gamma) = max{n0 ; i}"""
    target = gamma_prime(gamma)
    i = n0
    while half_width(s, i, alpha) / abs(mean) > target:
        i += 1
    return i


def runs_rough(mean, s, n0, alpha, gamma):
    """Rough approximation from the formula sheet: N = n0 * (h0 / h)^2,
    with h0 = delta/|mean| found now and h = gamma' demanded. Rounded up."""
    found = half_width(s, n0, alpha) / abs(mean)
    wanted = gamma_prime(gamma)
    if found <= wanted:
        return n0
    return math.ceil(n0 * (found / wanted) ** 2)


# ============================================================ the experiment
class OutputAnalysis:
    """Replications of one system (current state or a package) and their analysis.
    Run i always uses seed i*2+40 (run_day), so the same i means the same random
    numbers for every alternative in stage 7."""

    def __init__(self, measures=MEASURES, config=None, alpha_total=ALPHA_TOTAL,
                 gamma=GAMMA, n0=N0):
        self.measures = list(measures)
        self.config = config or Config()
        self.alpha_i = alpha_total / len(self.measures)        # Bonferroni
        self.gamma = gamma
        self.n0 = n0
        self.runs = []                                          # report of run 1, 2, ...
        self.history = []                                       # one line per round

    def run_until(self, n):
        """Add replications until there are n of them (runs len+1 .. n)."""
        for i in range(len(self.runs) + 1, n + 1):
            self.runs.append(run_day(i, self.config))

    def values(self, name):
        return np.array([r[name] for r in self.runs], dtype=float)

    def summary(self, name):
        """Mean, S, delta, relative precision and runs needed for one measure,
        from all the runs made so far."""
        x = self.values(name)
        n, mean, s = len(x), x.mean(), x.std(ddof=1)
        delta = half_width(s, n, self.alpha_i)
        return dict(n=n, mean=mean, s=s, delta=delta, low=mean - delta, high=mean + delta,
                    relative=delta / abs(mean), target=gamma_prime(self.gamma),
                    needed=runs_needed(mean, s, n, self.alpha_i, self.gamma),
                    rough=runs_rough(mean, s, n, self.alpha_i, self.gamma))

    def plan(self):
        """Lecture 9 algorithm. The measure with the largest delta/|mean| decides.
        If the demand still fails after the extra runs (S and the mean are only
        estimates), compute again from all the runs and add more."""
        self.run_until(self.n0)
        while True:
            table = {name: self.summary(name) for name in self.measures}
            needed = max(row["needed"] for row in table.values())
            self.history.append(dict(n=len(self.runs), needed=needed, table=table))
            if needed <= len(self.runs):
                return table
            self.run_until(needed)

    def normality(self, name, k=CHI2_CLASSES):
        """Chi-square test that the measure is normal (lecture 8: a measure that is
        not a mean must be checked before building a t interval). Equal-probability
        classes under N(mean, S^2), two estimated parameters, df = k - 2 - 1."""
        x = self.values(name)
        mu, sd = x.mean(), x.std(ddof=1)                        # N(X(n), S^2(n)), as in stage 1
        edges = stats.norm.ppf(np.arange(1, k) / k, mu, sd)
        observed = np.bincount(np.searchsorted(edges, x, side="right"), minlength=k)
        expected = len(x) / k
        statistic = float(np.sum((observed - expected) ** 2 / expected))
        dof = k - 2 - 1
        critical = float(stats.chi2.ppf(1 - CHI2_ALPHA, dof))
        return dict(statistic=statistic, dof=dof, critical=critical,
                    normal=statistic <= critical, observed=observed.tolist(),
                    expected=expected)


def print_table(table, title):
    print(title)
    print(f"  {'measure':<21}{'n':>5}{'mean':>11}{'S':>10}{'delta':>10}"
          f"{'delta/|x|':>11}{'gamma1':>9}{'needed':>8}{'rough':>7}")
    for name, r in table.items():
        print(f"  {name:<21}{r['n']:>5}{r['mean']:>11.3f}{r['s']:>10.3f}{r['delta']:>10.3f}"
              f"{r['relative']:>11.4f}{r['target']:>9.4f}{r['needed']:>8}{r['rough']:>7}")


if __name__ == "__main__":
    study = OutputAnalysis()
    final = study.plan()
    print(f"alpha_i = {ALPHA_TOTAL} / {len(MEASURES)} = {study.alpha_i:.4f}, "
          f"gamma' = {gamma_prime(GAMMA):.4f}\n")
    for step in study.history:
        print_table(step["table"], f"after {step['n']} runs  ->  runs needed {step['needed']}")
        print()
    print("Final confidence intervals (joint 90%):")
    for name, r in final.items():
        print(f"  {MEASURES[name]:<34} {r['mean']:10.3f} +- {r['delta']:.3f}  "
              f"[{r['low']:.3f}, {r['high']:.3f}]")
    print("\nNormality (chi-square, alpha 5%):")
    for name in MEASURES:
        t = study.normality(name)
        print(f"  {name:<21} chi2 = {t['statistic']:.2f}, critical = {t['critical']:.2f}, "
              f"df = {t['dof']}  ->  {'normal' if t['normal'] else 'NOT normal'}")
