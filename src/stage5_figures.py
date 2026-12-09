"""Stage 5 - a graph check of one real day (run 1, seed 42).

Run: python src/stage5_figures.py  ->  notes/stage5_figures/queues_run1.png
Top: number of devices waiting in the short repair, complex repair and QA queues.
Bottom: number of blocked technicians.
What we expect to see from the rules: the QA queue never goes above 6, and
technicians are blocked only while the QA queue is full.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from model import Config, SHORT, COMPLEX
from simulation import Simulation, QA, seed_for_run

OUT = os.path.join(os.path.dirname(__file__), "..", "notes", "stage5_figures")
COLORS = {SHORT: "#257de0", COMPLEX: "#f47230", QA: "#00b894"}
NAMES = {SHORT: "short repair queue", COMPLEX: "complex repair queue", QA: "QA queue"}


def record_day(run_number=1):
    """Run one day and keep the state after every event (step functions)."""
    np.random.seed(seed_for_run(run_number))
    sim = Simulation(Config())
    times, queues, blocked = [], {k: [] for k in NAMES}, []
    while True:
        event = sim.calendar.next_event()
        sim.now = event.time
        getattr(sim, event.kind)(event)
        times.append(sim.now)
        for k in NAMES:
            queues[k].append(len(sim.stations[k].queue))
        blocked.append(sum(t.blocked for p in (SHORT, COMPLEX) for t in sim.stations[p].workers))
        if event.kind == "close":
            break
    return np.array(times), queues, np.array(blocked)


def main():
    times, queues, blocked = record_day(1)
    # the rule we check with the graph
    full_when_blocked = all(q >= 6 for q, b in zip(queues[QA], blocked) if b > 0)
    assert max(queues[QA]) <= 6 and full_when_blocked

    os.makedirs(OUT, exist_ok=True)
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True,
                                   gridspec_kw={"height_ratios": [3, 1]})
    for k in NAMES:
        ax1.step(times, queues[k], where="post", color=COLORS[k], lw=2, label=NAMES[k])
        ax1.annotate(NAMES[k], (times[-1], queues[k][-1]), xytext=(6, 0),
                     textcoords="offset points", va="center", fontsize=9, color="#333333")
    ax1.axhline(6, color="#9c9c9c", lw=1, ls="--")
    ax1.text(110, 6.6, "QA queue capacity = 6", fontsize=9, color="#555555")
    ax1.set_ylabel("devices waiting")
    ax1.set_title("Run 1 (seed 42): queues before repair and QA", fontsize=12)
    ax2.step(times, blocked, where="post", color="#555555", lw=2)
    ax2.set_ylabel("blocked\ntechnicians")
    ax2.set_xlabel("minutes from opening")
    ax2.set_yticks(range(0, 5))
    for ax in (ax1, ax2):
        ax.grid(axis="y", color="#e6e6e6", lw=0.8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xlim(0, 480)
    fig.tight_layout()
    fig.subplots_adjust(right=0.85)
    fig.savefig(os.path.join(OUT, "queues_run1.png"), dpi=150)
    print("saved", os.path.abspath(os.path.join(OUT, "queues_run1.png")))
    print("check OK: QA queue max", max(queues[QA]), "; blocking only when the QA queue is full")


if __name__ == "__main__":
    main()
