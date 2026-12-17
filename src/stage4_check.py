"""Stage 4 - checks of the Event Graph against the code: python src/stage4_check.py

1. Forum rule: the event names in the Event Graph are exactly the names in
   EVENT_ORDER (model.py), no more and no less.
2. Lecture 6 ("make sure events reach the calendar - not in the calendar, does not
   exist"): every event can be reached from the initial events by the arrows.
3. Only 'close' ends the run, so it must have no outgoing arrow.
4. The code follows the graph (added after stage 5): in 20 simulated days, every
   time a routine schedules an event, that arrow is in the graph, and its kind
   matches: delay 0 -> dashed arrow (immediate), delay > 0 -> solid arrow.
"""
from collections import Counter
import numpy as np
from model import EVENT_ORDER
from stage4_diagrams import INIT, CREATE, IMMEDIATE, event_names
from simulation import Simulation, seed_for_run

# 1. same names
drawn, code = event_names(), set(EVENT_ORDER)
print("in graph, not in code:", sorted(drawn - code))
print("in code, not in graph:", sorted(code - drawn))
assert drawn == code, "Event Graph names differ from EVENT_ORDER"
print(f"1. OK: {len(code)} events, same names in the graph and in EVENT_ORDER")

# 2. reachable from the initial events (search on the arrows)
arrows = {}
for a, b, _ in CREATE + IMMEDIATE:
    arrows.setdefault(a, set()).add(b)
reached = {e for e, _ in INIT}
frontier = list(reached)
while frontier:
    e = frontier.pop()
    for nxt in arrows.get(e, ()):
        if nxt not in reached:
            reached.add(nxt)
            frontier.append(nxt)
assert reached == code, f"never scheduled: {sorted(code - reached)}"
print("2. OK: every event is reached from the initial events")

# 3. close is a sink
assert "close" not in arrows
print("3. OK: 'close' schedules nothing (end of the run)")

# 4. the code follows the graph
solid = {(a, b) for a, b, _ in CREATE}
dashed = {(a, b) for a, b, _ in IMMEDIATE}
used, wrong = Counter(), []
for run in range(1, 21):
    np.random.seed(seed_for_run(run))
    sim = Simulation()
    plain_schedule = sim.calendar.schedule
    current = [None]                                   # kind of the event being handled

    def watched_schedule(time, kind, **details):
        """Same as calendar.schedule, but records which arrow was used."""
        pair, delay = (current[0], kind), time - sim.now
        arrow = "dashed" if delay == 0 else "solid"
        used[(pair, arrow)] += 1
        if (arrow == "dashed" and pair not in dashed) or (arrow == "solid" and pair not in solid):
            wrong.append((run, pair, delay))
        return plain_schedule(time, kind, **details)

    sim.calendar.schedule = watched_schedule
    while True:                                        # the main loop of Simulation.run
        event = sim.calendar.next_event()
        sim.now, current[0] = event.time, event.kind
        getattr(sim, event.kind)(event)
        if event.kind == "close":
            break
assert not wrong, f"arrows not in the graph: {wrong[:5]}"
never = (solid | dashed) - {pair for pair, _ in used}
print(f"4. OK: {sum(used.values())} schedulings in 20 days, all on arrows of the graph"
      f" with the right kind; arrows never used: {sorted(never)}")

# 5. an arrow that never fires in normal days is still checked on purpose.
# pickup_renege -> pickup_arrival: with 15 minutes of patience the pickup desk almost
# never makes a customer wait that long (0 times in 338 days). With 1 minute of
# patience some customers must leave and come back 30 minutes later.
from model import Config
returns = 0
for run in range(1, 21):
    np.random.seed(seed_for_run(run))
    config = Config()
    config.pickup_patience = 1
    sim = Simulation(config)
    plain_schedule = sim.calendar.schedule

    def watch(time, kind, **details):
        """Counts pickup_arrival events scheduled by pickup_renege (the return visits)."""
        global returns
        if kind == "pickup_arrival" and current_kind[0] == "pickup_renege":
            returns += 1
        return plain_schedule(time, kind, **details)

    current_kind = [None]
    sim.calendar.schedule = watch
    while True:                                        # the main loop of Simulation.run
        event = sim.calendar.next_event()
        sim.now, current_kind[0] = event.time, event.kind
        getattr(sim, event.kind)(event)
        if event.kind == "close":
            break
assert returns > 0, "with 1 minute of patience nobody came back"
print(f"5. OK: with 1 minute of pickup patience, {returns} customers left and came back"
      f" 30 minutes later (arrow pickup_renege -> pickup_arrival)")
