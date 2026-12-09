"""Stage 4 - checks of the Event Graph against the code: python src/stage4_check.py

1. Forum rule: the event names in the Event Graph are exactly the names in
   EVENT_ORDER (model.py), no more and no less.
2. Lecture 6 ("make sure events reach the calendar - not in the calendar, does not
   exist"): every event can be reached from the initial events by the arrows.
3. Only 'close' ends the run, so it must have no outgoing arrow.
"""
from model import EVENT_ORDER
from stage4_diagrams import INIT, BOLD, THIN, event_names

# 1. same names
drawn, code = event_names(), set(EVENT_ORDER)
print("in graph, not in code:", sorted(drawn - code))
print("in code, not in graph:", sorted(code - drawn))
assert drawn == code, "Event Graph names differ from EVENT_ORDER"
print(f"1. OK: {len(code)} events, same names in the graph and in EVENT_ORDER")

# 2. reachable from the initial events (search on the arrows)
arrows = {}
for a, b, _ in BOLD + THIN:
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
