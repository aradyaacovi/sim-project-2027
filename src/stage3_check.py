"""Stage 3 - checks of the base classes against values computed by hand.

Run from the project folder:  python src/stage3_check.py
Main check: the single-server bank example of lecture 6 (video 76), run by hand
with DeviceQueue and Worker. The lecture table gives at T = 8.6:
    area Q = 9.9, area B = 7.7, total delay = 5.7.
"""
import sys
sys.path.insert(0, "src")
from model import (Config, Customer, Device, Worker, Technician, DeviceQueue, Station,
                   EventCalendar, Metrics, PRIVATE, STORE, REGULAR, URGENT)

TOL = 1e-9


def make_device(serial, time=0.0, service=REGULAR, device_type="speaker"):
    config = Config()
    if service == STORE:
        return Device(serial, STORE, device_type, time, config.due_minutes[STORE])
    customer = Customer(serial, service)
    device = Device(serial, PRIVATE, device_type, time, config.due_minutes[service], customer)
    customer.device = device
    return device


def check_lecture6_bank():
    """Arrivals 0.4 1.6 2.1 3.8 4.0 5.6 5.8 7.2, departures 2.4 3.1 3.3 4.9 8.6."""
    queue, server = DeviceQueue("bank"), Worker(1, "bank")
    c = {i: make_device(i) for i in range(1, 9)}

    def arrive(t, d):
        if server.is_free():
            server.start(d, t)
        else:
            queue.add(d, t)

    def depart(t):
        server.release(t)
        if not queue.is_empty():
            server.start(queue.pop(t), t)

    arrive(0.4, c[1]); arrive(1.6, c[2]); arrive(2.1, c[3])
    depart(2.4); depart(3.1); depart(3.3)
    arrive(3.8, c[4]); arrive(4.0, c[5]); depart(4.9)
    arrive(5.6, c[6]); arrive(5.8, c[7]); arrive(7.2, c[8]); depart(8.6)
    queue.update_area(8.6); server.update_area(8.6)

    assert abs(queue.area - 9.9) < TOL, queue.area
    assert abs(server.busy_area - 7.7) < TOL, server.busy_area
    assert abs(queue.total_wait - 5.7) < TOL, queue.total_wait
    print(f"lecture 6 bank: area Q = {queue.area:.1f} (9.9), area B = {server.busy_area:.1f} (7.7), "
          f"total delay = {queue.total_wait:.1f} (5.7)")
    print(f"   averages: Q = {queue.area / 8.6:.2f} (1.15), utilization = {server.busy_area / 8.6:.2f} (0.90)")


def check_event_order():
    """Same time 100: a closing-type event, a shipment, a renege, a crate, a private
    arrival and two service ends. Expected order by the requirements' rule:
    ends (serial 3 before 7) -> private -> crate -> renege -> shipment -> close."""
    cal = EventCalendar()
    d3, d7, d9 = make_device(3), make_device(7), make_device(9)
    cal.schedule(100, "close")
    cal.schedule(100, "shipment")
    cal.schedule(100, "intake_renege", device=d9)
    cal.schedule(100, "crate_arrival")
    cal.schedule(100, "private_arrival")
    cal.schedule(100, "repair_end", device=d7)
    cal.schedule(100, "qa_end", device=d3)
    cal.schedule(99.5, "packing_end", device=d9)
    order = [cal.next_event().kind for _ in range(len(cal))]
    expected = ["packing_end", "qa_end", "repair_end", "private_arrival", "crate_arrival",
                "intake_renege", "shipment", "close"]
    assert order == expected, order
    print("event order at equal times:", " -> ".join(order))


def check_queues_and_stations():
    # capacity 6 before QA
    qa_queue = DeviceQueue("qa", capacity=Config().qa_queue_capacity)
    for i in range(6):
        assert not qa_queue.is_full()
        qa_queue.add(make_device(i), 0)
    assert qa_queue.is_full() and len(qa_queue) == 6

    # urgent priority in a repair queue: R1 U2 R3 U4 -> U2 U4 R1 R3
    q = DeviceQueue("short", priority_urgent=True)
    for serial, service in [(1, REGULAR), (2, URGENT), (3, STORE), (4, URGENT)]:
        q.add(make_device(serial, service=service), 0)
    assert [d.serial for d in q.items] == [2, 4, 1, 3]
    fifo = DeviceQueue("short")
    for serial, service in [(1, REGULAR), (2, URGENT), (3, STORE), (4, URGENT)]:
        fifo.add(make_device(serial, service=service), 0)
    assert [d.serial for d in fifo.items] == [1, 2, 3, 4]

    # lowest free worker number; technicians that are blocked or on break are not free
    st = Station("short", 3, DeviceQueue("short"), Technician)
    assert st.free_worker().id == 1
    st.workers[0].blocked = True
    st.workers[1].on_break = True
    assert st.free_worker().id == 3
    st.workers[2].start(make_device(1), 0)
    assert st.free_worker() is None
    print("queues and stations: capacity 6, urgent priority [2, 4, 1, 3], lowest free worker - ok")


def check_device_and_config():
    reg, urg = make_device(1, 100, REGULAR), make_device(2, 100, URGENT)
    store = make_device(3, 30, STORE, "projector")
    assert (reg.due_time, urg.due_time, store.due_time) == (280, 200, 270)
    assert store.space == 2 and reg.space == 1 and store.service == STORE

    base = Config()
    assert abs(base.p_urgent - 0.245) < TOL
    package = Config(n_short=3, short_repair_factor=0.8, package_cost=240 + 150)
    assert package.n_short == 3 and base.n_short == 2       # the base is unchanged
    try:
        Config(n_shorts=3)
        raise AssertionError("a misspelled parameter must raise")
    except AttributeError:
        pass
    print("device due times 280 / 200 / 270, projector = 2 space units, Config changes - ok")


def check_metrics():
    """Hand example: 10 regular, 3 urgent, 12 store delivered; 2 late; 1 renege; 1 final
    failure. Revenue 10*160 + 3*230 + 12*140 = 3970. Costs 4500 + 600 (repair min.)
    = 5100. Penalties 2*20 + 20 + 60 = 120. Package 240. Net = 3970-5100-120-240 = -1490."""
    m = Metrics(Config(package_cost=240))
    m.add_revenue(10 * 160 + 3 * 230 + 12 * 140)
    m.add_cost(600)
    m.add_penalty(2 * 20 + 20 + 60)
    assert m.net_profit() == -1490, m.net_profit()
    print(f"metrics: net profit = {m.net_profit():.0f} (-1490)")


if __name__ == "__main__":
    check_lecture6_bank()
    check_event_order()
    check_queues_and_stations()
    check_device_and_config()
    check_metrics()
    print("all stage 3 checks passed")
