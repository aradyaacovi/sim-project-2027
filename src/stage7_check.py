"""Stage 7 - checks of the comparison.

Run from the project folder:  python src/stage7_check.py
"""
import numpy as np
from model import Config, SHORT, COMPLEX
from simulation import Simulation, run_day, seed_for_run, QA
from alternatives import (PACKAGES, IMPROVEMENTS, ALPHA_COMPARISON, package_cost, package_config,
                          check_rules, paired_interval, Comparison)


def check_paired_t_example():
    """Lecture 10 (video 57): two factory layouts, alpha 0.1, interval [1.65, 8.31]."""
    x1 = [115.45, 121.56, 123.43, 127.59, 128.45]
    x2 = [106.69, 117.47, 119.20, 127.61, 120.62]
    r = paired_interval(x1, x2, 0.10)
    assert abs(r["mean"] - 4.978) < 0.001          # Z(5) = 4.978
    assert abs(r["s"] - 3.4916) < 0.001            # S(5) = 3.4916
    assert round(r["low"], 2) == 1.65 and round(r["high"], 2) == 8.31
    assert r["significant"]
    print("1. paired t matches lecture 10: Z = 4.978, S = 3.4916, [1.65, 8.31]")


def check_packages():
    """Package rules and costs by hand, and that each Config holds the right values."""
    check_rules()
    assert package_cost(PACKAGES["Package 1"]["letters"]) == 220 + 150 + 180 == 550
    assert package_cost(PACKAGES["Package 2"]["letters"]) == 240 + 300 + 220 == 760
    c1, c2 = package_config("Package 1"), package_config("Package 2")
    assert (c1.n_qa, c1.short_repair_factor, c1.p_fail_first) == (2, 0.8, {SHORT: 0.15, COMPLEX: 0.10})
    assert (c1.n_short, c1.n_complex, c1.package_cost) == (2, 2, 550)
    assert (c2.n_short, c2.n_complex, c2.n_qa, c2.package_cost) == (3, 3, 2, 760)
    assert c2.short_repair_factor == 1.0 and c2.p_fail_first == {SHORT: 0.12, COMPLEX: 0.20}
    # the current state is unchanged
    c0 = Config()
    assert (c0.n_qa, c0.n_short, c0.n_complex, c0.package_cost) == (1, 2, 2, 0)
    print("2. packages: 550 and 760 NIS, each <= 900, ו in package 1, values as in the requirements")


def check_crn():
    """Same run number -> same seed -> the same day, for every system."""
    assert run_day(7) == run_day(7)
    assert run_day(7, package_config("Package 2")) == run_day(7, package_config("Package 2"))
    print("3. CRN: run i gives the same result every time (seed i*2+40)")


def check_two_inspectors(config, runs=20):
    """With two inspectors the shared QA queue still holds at most 6, and a technician
    is blocked only while the queue is full and both inspectors are busy."""
    for i in range(1, runs + 1):
        np.random.seed(seed_for_run(i))
        sim = Simulation(config)
        while True:
            event = sim.calendar.next_event()
            sim.now = event.time
            getattr(sim, event.kind)(event)
            qa = sim.stations[QA]
            assert len(qa.queue) <= config.qa_queue_capacity
            # check the state only after all the events of this moment were handled
            # (qa_end frees an inspector, start_service at the same time fills the place)
            same_moment = not sim.calendar.is_empty() and sim.calendar.heap[0].time == sim.now
            if same_moment or sim.now >= config.close_time:
                if event.kind == "close":
                    break
                continue
            if any(t.blocked for p in (SHORT, COMPLEX) for t in sim.stations[p].workers):
                assert len(qa.queue) >= config.qa_queue_capacity
                assert all(w.busy for w in qa.workers)
            if event.kind == "close":
                break
    print(f"4. two inspectors: QA queue <= 6 and blocking only when full ({runs} days)")


def check_comparison():
    """Bonferroni by hand and the common number of runs."""
    comp = Comparison()
    assert len(comp.pairs) == 3                                 # k = 3 -> k(k-1)/2 = 3
    assert abs(comp.alpha_i - ALPHA_COMPARISON / 9) < 1e-12          # 0.1 / (3 x 3) = 0.0111
    needed = comp.plan()
    assert comp.n == max(needed.values())
    assert all(len(s.runs) == comp.n for s in comp.studies.values())
    # current state after the comparison = the same runs as stage 6
    assert needed["Current state"] == 338
    rows = comp.intervals()
    assert len(rows) == 9
    print(f"5. 3 pairs x 3 measures = 9 intervals, alpha_i = {comp.alpha_i:.4f}, n = {comp.n}")
    return comp, rows


if __name__ == "__main__":
    check_paired_t_example()
    check_packages()
    check_crn()
    check_two_inspectors(package_config("Package 1"))
    check_two_inspectors(package_config("Package 2"))
    check_comparison()
    print("all checks passed")
