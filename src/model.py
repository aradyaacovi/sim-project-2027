"""Stage 3 - base classes of the model (structure only, no event logic yet).

Built by the five-step method of lecture 6, step 4 ("variables - what we must know"):
    entities  -> Device (one device = one entity), Customer (private owner)
    resources -> Worker, Technician (a worker with breaks and blocking), Station
    state     -> DeviceQueue (queue content), Worker.busy / blocked / on_break
    calendar  -> Event + EventCalendar (future events ordered by time, heapq)
    summers   -> Metrics (per-entity counters) and time-weighted areas (Q(t), B(t))
    constants -> Config (all numbers from the requirements, one object per alternative)
The event routines (stage 5) will use these classes; here they only hold state.
"""
import heapq
from sampler import P_URGENT

# ---------- names used in the whole model ----------
PRIVATE, STORE = "private", "store"                  # device source
REGULAR, URGENT = "regular", "urgent"                # private service type
SHORT, COMPLEX = "short", "complex"                  # repair path
SPACE_UNITS = {"speaker": 1, "projector": 2, "camera": 1}


class Config:
    """All constants of one alternative. Default values = the current state.
    An improvement package is a Config with some values changed (stage 7)."""

    def __init__(self, **changes):
        # time (minutes): open at 0, last arrival before 420, close at 480
        self.close_time = 480
        self.last_arrival_time = 420
        self.crate_times = [30, 90, 150, 210, 270, 330, 390]
        self.shipment_times = [60, 120, 180, 240, 300, 360, 420, 480]
        self.truck_capacity = 8                        # space units per departure

        # number of workers at each station
        self.n_intake = 2
        self.n_diagnosis = 2
        self.n_short = 2
        self.n_complex = 2
        self.n_qa = 1
        self.n_packing = 1
        self.n_delivery = 1
        self.qa_queue_capacity = 6                     # waiting places before QA

        # customers
        self.p_urgent = P_URGENT                       # 0.245 for group 29
        self.due_minutes = {REGULAR: 180, URGENT: 100, STORE: 240}
        self.intake_patience = {REGULAR: 20, URGENT: 14}
        self.pickup_patience = 15
        self.pickup_return_delay = 30

        # technician breaks
        self.repairs_before_break = 6
        self.break_length = 10

        # quality check and repeat repair
        self.p_fail_first = {SHORT: 0.12, COMPLEX: 0.20}
        self.p_fail_second = 0.05
        self.repeat_repair_factor = 0.6
        self.short_repair_factor = 1.0                 # 0.8 in "fast mode"
        self.urgent_first_in_repair = False            # True in "urgent priority"

        # money (NIS)
        self.revenue = {REGULAR: 160, URGENT: 230, STORE: 140}
        self.fixed_cost = 4500
        self.repair_cost_per_minute = 2
        self.parts_cost = {SHORT: 15, COMPLEX: 45}
        self.packing_cost = 4
        self.penalty_renege = 20
        self.penalty_final_fail = 60
        self.penalty_not_finished = 50
        self.penalty_late = 20
        self.package_cost = 0                          # daily cost of the package

        # apply the changes of an alternative, e.g. Config(n_short=3, package_cost=240)
        for name, value in changes.items():
            if not hasattr(self, name):
                raise AttributeError(f"Config has no parameter '{name}'")
            setattr(self, name, value)


class Customer:
    """A private customer: owner of one device. Stores do not have a Customer
    object, their devices go back by shipment."""

    def __init__(self, customer_id, service):
        self.id = customer_id
        self.service = service                         # REGULAR or URGENT
        self.device = None
        self.pickup_visit = 0                          # visit number at the pickup desk
        self.in_pickup_service = False                 # once started, never leaves


class Device:
    """The entity of the simulation. Gets a serial number on arrival."""

    def __init__(self, serial, source, device_type, arrival_time, due_minutes,
                 customer=None, crate_id=None, index_in_crate=None):
        self.serial = serial
        self.source = source                           # PRIVATE or STORE
        self.type = device_type                        # speaker / projector / camera
        self.arrival_time = arrival_time
        self.due_time = arrival_time + due_minutes     # 180 / 100 / 240 after arrival
        self.customer = customer                       # Customer, or None for store
        self.crate_id = crate_id
        self.index_in_crate = index_in_crate
        self.space = SPACE_UNITS[device_type]          # truck space units

        self.path = None                               # SHORT or COMPLEX, set after diagnosis
        self.qa_checks = 0                             # 0, 1 or 2 checks done
        self.parts_charged = False                     # parts are paid once only
        self.queue_entry_time = None                   # entry time to the current queue
        self.intake_started = False
        self.repair_end_time = None                    # used to order blocked devices
        self.packing_end_time = None                   # used to order truck loading
        self.status = "waiting_intake"
        self.finish_time = None

    @property
    def service(self):
        """Price class: REGULAR / URGENT for private devices, STORE for stores."""
        return self.customer.service if self.customer else STORE

    @property
    def is_urgent(self):
        return self.service == URGENT

    def __repr__(self):
        return f"Device({self.serial}, {self.source}, {self.type})"


class Worker:
    """A resource at one station. 'busy' is B(t) of lecture 6; its area gives
    the utilization."""

    def __init__(self, worker_id, station_name):
        self.id = worker_id
        self.station = station_name
        self.busy = False
        self.device = None
        self.busy_area = 0.0                           # integral of B(t)
        self.last_change = 0.0

    def update_area(self, now):
        """Add busy * (now - last change) to the area, like the summers of lecture 6."""
        self.busy_area += (1 if self.busy else 0) * (now - self.last_change)
        self.last_change = now

    def is_free(self):
        return not self.busy

    def start(self, device, now):
        self.update_area(now)
        self.busy, self.device = True, device

    def release(self, now):
        self.update_area(now)
        device = self.device
        self.busy, self.device = False, None
        return device


class Technician(Worker):
    """Repair worker: also counts repairs for the break rule and can be blocked
    (repair done, but QA queue full, so the device stays on the desk)."""

    def __init__(self, worker_id, station_name):
        super().__init__(worker_id, station_name)
        self.repairs_done = 0                          # reset at the end of a break
        self.blocked = False
        self.on_break = False
        self.blocked_since = None
        self.blocked_time = 0.0
        self.repair_start = None                       # to charge minutes up to 480

    def is_free(self):
        return not (self.busy or self.blocked or self.on_break)


class DeviceQueue:
    """FIFO queue with an optional capacity. Keeps the area under Q(t) and the
    total waiting time, as the summers of lecture 6.
    priority_urgent=True puts urgent devices before the others (package 'urgent priority');
    inside each level the entry order is kept."""

    def __init__(self, name, capacity=None, priority_urgent=False):
        self.name = name
        self.capacity = capacity
        self.priority_urgent = priority_urgent
        self.items = []
        self.area = 0.0                                # integral of Q(t)
        self.last_change = 0.0
        self.total_wait = 0.0
        self.served = 0

    def __len__(self):
        return len(self.items)

    def is_empty(self):
        return len(self.items) == 0

    def is_full(self):
        return self.capacity is not None and len(self.items) >= self.capacity

    def update_area(self, now):
        self.area += len(self.items) * (now - self.last_change)
        self.last_change = now

    def add(self, device, now):
        self.update_area(now)
        device.queue_entry_time = now
        if self.priority_urgent and device.is_urgent:
            # after the last urgent device already waiting
            position = sum(1 for d in self.items if d.is_urgent)
            self.items.insert(position, device)
        else:
            self.items.append(device)

    def pop(self, now):
        """First device in line; its waiting time goes to the summer."""
        self.update_area(now)
        device = self.items.pop(0)
        self.total_wait += now - device.queue_entry_time
        self.served += 1
        return device

    def remove(self, device, now):
        """Take out a device that leaves before service (intake reneging)."""
        self.update_area(now)
        self.items.remove(device)


class Station:
    """Workers with one shared queue (intake, diagnosis, short, complex, QA, ...)."""

    def __init__(self, name, n_workers, queue, worker_class=Worker):
        self.name = name
        self.workers = [worker_class(i + 1, name) for i in range(n_workers)]
        self.queue = queue

    def free_worker(self):
        """The free worker with the lowest number, or None (requirements rule)."""
        for worker in self.workers:                    # workers are kept in id order
            if worker.is_free():
                return worker
        return None


# ---------- events ----------
# Same-time order from the requirements ("important notes"):
#   1 service ends and breaks, 2 arrivals and pickup returns,
#   3 transfers and immediate service starts, 4 patience end and truck departure,
#   5 closing. Inside group 2 a private customer comes before a crate.
EVENT_ORDER = {
    "intake_end": (1, 0), "diagnosis_end": (1, 0), "repair_end": (1, 0),
    "break_end": (1, 0), "qa_end": (1, 0), "packing_end": (1, 0), "delivery_end": (1, 0),
    "private_arrival": (2, 0), "crate_arrival": (2, 1), "pickup_arrival": (2, 2),
    "start_service": (3, 0),
    "intake_renege": (4, 0), "pickup_renege": (4, 0), "shipment": (4, 1),
    "close": (5, 0),
}


class Event:
    """One entry of the calendar. Order: time, then group, then rank inside the
    group, then device serial, then insertion number (a fixed order for ties)."""

    def __init__(self, time, kind, device=None, worker=None, visit=None, station=None, seq=0):
        self.time = time
        self.kind = kind
        self.device = device
        self.worker = worker
        self.visit = visit                             # pickup visit, to ignore old reneging
        self.station = station                         # for start_service: which station
        group, rank = EVENT_ORDER[kind]
        serial = device.serial if device is not None else -1
        self.key = (time, group, rank, serial, seq)

    def __lt__(self, other):
        return self.key < other.key

    def __repr__(self):
        return f"Event({self.time:.2f}, {self.kind})"


class EventCalendar:
    """Future events list ("yoman") of lecture 6, kept as a heap."""

    def __init__(self):
        self.heap = []
        self.counter = 0                               # insertion number for ties

    def schedule(self, time, kind, **details):
        event = Event(time, kind, seq=self.counter, **details)
        self.counter += 1
        heapq.heappush(self.heap, event)
        return event

    def next_event(self):
        return heapq.heappop(self.heap)

    def is_empty(self):
        return len(self.heap) == 0

    def __len__(self):
        return len(self.heap)


class Metrics:
    """Summers of one run (one day). Money is kept in four totals so that
    net profit = revenue - costs - penalties - package cost."""

    def __init__(self, config):
        self.config = config
        self.arrived = {PRIVATE: 0, STORE: 0}
        self.reneged_intake = 0
        self.delivered = {REGULAR: 0, URGENT: 0, STORE: 0}
        self.delivered_late = 0
        self.final_failures = 0
        self.not_finished = 0
        self.time_in_system = []                       # per delivered device
        self.blocked_time = 0.0                        # total technician blocking minutes
        self.repair_minutes = 0.0                      # billed repair minutes (up to 480)
        self.revenue = 0.0
        self.costs = config.fixed_cost
        self.penalties = 0.0

    def add_revenue(self, amount):
        self.revenue += amount

    def add_cost(self, amount):
        self.costs += amount

    def add_penalty(self, amount):
        self.penalties += amount

    def net_profit(self):
        return self.revenue - self.costs - self.penalties - self.config.package_cost

    def total_delivered(self):
        return sum(self.delivered.values())
