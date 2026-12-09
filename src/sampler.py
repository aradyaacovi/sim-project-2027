"""Stage 2 - sampling algorithms.

Every random value in the model is produced here, and every method uses only
np.random.random() (one U(0,1) number per call). No ready-made samplers.
Methods from the course: inverse transform (continuous and discrete),
composition, Box-Muller, and rejection (resample) for the positive normal.
The seed is set outside this class (np.random.seed(i*2+40) for run i).
"""
import numpy as np

GROUP_NUMBER = 29
P_URGENT = 0.20 + 0.005 * (GROUP_NUMBER % 20)      # r = 9 -> 0.245

# Stage 1 fits (maximum likelihood, accepted by chi-square and KS at alpha 5%)
DIAGNOSIS_LAMBDA = 0.2293                          # Exp, mean 4.36 minutes
COMPLEX_MU, COMPLEX_SIGMA = 21.62, 4.88            # Normal

# Private arrivals: (segment end, mean interarrival) - requirements, "private customers"
ARRIVAL_SEGMENTS = [(120, 4.0), (300, 3.0), (420, 5.0)]
LAST_ARRIVAL_TIME = 420

DEVICE_TYPES = ["speaker", "projector", "camera"]
DEVICE_PROBS = [0.50, 0.25, 0.25]
P_COMPLEX = {"speaker": 0.25, "projector": 0.50, "camera": 0.40}
CRATE_SIZES = [3, 4, 5, 6]
CRATE_PROBS = [0.15, 0.35, 0.35, 0.15]


class Sampler:
    """All sampling algorithms of the model, one method per random variable."""

    # ---------- basic building blocks ----------
    @staticmethod
    def uniform01():
        """The only source of randomness in the project."""
        return np.random.random()

    def uniform(self, a, b):
        """Continuous inverse transform: F(x) = (x-a)/(b-a)  ->  x = a + (b-a)u."""
        return a + (b - a) * self.uniform01()

    def exponential(self, mean):
        """Continuous inverse transform: F(x) = 1 - exp(-x/mean)  ->  x = -mean*ln(1-u)."""
        return -mean * np.log(1.0 - self.uniform01())

    def discrete(self, values, probs):
        """Discrete inverse transform: return the first x_i with u <= F(x_i)."""
        u = self.uniform01()
        cumulative = 0.0
        for value, p in zip(values, probs):
            cumulative += p
            if u <= cumulative:
                return value
        return values[-1]          # guard against rounding of the cumulative sum

    def bernoulli(self, p):
        """Discrete inverse transform with two values: True with probability p."""
        return self.uniform01() < p

    def standard_normal(self):
        """Box-Muller: x = sqrt(-2 ln u1) * cos(2 pi u2) ~ N(0,1).
        1-u1 is used inside the log so that u1 = 0 cannot give log(0)."""
        u1, u2 = self.uniform01(), self.uniform01()
        return np.sqrt(-2.0 * np.log(1.0 - u1)) * np.cos(2.0 * np.pi * u2)

    def normal(self, mu, sigma):
        """N(mu, sigma^2): sample y ~ N(0,1) and return mu + sigma*y."""
        return mu + sigma * self.standard_normal()

    def positive_normal(self, mu, sigma):
        """Normal conditioned on x > 0: resample until positive (never clip to 0)."""
        while True:
            x = self.normal(mu, sigma)
            if x > 0:
                return x

    # ---------- arrivals ----------
    def next_private_arrival(self, now):
        """Time of the next private customer after 'now', or None if none before 420.
        Exponential with the mean of the current segment. If the sampled time falls
        on or after the segment end, it is discarded and sampling restarts from the
        segment end with the next segment's mean."""
        t = now
        while t < LAST_ARRIVAL_TIME:
            end, mean = next((e, m) for e, m in ARRIVAL_SEGMENTS if t < e)
            candidate = t + self.exponential(mean)
            if candidate < end:
                return candidate
            t = end
        return None

    def is_urgent(self):
        """Private customer chooses urgent service with probability 0.245 (group 29)."""
        return self.bernoulli(P_URGENT)

    def crate_size(self):
        """Devices in a crate: 3/4/5/6 with probabilities 0.15/0.35/0.35/0.15."""
        return self.discrete(CRATE_SIZES, CRATE_PROBS)

    def device_type(self):
        """speaker 0.50, projector 0.25, camera 0.25 (independent of source)."""
        return self.discrete(DEVICE_TYPES, DEVICE_PROBS)

    # ---------- service times ----------
    def intake_time(self):
        """U(1, 3) minutes."""
        return self.uniform(1.0, 3.0)

    def diagnosis_time(self):
        """Exp(lambda = 0.2293) from stage 1, by inverse transform."""
        return self.exponential(1.0 / DIAGNOSIS_LAMBDA)

    def is_complex_path(self, device_type):
        """Repair path, drawn at the end of diagnosis by device type."""
        return self.bernoulli(P_COMPLEX[device_type])

    def short_repair_time(self):
        """Composition. f_R is a mixture of three pieces:
             [4,8)   (x-4)^2/192   weight 1/9   F1 = ((x-4)/4)^3     -> x = 4 + 4 u^(1/3)
             [8,12)  1/12          weight 1/3   uniform              -> x = 8 + 4u
             [12,16] 5(16-x)/72    weight 5/9   F3 = 1-((16-x)/4)^2  -> x = 16 - 4 sqrt(1-u)
           u1 chooses the piece, u2 samples inside it by inverse transform."""
        piece = self.discrete([1, 2, 3], [1 / 9, 3 / 9, 5 / 9])
        u = self.uniform01()
        if piece == 1:
            return 4.0 + 4.0 * u ** (1.0 / 3.0)
        if piece == 2:
            return 8.0 + 4.0 * u
        return 16.0 - 4.0 * np.sqrt(1.0 - u)

    def complex_repair_time(self):
        """N(21.62, 4.88^2) from stage 1, by Box-Muller.
        P(X <= 0) is about 5e-6, but a repair time must be positive, so the same
        resample rule as packing is used (assumption, pending approval - see notes/stage_2.md)."""
        return self.positive_normal(COMPLEX_MU, COMPLEX_SIGMA)

    def qa_time(self):
        """Composition. f_Q is a mixture of three pieces:
             [2,4)   3(t-2)^2/16  weight 1/2   F1 = ((t-2)/2)^3     -> t = 2 + 2 u^(1/3)
             [4,6)   1/8          weight 1/4   uniform              -> t = 4 + 2u
             [6,10]  (10-t)/32    weight 1/4   F3 = 1-((10-t)/4)^2  -> t = 10 - 4 sqrt(1-u)"""
        piece = self.discrete([1, 2, 3], [1 / 2, 1 / 4, 1 / 4])
        u = self.uniform01()
        if piece == 1:
            return 2.0 + 2.0 * u ** (1.0 / 3.0)
        if piece == 2:
            return 4.0 + 2.0 * u
        return 10.0 - 4.0 * np.sqrt(1.0 - u)

    def qa_fails(self, p_fail):
        """QA result; p_fail is 0.12 / 0.20 first check, 0.05 second (or a package value)."""
        return self.bernoulli(p_fail)

    def packing_time(self):
        """N(2.5, 0.5^2) conditioned on positive values (resample if <= 0)."""
        return self.positive_normal(2.5, 0.5)

    def pickup_delay(self):
        """Time from the message to the customer's arrival: U(10, 25)."""
        return self.uniform(10.0, 25.0)

    def pickup_service_time(self):
        """Handover service: U(1, 2.5)."""
        return self.uniform(1.0, 2.5)
