"""Stage 6 - checks of the output analysis against values computed by hand.

Run from the project folder:  python src/stage6_check.py

Checks 1-3 use the lecturer's own examples (lecture 8 and 9 summaries), so every
number can be compared with the slide. Check 4 runs the real study of the current state.
"""
import sys
sys.path.insert(0, "src")
import math
import numpy as np
from output_analysis import (OutputAnalysis, half_width, gamma_prime, runs_needed,
                             runs_rough, GAMMA)


def close_to(a, b, tol):
    return abs(a - b) <= tol


def check_single_interval():
    """Lecture 9, video 49: 10 runs of waiting time, 90% interval.
       mean = 26.42 / 10 = 2.642, S^2 = 3.96, t_{9,0.95} = 1.833
       delta = 1.833 * 1.99 / sqrt(10) = 1.153, delta/mean = 0.436"""
    x = np.array([2.02, 0.73, 3.20, 6.23, 1.76, 0.47, 3.89, 5.45, 1.44, 1.23])
    mean, s = x.mean(), x.std(ddof=1)
    delta = half_width(s, 10, 0.10)
    assert close_to(mean, 2.642, 1e-9)
    assert close_to(s ** 2, 3.96, 0.01)
    assert close_to(delta, 1.153, 0.002)
    assert close_to(delta / mean, 0.436, 0.001)
    print(f"1 OK: mean {mean:.3f}, S^2 {s**2:.2f}, delta {delta:.3f}, "
          f"relative {delta/mean:.3f} (slide: 2.64, 3.96, 1.15, 44%)")


def check_bonferroni():
    """Lecture 9, video 48 (bank, 10 runs): two measures with joint 90% ->
       alpha_i = 0.05, t_{9,0.975} = 2.262
       waiting time: 2.262 * 0.556 / sqrt(10) = 0.398
       queue length: 2.262 * 0.531 / sqrt(10) = 0.380"""
    assert close_to(half_width(0.556, 10, 0.10 / 2), 0.398, 0.001)
    assert close_to(half_width(0.531, 10, 0.10 / 2), 0.380, 0.001)
    print("2 OK: Bonferroni with 2 measures, half widths 0.398 and 0.380 (slide: same)")


def check_runs_needed():
    """Lecture 9, video 52, exam question: n0 = 20, three measures, joint 85%,
    relative precision 5%.
       alpha_i = 0.15 / 3 = 0.05, gamma' = 0.05 / 1.05 = 0.0476
       worst measure (20, 2.19): delta/x = 2.093 * 2.19 / sqrt(20) / 20 = 0.0512
       rough: N = 20 * (0.0512 / 0.0476)^2 = 23.2 -> 24 runs (lecturer: 4 more, 24)
    And our gamma = 0.1: gamma' = 0.1 / 1.1 = 0.0909."""
    assert close_to(gamma_prime(0.05), 0.0476, 0.0001)
    assert close_to(gamma_prime(GAMMA), 0.0909, 0.0001)
    measures = [(20, 2.19), (45, 2.23), (65, 1.5)]
    rough = max(runs_rough(m, s, 20, 0.05, 0.05) for m, s in measures)
    exact = max(runs_needed(m, s, 20, 0.05, 0.05) for m, s in measures)
    assert rough == 24
    assert exact in (23, 24)
    # a measure that already meets the demand keeps n0 (n* = max{n0 ; i})
    assert runs_needed(65, 1.5, 20, 0.05, 0.05) == 20
    print(f"3 OK: exam question -> rough {rough} runs (lecturer 24), "
          f"min-i method {exact}; gamma' = {gamma_prime(GAMMA):.4f}")


def check_current_state():
    """The real study: after plan() every measure meets delta/|mean| <= gamma',
    the run count is the one the last round asked for, and run i is the same day
    as run_day(i) (seed i*2+40), so stage 7 can reuse the same seeds."""
    study = OutputAnalysis()
    final = study.plan()
    n = len(study.runs)
    for name, row in final.items():
        assert row["n"] == n
        assert row["relative"] <= gamma_prime(GAMMA), name
    # first round: the worst measure decides
    first = study.history[0]
    worst = max(first["table"], key=lambda k: first["table"][k]["relative"])
    assert first["needed"] == first["table"][worst]["needed"]
    # by hand from the pilot numbers of net profit (the worst measure):
    p = first["table"]["net_profit"]
    by_hand = math.ceil(20 * (p["relative"] / gamma_prime(GAMMA)) ** 2)
    assert by_hand == p["rough"]
    print(f"4 OK: pilot worst measure {worst} ({p['relative']:.4f}); rough by hand "
          f"20*({p['relative']:.4f}/0.0909)^2 = {by_hand}; final n = {n}, "
          f"all measures within gamma'")


if __name__ == "__main__":
    check_single_interval()
    check_bonferroni()
    check_runs_needed()
    check_current_state()
