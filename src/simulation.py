"""Stage 5 - the event logic of the current state (one working day = one run).

Built from the stage 4 diagrams (notes/stage4_figures):
    main_loop.png         -> Simulation.run()
    event_graph.png       -> one method per event, with the same name as in EVENT_ORDER
    flow_*.png            -> private_arrival, repair_end, qa_end, start_service

The file follows the five sub-stages of stage 5:
    5a  intake and diagnosis       private_arrival, crate_arrival, intake_renege,
                                   start_service, intake_end, diagnosis_end
    5b  repair, blocking, breaks   repair_end, break_end, unblock_technicians
    5c  quality check              qa_end
    5d  packing, pickup, shipping  packing_end, pickup_arrival, pickup_renege,
                                   delivery_end, shipment
    5e  closing, money, measures   close, report

Every event routine works in the order taught in lecture 7: first schedule the
next event of the same kind (if there is one), then update the summers (areas),
and only then change the state.
"""
import numpy as np
from model import (Config, Customer, Device, Technician, DeviceQueue, Station,
                   EventCalendar, Metrics, PRIVATE, STORE, REGULAR, URGENT, SHORT, COMPLEX)
from sampler import Sampler

# station names (start_service gets one of them as a parameter)
INTAKE, DIAGNOSIS, QA, PACKING, DELIVERY = "intake", "diagnosis", "qa", "packing", "delivery"
STATIONS = [INTAKE, DIAGNOSIS, SHORT, COMPLEX, QA, PACKING, DELIVERY]

# the event that ends the service at each station
END_EVENT = {INTAKE: "intake_end", DIAGNOSIS: "diagnosis_end", SHORT: "repair_end",
             COMPLEX: "repair_end", QA: "qa_end", PACKING: "packing_end",
             DELIVERY: "delivery_end"}

# device status, used at closing to sort out unfinished work
WAITING_INTAKE, IN_LAB, RENEGED, FAILED = "waiting_intake", "in_lab", "reneged", "failed"
WAITING_PICKUP, WAITING_TRUCK, DELIVERED = "waiting_pickup", "waiting_truck", "delivered"


def seed_for_run(run_number):
    """Project rule: run number i uses the seed i*2+40 (same seed for every alternative)."""
    return run_number * 2 + 40


def run_day(run_number, config=None):
    """One replication: set the seed of run i, simulate one day, return the report."""
    np.random.seed(seed_for_run(run_number))
    return Simulation(config or Config()).run()


class Simulation:
    """One day in the lab. Clock, calendar, state, summers (lecture 6, step 4)."""

    def __init__(self, config=None, sampler=None, trace=False):
        self.config = config or Config()
        self.sampler = sampler or Sampler()
        self.trace = trace                             # keep a log of handled events
        self.log = []
        self.initialize()

    # ================================================================ main loop
    def initialize(self):
        """Initialization routine: clock 0, empty queues, free workers, zero summers,
        and the first events in the calendar (the zigzag arrows of the event graph)."""
        c = self.config
        self.now = 0.0
        self.calendar = EventCalendar()
        self.metrics = Metrics(c)                      # fixed cost 4,500 is already in
        self.devices = []                              # every device that arrived today
        self.next_serial = 1
        self.next_customer_id = 1

        def queue(name, capacity=None, urgent_first=False):
            return DeviceQueue(name, capacity, priority_urgent=urgent_first)

        self.stations = {
            INTAKE: Station(INTAKE, c.n_intake, queue(INTAKE)),
            DIAGNOSIS: Station(DIAGNOSIS, c.n_diagnosis, queue(DIAGNOSIS)),
            SHORT: Station(SHORT, c.n_short, queue(SHORT, None, c.urgent_first_in_repair),
                           Technician),
            COMPLEX: Station(COMPLEX, c.n_complex, queue(COMPLEX, None, c.urgent_first_in_repair),
                             Technician),
            QA: Station(QA, c.n_qa, queue(QA, c.qa_queue_capacity)),
            PACKING: Station(PACKING, c.n_packing, queue(PACKING)),
            DELIVERY: Station(DELIVERY, c.n_delivery, queue(DELIVERY)),   # pickup queue
        }
        self.shipping_room = []                        # store devices waiting for a truck

        first = self.sampler.next_private_arrival(0.0)
        if first is not None:
            self.calendar.schedule(first, "private_arrival")
        self.calendar.schedule(c.crate_times[0], "crate_arrival")
        self.calendar.schedule(c.shipment_times[0], "shipment")
        self.calendar.schedule(c.close_time, "close")

    def run(self):
        """Main loop (main_loop.png): pop the smallest event, move the clock,
        call the routine with the same name as the event, stop after 'close'."""
        while True:
            event = self.calendar.next_event()
            self.now = event.time
            if self.trace:
                self.log.append(self.describe(event))
            getattr(self, event.kind)(event)           # e.g. "repair_end" -> self.repair_end
            if event.kind == "close":
                break
        return self.report()

    def schedule_start(self, station_name):
        """Dashed arrow of the event graph (immediate creation): start_service at this station, now."""
        self.calendar.schedule(self.now, "start_service", station=station_name)

    def describe(self, event):
        """One line of the trace, for checks and for the explanation."""
        text = f"{event.time:8.3f}  {event.kind:<16}"
        if event.device is not None:
            text += f" device {event.device.serial}"
        if event.station is not None:
            text += f" at {event.station}"
        return text

    # ================================================================ 5a: intake and diagnosis
    def new_device(self, source, customer=None, crate_id=None, index_in_crate=None):
        """A device gets its serial number when it arrives."""
        service = customer.service if customer else STORE
        device = Device(self.next_serial, source, self.sampler.device_type(), self.now,
                        self.config.due_minutes[service], customer, crate_id, index_in_crate)
        self.next_serial += 1
        device.status = WAITING_INTAKE
        self.devices.append(device)
        self.metrics.arrived[source] += 1
        return device

    def private_arrival(self, event):
        """flow_private_arrival.png"""
        # 1. next private customer (the sampler handles the segment borders and 420)
        nxt = self.sampler.next_private_arrival(self.now)
        if nxt is not None:
            self.calendar.schedule(nxt, "private_arrival")
        # 2. the customer and the device
        service = URGENT if self.sampler.is_urgent() else REGULAR
        customer = Customer(self.next_customer_id, service)
        self.next_customer_id += 1
        device = self.new_device(PRIVATE, customer)
        customer.device = device
        # 3. into the intake queue, patience 20 / 14 minutes, try to start intake now
        self.stations[INTAKE].queue.add(device, self.now)
        patience = self.config.intake_patience[service]
        self.calendar.schedule(self.now + patience, "intake_renege", device=device)
        self.schedule_start(INTAKE)

    def crate_arrival(self, event):
        """A crate of 3-6 store devices. They enter the intake queue by their number
        in the crate, and they never renege."""
        later = [t for t in self.config.crate_times if t > self.now]
        if later:
            self.calendar.schedule(later[0], "crate_arrival")
        crate_id = self.config.crate_times.index(self.now) + 1
        for index in range(1, self.sampler.crate_size() + 1):
            device = self.new_device(STORE, crate_id=crate_id, index_in_crate=index)
            self.stations[INTAKE].queue.add(device, self.now)
        self.schedule_start(INTAKE)

    def intake_renege(self, event):
        """Group 4, so a customer whose intake can start at the exact patience
        time is served first and stays."""
        device = event.device
        if device.intake_started:
            return                                     # intake already started, the customer stays
        self.stations[INTAKE].queue.remove(device, self.now)
        device.status = RENEGED
        device.finish_time = self.now
        self.metrics.reneged_intake += 1
        self.metrics.add_penalty(self.config.penalty_renege)

    def start_service(self, event):
        """flow_start_service.png. While there is a free worker (lowest number first)
        and a device in the queue, start a service. At QA, every service start frees
        a place in the queue, so devices of blocked technicians can move in."""
        if self.now >= self.config.close_time:
            return                                     # from 480 no new service starts
        station = self.stations[event.station]
        while True:
            worker = station.free_worker()
            if worker is None or station.queue.is_empty():
                break
            device = station.queue.pop(self.now)
            worker.start(device, self.now)
            self.begin_service(station.name, worker, device)
            if station.name == QA:
                self.unblock_technicians()

    def begin_service(self, name, worker, device):
        """Costs paid at the start of a service, then sample the duration and
        schedule the end event of the station (solid creation arrows out of start_service)."""
        c, s = self.config, self.sampler
        device.status = IN_LAB
        if name == INTAKE:
            device.intake_started = True
            duration = s.intake_time()
        elif name == DIAGNOSIS:
            duration = s.diagnosis_time()
        elif name in (SHORT, COMPLEX):
            if not device.parts_charged:               # parts only on the first repair
                self.metrics.add_cost(c.parts_cost[name])
                device.parts_charged = True
            duration = self.repair_time(name)
            if device.qa_checks > 0:                   # repeat repair after a failed check
                duration *= c.repeat_repair_factor
            worker.repair_start = self.now
        elif name == QA:
            duration = s.qa_time()
        elif name == PACKING:
            self.metrics.add_cost(c.packing_cost)
            duration = s.packing_time()
        else:                                          # DELIVERY
            device.customer.in_pickup_service = True   # from now the customer does not leave
            duration = s.pickup_service_time()
        self.calendar.schedule(self.now + duration, END_EVENT[name], device=device, worker=worker)

    def repair_time(self, path):
        if path == SHORT:
            return self.sampler.short_repair_time() * self.config.short_repair_factor
        return self.sampler.complex_repair_time()

    def move_to(self, device, station_name):
        """Zero transfer time: the device joins the next queue and we try to start there."""
        self.stations[station_name].queue.add(device, self.now)
        self.schedule_start(station_name)

    def intake_end(self, event):
        worker = event.worker
        device = worker.release(self.now)
        self.move_to(device, DIAGNOSIS)
        self.schedule_start(INTAKE)                    # the clerk is free again

    def diagnosis_end(self, event):
        """The repair path is drawn here, by the device type."""
        worker = event.worker
        device = worker.release(self.now)
        device.path = COMPLEX if self.sampler.is_complex_path(device.type) else SHORT
        self.move_to(device, device.path)
        self.schedule_start(DIAGNOSIS)

    # ================================================================ 5b: repair, blocking, breaks
    def repair_end(self, event):
        """flow_repair_end.png"""
        c = self.config
        tech = event.worker
        device = tech.release(self.now)
        self.charge_repair(tech)
        device.repair_end_time = self.now
        tech.repairs_done += 1                         # a repeat repair counts too
        qa = self.stations[QA]
        if qa.free_worker() is not None or len(qa.queue) < c.qa_queue_capacity:
            self.move_to(device, QA)
            self.after_repair(tech)
        else:
            # QA is busy and its queue is full: the device stays on the desk
            tech.blocked = True
            tech.device = device
            tech.blocked_since = self.now

    def charge_repair(self, tech):
        """2 NIS per actual repair minute (blocking and breaks are not repair time)."""
        minutes = min(self.now, self.config.close_time) - tech.repair_start
        self.metrics.repair_minutes += minutes
        self.metrics.add_cost(self.config.repair_cost_per_minute * minutes)
        tech.repair_start = None

    def after_repair(self, tech):
        """The device left the desk: a break after 6 repairs (not from 480),
        otherwise the technician takes the next device of the same path."""
        c = self.config
        if tech.repairs_done >= c.repairs_before_break and self.now < c.close_time:
            tech.on_break = True
            self.calendar.schedule(self.now + c.break_length, "break_end", worker=tech)
        else:
            self.schedule_start(tech.station)

    def unblock_technicians(self):
        """Called after a QA start freed a place. Blocked devices move in by the
        time their repair ended; on a tie, the lower serial number first."""
        qa_queue = self.stations[QA].queue
        while not qa_queue.is_full():
            blocked = [t for path in (SHORT, COMPLEX)
                       for t in self.stations[path].workers if t.blocked]
            if not blocked:
                break
            tech = min(blocked, key=lambda t: (t.device.repair_end_time, t.device.serial))
            device = tech.device
            tech.blocked, tech.device = False, None
            waited = self.now - tech.blocked_since
            tech.blocked_time += waited
            self.metrics.blocked_time += waited
            tech.blocked_since = None
            qa_queue.add(device, self.now)             # QA itself is busy right now
            self.after_repair(tech)

    def break_end(self, event):
        tech = event.worker
        tech.on_break = False
        tech.repairs_done = 0                          # the counter starts again
        self.schedule_start(tech.station)

    # ================================================================ 5c: quality check
    def qa_end(self, event):
        """flow_qa_end.png"""
        c = self.config
        tester = event.worker
        device = tester.release(self.now)
        device.qa_checks += 1
        first = device.qa_checks == 1
        p_fail = c.p_fail_first[device.path] if first else c.p_fail_second
        if not self.sampler.qa_fails(p_fail):
            self.move_to(device, PACKING)
        elif first:
            self.move_to(device, device.path)          # repeat repair, end of the same queue
        else:
            # second failure: recycled at once, no resource is used
            device.status = FAILED
            device.finish_time = self.now
            self.metrics.final_failures += 1
            self.metrics.add_penalty(c.penalty_final_fail)
        self.schedule_start(QA)                        # the tester is free again

    # ================================================================ 5d: packing, pickup, shipping
    def packing_end(self, event):
        worker = event.worker
        device = worker.release(self.now)
        device.packing_end_time = self.now
        if device.source == PRIVATE:
            # a message is sent; the customer comes after U(10, 25)
            device.status = WAITING_PICKUP
            self.calendar.schedule(self.now + self.sampler.pickup_delay(), "pickup_arrival",
                                   device=device)
        else:
            device.status = WAITING_TRUCK              # shipping room, no space limit
            self.shipping_room.append(device)
        self.schedule_start(PACKING)

    def pickup_arrival(self, event):
        """A new visit of the customer at the pickup desk, with 15 minutes of patience."""
        device = event.device
        customer = device.customer
        customer.pickup_visit += 1
        self.stations[DELIVERY].queue.add(device, self.now)
        self.calendar.schedule(self.now + self.config.pickup_patience, "pickup_renege",
                               device=device, visit=customer.pickup_visit)
        self.schedule_start(DELIVERY)

    def pickup_renege(self, event):
        """Ignored if it belongs to an older visit or the service already started."""
        device = event.device
        customer = device.customer
        if event.visit != customer.pickup_visit or customer.in_pickup_service:
            return
        self.stations[DELIVERY].queue.remove(device, self.now)
        # no penalty; the device stays in the lab and the customer comes back
        self.calendar.schedule(self.now + self.config.pickup_return_delay, "pickup_arrival",
                               device=device)

    def delivery_end(self, event):
        worker = event.worker
        device = worker.release(self.now)
        self.deliver(device)
        self.schedule_start(DELIVERY)

    def shipment(self, event):
        """Truck with 8 space units. Load by packing end order (tie: serial).
        A device that does not fit is skipped and keeps its place for next time."""
        later = [t for t in self.config.shipment_times if t > self.now]
        if later:
            self.calendar.schedule(later[0], "shipment")
        self.shipping_room.sort(key=lambda d: (d.packing_end_time, d.serial))
        space = self.config.truck_capacity
        loaded = []
        for device in self.shipping_room:
            if device.space <= space:
                loaded.append(device)
                space -= device.space
        for device in loaded:
            self.shipping_room.remove(device)
            self.deliver(device)                       # delivered when the truck leaves

    def deliver(self, device):
        """Successful delivery: revenue, and 20 NIS if after the promised time."""
        c, m = self.config, self.metrics
        device.status = DELIVERED
        device.finish_time = self.now
        m.delivered[device.service] += 1
        m.add_revenue(c.revenue[device.service])
        m.time_in_system.append(self.now - device.arrival_time)
        if self.now > device.due_time:
            m.delivered_late += 1
            m.add_penalty(c.penalty_late)

    # ================================================================ 5e: closing, money, measures
    def close(self, event):
        """Time 480, after every other event of 480 was handled (group 5)."""
        c, m = self.config, self.metrics
        # repairs still running: pay only the minutes done up to 480
        for path in (SHORT, COMPLEX):
            for tech in self.stations[path].workers:
                if tech.busy:
                    self.charge_repair(tech)
                if tech.blocked:
                    waited = self.now - tech.blocked_since
                    tech.blocked_time += waited
                    m.blocked_time += waited
        # last update of all areas (lecture 7: "last update at the end")
        for station in self.stations.values():
            station.queue.update_area(self.now)
            for worker in station.workers:
                worker.update_area(self.now)
        # unfinished work: everything not delivered, not reneged, not failed
        for device in self.devices:
            if device.status in (DELIVERED, RENEGED, FAILED):
                continue
            m.not_finished += 1
            if device.intake_started:
                m.add_penalty(c.penalty_not_finished)
            # still waiting for intake with patience not over: unfinished, no penalty

    def report(self):
        """Measures of one day (the report generator of the main loop)."""
        c, m = self.config, self.metrics
        T = c.close_time
        times = m.time_in_system
        delivered = m.total_delivered()
        out = {
            "net_profit": m.net_profit(),
            "revenue": m.revenue,
            "costs": m.costs,
            "penalties": m.penalties,
            "arrived": sum(m.arrived.values()),
            "arrived_private": m.arrived[PRIVATE],
            "arrived_store": m.arrived[STORE],
            "delivered": delivered,
            "delivered_late": m.delivered_late,
            "on_time_rate": (delivered - m.delivered_late) / delivered if delivered else 0.0,
            "reneged_intake": m.reneged_intake,
            "final_failures": m.final_failures,
            "not_finished": m.not_finished,
            "mean_time_in_system": sum(times) / len(times) if times else 0.0,
            "blocked_time": m.blocked_time,
            "repair_minutes": m.repair_minutes,
        }
        for name, station in self.stations.items():
            busy = sum(w.busy_area for w in station.workers)
            out[f"util_{name}"] = busy / (len(station.workers) * T)
            out[f"avg_queue_{name}"] = station.queue.area / T
        return out


if __name__ == "__main__":
    result = run_day(1)
    for key, value in result.items():
        print(f"{key:<22} {value:10.3f}" if isinstance(value, float) else f"{key:<22} {value:10}")
