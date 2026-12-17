"""Stage 7 - improvement packages and their comparison (lectures 10 and 11).

Run from the project folder:  python src/alternatives.py

1. Each package is a Config with the changed values (the simulation code is the same).
2. Every system (current state and packages) runs with the same seeds: run i uses
   seed i*2+40 (run_day). These are common random numbers (CRN), so runs with the
   same i are paired.
3. Number of runs: every system must meet the same relative precision as the current
   state (gamma = 0.1, joint 90%, Bonferroni over the measures). The comparison uses the
   largest number needed, for all the systems, so that every run has a pair.
4. Comparison of all pairs (lecture 11): k systems give c = k(k-1)/2 comparisons.
   For each pair and each measure: paired t interval on Z_j = X_1j - X_2j (lecture 10).
   Bonferroni over all the intervals: alpha_i = alpha_T / (c * number of measures).
   If 0 is not in the interval, the difference is significant.
"""
import itertools
import numpy as np
from scipy import stats
from model import Config, SHORT, COMPLEX
from output_analysis import OutputAnalysis, MEASURES, half_width

ALPHA_COMPARISON = 0.10     # joint confidence 90% over all the comparisons together

# the improvements from the requirements: letter -> (what changes, cost per day in NIS)
IMPROVEMENTS = {
    "א": ("third technician in short repair (with breaks)", 240),
    "ב": ("third technician in complex repair (with breaks)", 300),
    "ג": ("second QA inspector, shared queue of 6", 220),
    "ד": ("QA queue of 12", 100),
    "ה": ("shipment every 30 minutes, from 30 to 480", 180),
    "ו": ("fast mode: short repair x0.8, first fail in short 0.25", 150),
    "ז": ("training: first fail short 0.05, complex 0.10", 180),
    "ח": ("urgent devices first in the repair queues", 60),
}

# the packages we chose (stage 7). The changed values follow the requirements table.
# With both fast mode and training (letters vav and zayin) the requirements set the
# first fail to 0.15 (short) and 0.10 (complex).
PACKAGES = {
    "Package 1": dict(
        letters=["ג", "ו", "ז"],
        changes=dict(n_qa=2, short_repair_factor=0.8,
                     p_fail_first={SHORT: 0.15, COMPLEX: 0.10})),
    "Package 2": dict(
        letters=["א", "ב", "ג"],
        changes=dict(n_short=3, n_complex=3, n_qa=2)),
}

# which measure is better when it is larger (for reading the intervals)
LARGER_IS_BETTER = {"net_profit": True, "mean_time_in_system": False, "on_time_rate": True}


def package_cost(letters):
    return sum(IMPROVEMENTS[letter][1] for letter in letters)


def package_config(name):
    """The Config of a package: its changed values plus its daily cost."""
    p = PACKAGES[name]
    return Config(**p["changes"], package_cost=package_cost(p["letters"]))


def check_rules():
    """Rules from the requirements: at least 2 packages, at least 2 improvements in each,
    each improvement once, at most 900 per day, and at least one package with fast mode."""
    assert len(PACKAGES) >= 2
    for p in PACKAGES.values():
        assert len(p["letters"]) >= 2 and len(set(p["letters"])) == len(p["letters"])
        assert package_cost(p["letters"]) <= 900
    assert any("ו" in p["letters"] for p in PACKAGES.values())


# ============================================================ paired t (lecture 10)
def paired_interval(x1, x2, alpha):
    """Z_j = X_1j - X_2j. Interval: Z(n) +- t_{n-1, 1-alpha/2} * S_Z(n) / sqrt(n)."""
    z = np.asarray(x1, dtype=float) - np.asarray(x2, dtype=float)
    n, mean, s = len(z), z.mean(), z.std(ddof=1)
    delta = half_width(s, n, alpha)
    return dict(n=n, mean=mean, s=s, delta=delta, low=mean - delta, high=mean + delta,
                significant=(mean - delta > 0) or (mean + delta < 0))


def chi2_normality(x, k=10, alpha=0.05):
    """Chi-square test that x is normal, as in stages 1 and 6: k equal-probability
    classes under N(X(n), S^2(n)) as in lecture 3, two estimated parameters, df = k - 2 - 1."""
    x = np.asarray(x, dtype=float)
    mu, sd = x.mean(), x.std(ddof=1)
    edges = stats.norm.ppf(np.arange(1, k) / k, mu, sd)
    observed = np.bincount(np.searchsorted(edges, x, side="right"), minlength=k)
    expected = len(x) / k
    statistic = float(np.sum((observed - expected) ** 2 / expected))
    critical = float(stats.chi2.ppf(1 - alpha, k - 3))
    return dict(statistic=statistic, critical=critical, normal=statistic <= critical)


# ============================================================ the experiment
class Comparison:
    """All the systems (current state first), their runs and the pairwise intervals."""

    def __init__(self, measures=MEASURES, alpha_total=ALPHA_COMPARISON):
        self.measures = list(measures)
        self.studies = {"Current state": OutputAnalysis(measures)}
        for name in PACKAGES:
            self.studies[name] = OutputAnalysis(measures, config=package_config(name))
        self.pairs = list(itertools.combinations(self.studies, 2))
        self.alpha_i = alpha_total / (len(self.pairs) * len(self.measures))   # Bonferroni
        self.n = None

    def plan(self):
        """Each system runs the lecture 9 algorithm on its own. Then all the systems
        are brought to the largest n, so every run i has its pair (CRN)."""
        needed = {}
        for name, study in self.studies.items():
            study.plan()
            needed[name] = len(study.runs)
        self.n = max(needed.values())
        for study in self.studies.values():
            study.run_until(self.n)
        return needed

    def intervals(self):
        """One row for every pair of systems and every measure."""
        rows = []
        for a, b in self.pairs:
            for m in self.measures:
                r = paired_interval(self.studies[a].values(m), self.studies[b].values(m),
                                    self.alpha_i)
                if not r["significant"]:
                    better = "no significant difference"
                else:
                    a_larger = r["mean"] > 0
                    better = a if a_larger == LARGER_IS_BETTER[m] else b
                rows.append(dict(pair=f"{a} - {b}", measure=m, better=better, **r))
        return rows

    def difference_normality(self):
        """Chi-square normality of the differences Z_j of every pair and measure."""
        rows = []
        for a, b in self.pairs:
            for m in self.measures:
                z = self.studies[a].values(m) - self.studies[b].values(m)
                rows.append(dict(pair=f"{a} - {b}", measure=m, **chi2_normality(z)))
        return rows


def print_intervals(rows):
    print(f"  {'pair':<26}{'measure':<21}{'mean Z':>11}{'delta':>10}{'interval':>26}  result")
    for r in rows:
        interval = f"[{r['low']:.3f}, {r['high']:.3f}]"
        print(f"  {r['pair']:<26}{r['measure']:<21}{r['mean']:>11.3f}{r['delta']:>10.3f}"
              f"{interval:>26}  {r['better']}")


if __name__ == "__main__":
    check_rules()
    for name, p in PACKAGES.items():
        print(f"{name}: {' + '.join(p['letters'])}, cost {package_cost(p['letters'])} NIS per day")
    comp = Comparison()
    needed = comp.plan()
    print("\nRuns needed by each system (gamma 0.1, joint 90%):", needed)
    print(f"Common number of runs n = {comp.n}")
    print(f"alpha_i = {ALPHA_COMPARISON} / ({len(comp.pairs)} pairs x {len(comp.measures)} measures)"
          f" = {comp.alpha_i:.4f}\n")
    print("Means of each system:")
    for name, study in comp.studies.items():
        means = ", ".join(f"{m} {study.values(m).mean():.3f}" for m in comp.measures)
        print(f"  {name:<14} {means}")
    print("\nPaired t intervals (CRN), joint 90%:")
    print_intervals(comp.intervals())
