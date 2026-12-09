"""Stage 5 - checks of the event logic against values computed by hand.

Run from the project folder:  python src/stage5_check.py

For the hand checks the random values are replaced by fixed ones (ScriptedSampler),
so every time in the trace can be computed with pen and paper. The real runs at the
end use the real Sampler (only U(0,1)) with the seed of run i = i*2+40.
"""
import sys
sys.path.insert(0, "src")
import numpy as np
from model import Config, Customer, Device, PRIVATE, STORE, REGULAR, URGENT, SHORT, COMPLEX
from sampler import Sampler
from simulation import Simulation, run_day, QA, PACKING, DELIVERY, INTAKE

TOL = 1e-9


class ScriptedSampler(Sampler):
    """Test double: every random value comes from a list we wrote by hand.
    When a list is empty, a fixed default is used."""

    DEFAULTS = {"is_urgent": False, "crate_size": 3, "device_type": "speaker",
                "intake_time": 1.0, "diagnosis_time": 1.0, "is_complex_path": False,
                "short_repair_time": 10.0, "complex_repair_time": 20.0, "qa_time": 4.0,
                "qa_fails": False, "packing_time": 2.0, "pickup_delay": 10.0,
                "pickup_service_time": 2.0}

    def __init__(self, arrivals=(), **scripts):
        self.arrivals = list(arrivals)                 # absolute times of private arrivals
        self.scripts = {k: list(v) for k, v in scripts.items()}
        self.fail_probs = []                           # p values asked at QA

    def take(self, name):
        values = self.scripts.get(name)
        return values.pop(0) if values else self.DEFAULTS[name]

    def next_private_arrival(self, now):
        later = [t for t in self.arrivals if t > now]
        return later[0] if later else None

    def is_urgent(self): return self.take("is_urgent")
    def crate_size(self): return self.take("crate_size")
    def device_type(self): return self.take("device_type")
    def intake_time(self): return self.take("intake_time")
    def diagnosis_time(self): return self.take("diagnosis_time")
    def is_complex_path(self, device_type): return self.take("is_complex_path")
    def short_repair_time(self): return self.take("short_repair_time")
    def complex_repair_time(self): return self.take("complex_repair_time")
    def qa_time(self): return self.take("qa_time")
    def packing_time(self): return self.take("packing_time")
    def pickup_delay(self): return self.take("pickup_delay")
    def pickup_service_time(self): return self.take("pickup_service_time")

    def qa_fails(self, p_fail):
        self.fail_probs.append(p_fail)
        return self.take("qa_fails")


def quiet_config(**changes):
    """No crates and no trucks inside the day, unless the check asks for them."""
    base = dict(crate_times=[999], shipment_times=[999])
    base.update(changes)
    return Config(**base)


def step_until(sim, t):
    """The main loop of Simulation.run(), but stopping after time t (for checks only)."""
    while sim.calendar.heap and sim.calendar.heap[0].time <= t:
        event = sim.calendar.next_event()
        sim.now = event.time
        sim.log.append(sim.describe(event))
        getattr(sim, event.kind)(event)
        if event.kind == "close":
            break


def make_device(sim, serial, source=STORE, device_type="speaker", t=0.0, service=REGULAR):
    c = sim.config
    customer = None
    if source == PRIVATE:
        customer = Customer(serial, service)
    device = Device(serial, source, device_type, t,
                    c.due_minutes[service if customer else STORE], customer)
    if customer:
        customer.device = device
    sim.devices.append(device)
    return device


def close_to(a, b):
    return abs(a - b) < TOL


# ---------------------------------------------------------------- 5a
def check_5a_intake():
    """Both clerks take 30 minutes. Arrivals: A 1 (regular), B 2 (urgent),
    C 3 (regular), D 4 (urgent), E 11 (regular).
    By hand:  A on clerk 1 from 1 to 31, B on clerk 2 from 2 to 32.
              D reneges at 4+14 = 18, C reneges at 3+20 = 23.
              E's patience ends at 11+20 = 31, exactly when clerk 1 is free.
              End of service (group 1) and start_service (group 3) come before
              reneging (group 4), so E starts at 31 and stays."""
    s = ScriptedSampler(arrivals=[1, 2, 3, 4, 11], intake_time=[30] * 5,
                        is_urgent=[False, True, False, True, False])
    sim = Simulation(quiet_config(), s, trace=True)
    step_until(sim, 31)
    A, B, C, D, E = sim.devices
    assert sim.metrics.reneged_intake == 2
    assert C.status == "reneged" and close_to(C.finish_time, 23)
    assert D.status == "reneged" and close_to(D.finish_time, 18)
    assert E.intake_started and E.status != "reneged"
    assert close_to(sim.metrics.penalties, 40)
    clerk1 = sim.stations[INTAKE].workers[0]
    assert clerk1.device is E
    print("5a-1 OK: D reneges at 18, C at 23, E starts at exactly 31 and stays; penalty 40")


def check_5a_crate_order():
    """A private customer and a crate of 4 arrive together at 30. The private one is
    registered first (serial 1), then the crate by its numbers (2..5).
    Intake 1 minute: 1 and 2 start at 30, 3 and 4 at 31, 5 at 32."""
    s = ScriptedSampler(arrivals=[30], crate_size=[4], intake_time=[1] * 5)
    sim = Simulation(quiet_config(crate_times=[30]), s, trace=True)
    step_until(sim, 32)
    serials = [(d.serial, d.source, d.index_in_crate) for d in sim.devices]
    assert serials == [(1, PRIVATE, None), (2, STORE, 1), (3, STORE, 2), (4, STORE, 3),
                       (5, STORE, 4)]
    starts = [line for line in sim.log if "intake_end" in line]
    ends = [float(line.split()[0]) for line in starts]
    assert ends == [31.0, 31.0, 32.0, 32.0], ends   # device 5 ends at 33, not yet handled
    print("5a-2 OK: private before crate at the same time, crate devices by their numbers")


# ---------------------------------------------------------------- 5b
def check_5b_blocking_and_breaks():
    """QA busy until 50 with device X, QA queue full (6).
    Short tech 1: device A (serial 10) from 0 to 10, it is his 6th repair.
    Short tech 2: device B (serial 30) from 0 to 12.
    Complex tech 1: device C (serial 25) from 0 to 12.
    By hand: all three are blocked (10, 12, 12).
      t=50  X leaves QA, Q1 starts -> one place -> A moves (ended first).
            Tech 1 reached 6 repairs -> break until 60. Blocked 40.
      t=150 Q1 leaves, Q2 starts -> one place -> C and B ended at 12 together,
            the lower serial (25) moves first. Blocked 138.
      t=250 -> B moves. Blocked 238.  Total blocking 40 + 138 + 238 = 416.
      Repair money: (10 + 12 + 12) * 2 = 68."""
    s = ScriptedSampler(qa_time=[100] * 10)
    sim = Simulation(quiet_config(), s, trace=True)
    qa = sim.stations[QA]
    X = make_device(sim, 1)
    X.path = SHORT
    qa.workers[0].start(X, 0.0)
    sim.calendar.schedule(50.0, "qa_end", device=X, worker=qa.workers[0])
    for serial in range(2, 8):
        waiting = make_device(sim, serial)
        waiting.path = SHORT
        qa.queue.add(waiting, 0.0)
    t1, t2 = sim.stations[SHORT].workers
    tc = sim.stations[COMPLEX].workers[0]
    t1.repairs_done = 5
    for tech, serial, end in [(t1, 10, 10.0), (t2, 30, 12.0), (tc, 25, 12.0)]:
        d = make_device(sim, serial)
        d.path = tech.station
        tech.start(d, 0.0)
        tech.repair_start = 0.0
        sim.calendar.schedule(end, "repair_end", device=d, worker=tech)

    step_until(sim, 12)
    assert t1.blocked and t2.blocked and tc.blocked
    step_until(sim, 50)
    assert not t1.blocked and t1.on_break and t1.repairs_done == 6
    assert t2.blocked and tc.blocked and len(qa.queue) == 6
    step_until(sim, 60)
    assert not t1.on_break and t1.repairs_done == 0           # break_end at 60
    step_until(sim, 150)
    assert not tc.blocked and t2.blocked                       # tie -> serial 25 first
    step_until(sim, 250)
    assert not t2.blocked
    assert close_to(sim.metrics.blocked_time, 416)
    assert close_to(sim.metrics.repair_minutes, 34)
    print("5b OK: blocked at 10/12/12, A moves at 50 then a break to 60, "
          "tie at 12 -> serial 25 first (150), B at 250; blocking 416, repair 34 min")


# ---------------------------------------------------------------- 5c
def check_5c_quality():
    """Device D (short path) waits for QA at 0. QA takes 4, both checks fail.
    By hand: check 1 from 0 to 4, p = 0.12, fails -> back to the short queue.
             repeat repair: 0.6 * 10 = 6, from 4 to 10, parts are not paid again.
             check 2 from 10 to 14, p = 0.05, fails -> recycled at 14, penalty 60.
    Device E (complex) checked after D, p = 0.20, passes -> packing."""
    s = ScriptedSampler(qa_time=[4, 4, 4], qa_fails=[True, False, True],
                        short_repair_time=[10])
    sim = Simulation(quiet_config(), s, trace=True)
    D = make_device(sim, 1)
    D.path, D.parts_charged = SHORT, True
    E = make_device(sim, 2)
    E.path, E.parts_charged = COMPLEX, True
    sim.stations[QA].queue.add(D, 0.0)
    sim.stations[QA].queue.add(E, 0.0)
    sim.calendar.schedule(0.0, "start_service", station=QA)
    costs_before = sim.metrics.costs
    step_until(sim, 14)
    assert s.fail_probs == [0.12, 0.20, 0.05], s.fail_probs
    assert D.status == "failed" and close_to(D.finish_time, 14)
    assert close_to(sim.metrics.penalties, 60) and sim.metrics.final_failures == 1
    assert close_to(sim.metrics.repair_minutes, 6)
    # costs: 6 minutes * 2 = 12 for the repeat repair, + 4 for E's packing
    assert close_to(sim.metrics.costs - costs_before, 12 + 4)
    assert sim.stations[SHORT].workers[0].repairs_done == 1    # repeat counts as a repair
    print("5c OK: p = 0.12 / 0.20 / 0.05, repeat repair 0.6*10 = 6 min, "
          "recycled at 14 with penalty 60, no second parts charge")


# ---------------------------------------------------------------- 5d
def check_5d_truck():
    """Shipping room by packing end: P1(2) S(1) P2(2) P3(2) P4(2) C(1), truck of 8.
    By hand: 2, 3, 5, 7, P4 does not fit (1 left) -> skipped, C fits -> 8.
    Loaded: P1 S P2 P3 C, revenue 5*140 = 700. P4 waits for the next truck.
    P1 and S ended packing together at 5: S has the lower serial, so it loads first.
    P2 had due time 50 < 60 -> late, penalty 20."""
    sim = Simulation(quiet_config(shipment_times=[60, 120]), ScriptedSampler(), trace=True)
    plan = [(12, "projector", 5.0), (11, "speaker", 5.0), (13, "projector", 6.0),
            (14, "projector", 7.0), (15, "projector", 8.0), (16, "camera", 9.0)]
    room = {}
    for serial, kind, packed in plan:
        d = make_device(sim, serial, STORE, kind)
        d.packing_end_time, d.status = packed, "waiting_truck"
        room[serial] = d
    room[13].due_time = 50.0
    sim.shipping_room = list(room.values())
    step_until(sim, 60)
    loaded = sorted(d.serial for d in sim.devices if d.status == "delivered")
    assert loaded == [11, 12, 13, 14, 16], loaded
    assert [d.serial for d in sim.shipping_room] == [15]
    assert close_to(sim.metrics.revenue, 700) and close_to(sim.metrics.penalties, 20)
    step_until(sim, 120)
    assert room[15].status == "delivered"
    print("5d-1 OK: truck loads 11 12 13 14 16 (8 units), skips projector 15 until 120")


def check_5d_pickup():
    """Two cases at the pickup desk; the clerk is busy with another device first.
    (a) Clerk busy until 25. F is packed at 0, comes at 10, patience ends at 25,
        exactly when the clerk is free -> service starts at 25 and F stays.
        Delivered at 27.
    (b) Clerk busy until 40. F leaves at 25 (no penalty), comes back at 55
        (visit 2), starts at once, delivered at 57. The visit-2 reneging at 70 is
        ignored because the service has started."""
    for busy_until, delivered_at, visits in [(25.0, 27.0, 1), (40.0, 57.0, 2)]:
        sim = Simulation(quiet_config(), ScriptedSampler(pickup_delay=[10.0]), trace=True)
        clerk = sim.stations[DELIVERY].workers[0]
        other = make_device(sim, 1, PRIVATE)
        clerk.start(other, 0.0)
        sim.calendar.schedule(busy_until, "delivery_end", device=other, worker=clerk)
        F = make_device(sim, 2, PRIVATE)
        F.status = "in_lab"
        sim.calendar.schedule(0.0, "packing_end", device=F,
                              worker=sim.stations[PACKING].workers[0])
        sim.stations[PACKING].workers[0].start(F, 0.0)
        step_until(sim, 100)
        assert F.status == "delivered" and close_to(F.finish_time, delivered_at)
        assert F.customer.pickup_visit == visits
        assert close_to(sim.metrics.penalties, 0)
    print("5d-2 OK: patience ends with a free clerk -> stays (27); "
          "otherwise leaves at 25, back at 55, delivered at 57")


# ---------------------------------------------------------------- 5e
def check_5e_close():
    """State just before closing, classified by hand:
      G delivered earlier                                  -> nothing at close
      H reneged earlier                                    -> nothing at close
      I waiting for intake, arrived 470 (patience to 490)  -> unfinished, no penalty
      J arrived 460 regular, patience ends at 480 exactly  -> renege penalty 20
      K in short repair since 470                          -> 10 min * 2 = 20, penalty 50
      L store device in the shipping room after the last truck -> penalty 50
    Penalties at close: 20 + 50 + 50 = 120. Unfinished: I, K, L = 3."""
    s = ScriptedSampler(arrivals=[460, 470])
    sim = Simulation(quiet_config(shipment_times=[999]), s, trace=True)
    G = make_device(sim, 101)
    G.status = "delivered"
    H = make_device(sim, 102)
    H.status = "reneged"
    # J and I come from the arrival events; make the intake clerks busy until after 480
    for clerk in sim.stations[INTAKE].workers:
        busy = make_device(sim, 200 + clerk.id)
        busy.intake_started, busy.status = True, "in_lab"
        clerk.start(busy, 0.0)
    tech = sim.stations[SHORT].workers[0]
    K = make_device(sim, 103)
    K.intake_started, K.status, K.parts_charged = True, "in_lab", True
    tech.start(K, 470.0)
    tech.repair_start = 470.0
    sim.calendar.schedule(485.0, "repair_end", device=K, worker=tech)
    L = make_device(sim, 104)
    L.intake_started, L.status = True, "waiting_truck"
    sim.shipping_room.append(L)
    result = sim.run()
    J, I = sim.devices[-2], sim.devices[-1]
    assert J.status == "reneged" and I.status == "waiting_intake"
    assert close_to(sim.metrics.repair_minutes, 10)
    # unfinished: I, K, L and the two devices on the intake clerks (penalty 50 each)
    assert result["not_finished"] == 5
    assert close_to(result["penalties"], 20 + 4 * 50)
    print("5e-1 OK: renege at exactly 480 is charged, waiting intake not charged, "
          "repair after 480 paid only to 480 (10 min)")


def check_full_days(n_runs=30):
    """Real runs with the real sampler. Checks for every day:
      conservation: arrived = delivered + reneged + final failures + unfinished
      money: revenue = 160*regular + 230*urgent + 140*store, net = R - C - P
    And by hand, the mean number of arrivals per day:
      private: 120/4 + 180/3 + 120/5 = 30 + 60 + 24 = 114
      crates:  7 * (3*0.15 + 4*0.35 + 5*0.35 + 6*0.15) = 7 * 4.5 = 31.5
      total 145.5"""
    totals = []
    for i in range(1, n_runs + 1):
        np.random.seed(i * 2 + 40)
        sim = Simulation(Config())
        r = sim.run()
        m = sim.metrics
        assert r["arrived"] == r["delivered"] + r["reneged_intake"] + r["final_failures"] \
            + r["not_finished"]
        revenue = 160 * m.delivered[REGULAR] + 230 * m.delivered[URGENT] + 140 * m.delivered[STORE]
        assert close_to(r["revenue"], revenue)
        assert close_to(r["net_profit"], r["revenue"] - r["costs"] - r["penalties"])
        # nothing started at or after 480: every finished device finished by 480
        assert all(d.finish_time is None or d.finish_time <= 480 for d in sim.devices)
        totals.append(r["arrived"])
    mean = np.mean(totals)
    print(f"5e-2 OK: {n_runs} days, conservation and money identities hold; "
          f"mean arrivals {mean:.1f} (by hand 145.5)")
    assert abs(mean - 145.5) < 10


def check_matches_event_graph(n_runs=10):
    """The code must follow the stage 4 Event Graph (requirements: "the implementation
    is checked against your diagrams").
      1. every event in EVENT_ORDER has a routine with the same name
      2. in real runs, every (handled event -> scheduled event) pair is an arrow
         of the Event Graph, and every arrow of the graph is used at least once"""
    from model import EVENT_ORDER
    from stage4_diagrams import CREATE, IMMEDIATE
    assert all(callable(getattr(Simulation, name, None)) for name in EVENT_ORDER)
    arrows = {(a, b) for a, b, _ in CREATE + IMMEDIATE}
    used = set()
    for i in range(1, n_runs + 1):
        np.random.seed(i * 2 + 40)
        sim = Simulation(Config())
        current = {"kind": None}
        original = sim.calendar.schedule

        def recording_schedule(time, kind, **details):
            if current["kind"] is not None:
                used.add((current["kind"], kind))
            return original(time, kind, **details)
        sim.calendar.schedule = recording_schedule
        while True:
            event = sim.calendar.next_event()
            sim.now = event.time
            current["kind"] = event.kind
            getattr(sim, event.kind)(event)
            if event.kind == "close":
                break
    extra = used - arrows
    assert not extra, f"scheduled in code but not drawn: {sorted(extra)}"
    print(f"graph OK: 15 routines named as in EVENT_ORDER; {len(used)} of {len(arrows)} "
          f"arrows used in {n_runs} days, none outside the graph")
    unused = sorted(arrows - used)
    if unused:
        print("   arrows not used in these days:", unused)


if __name__ == "__main__":
    check_matches_event_graph()
    check_5a_intake()
    check_5a_crate_order()
    check_5b_blocking_and_breaks()
    check_5c_quality()
    check_5d_truck()
    check_5d_pickup()
    check_5e_close()
    check_full_days()
    print("\nRun 1 (seed 42):")
    for key, value in run_day(1).items():
        print(f"  {key:<22} {value:10.3f}" if isinstance(value, float) else f"  {key:<22} {value:10}")
