"""Synthetic single-sleeper quilt. Lengths in metres, acceleration in g.

This is an effective surface and motion model, not a fabric/contact solver.
Random numbers are paired across the three scenarios.
"""
from dataclasses import dataclass
import numpy as np

HZ = 25
X = np.array([-.27, -.09, .09, .27])
Y = np.array([.18, .48, .78])
POSES = ("仰卧", "左侧卧", "右侧卧", "俯卧")
KINDS = ("翻身", "局部动作", "拉被")
SCENARIOS = {"base": "正常覆盖", "shift": "仅横移", "loose": "仅松被",
             "slip": "横移且松被", "sym": "无左右线索"}
LAYOUTS = {4: [0, 1, 2, 3], 6: [1, 2, 5, 6, 9, 10],
           8: list(range(8)), 12: list(range(12))}

# Each row is one pose. Columns follow the chest, hip and knee sensors.
HEIGHT = np.array([[.216, .185, .124], [.308, .258, .181],
                   [.308, .258, .181], [.204, .207, .116]])
WIDTH = np.array([[.220, .194, .185], [.172, .158, .147],
                  [.172, .158, .147], [.224, .199, .183]])


@dataclass
class Subject:
    height: np.ndarray
    width: np.ndarray
    yaw: np.ndarray
    slope_bias: np.ndarray
    bias: np.ndarray
    breath_hz: float
    flex: float


def person(rng):
    # The subject also includes one installation, fixed throughout the night.
    scale = rng.uniform(.90, 1.10)
    return Subject(
        rng.uniform(.91, 1.09) * scale * rng.normal(1, .045, 3),
        scale * rng.normal(1, .05, 3),
        rng.normal(0, np.deg2rad(6), (3, 4)),
        rng.normal(0, .038, (2, 3, 4)),
        rng.normal(0, .008, (12, 3)),
        rng.uniform(.17, .32), rng.uniform(.05, .155))


def surface(p, labels, offset, wrinkles, shape, case):
    """Gravity resolved onto orthogonal material axes at 12 patch centres.
    Returns (N,12,3). A forward knee displacement is a hypothesis to test.
    """
    loose = case in ("loose", "slip")
    sign = np.array([0., 1., -1., 0.])[labels]
    if case == "sym":
        sign *= 0
    h = HEIGHT[labels] * p.height * (1 + .064 * shape[:, :3])
    w = WIDTH[labels] * p.width * (1 + .055 * shape[:, 3:6])
    # Less coupling and a wider bridge on a loose quilt.
    h *= .66 if loose else 1.
    w *= 1.12 if loose else 1.
    center = offset[:, None] + shape[:, 6:9] * [.027, .022, .054]
    center[:, 2] += sign * p.flex
    # Gaussian effective drape, differentiated across and along the quilt.
    dx = X - center[:, :, None]
    sigma = w[:, :, None]
    z = h[:, :, None] * np.exp(-.5 * (dx / sigma)**2)
    u = -dx * z / sigma**2
    v = np.gradient(z, Y, axis=1)
    tilt = wrinkles * (.139 if loose else .078) + p.slope_bias
    u += tilt[:, 0]
    v += tilt[:, 1]
    a = np.sqrt(1 + u*u)
    b = np.sqrt(1 + u*u + v*v)
    gx, gy, gz = u/a, v/(a*b), 1/b
    c, s = np.cos(p.yaw), np.sin(p.yaw)
    return np.stack((gx*c + gy*s, -gx*s + gy*c, gz), -1).reshape(-1, 12, 3)


def training_set(seed, subjects=80, per_person=80):
    rng = np.random.default_rng([seed, 11])
    signals, poses = [], []
    for _ in range(subjects):
        p = person(rng)
        n = per_person
        labels = np.arange(n) % 4
        g = surface(p, labels, rng.normal(0, .066, n),
                    rng.normal(size=(n, 2, 3, 4)), rng.normal(size=(n, 9)), "base")
        signals.append(g + p.bias + rng.normal(0, .002, g.shape))
        poses.append(labels)
    return np.concatenate(signals), np.concatenate(poses)


@dataclass(frozen=True)
class Event:
    start: int
    end: int  # exclusive
    kind: int
    before: int
    after: int

    @property
    def mid(self):
        return (self.start + self.end) / 2


def schedule(rng, seconds):
    events = []
    label = int(rng.integers(4))
    initial = label
    # Synthetic workload, NOT a physiological frequency estimate.
    t = 20 + int(rng.exponential(110))
    while t < seconds - 25:
        kind = int(rng.choice(3, p=[.24, .57, .19]))
        target = (label + int(rng.integers(1, 4))) % 4 if kind == 0 else label
        duration = int(rng.integers([2, 1, 1][kind], [7, 4, 5][kind]))
        events.append(Event(t, t + duration, kind, label, target))
        label = target
        t += duration + 20 + int(rng.exponential(110))
    return initial, events


def make_night(seed, subject, seconds, case):
    rng = np.random.default_rng([seed, 29, subject])
    p = person(rng)
    first, events = schedule(rng, seconds)
    n = len(events) + 1
    labels = np.array([first] + [e.after for e in events])
    shapes = rng.normal(size=(n, 9))
    folds = rng.normal(size=(n, 2, 3, 4))
    shifts = rng.normal(size=n)
    for i, e in enumerate(events, 1):
        # AR(1) continuity. Tugs translate the quilt without rotating the torso.
        for data, rho in ((shapes, [.16, .973, .996][e.kind]),
                          (folds, [.40, .961, .46][e.kind]),
                          (shifts, [.68, .993, .30][e.kind])):
            data[i] = rho * data[i-1] + np.sqrt(1 - rho*rho) * data[i]
    direction = rng.choice([-1, 1])
    offsets = .064 * shifts + direction * (.18 if case in ("shift", "slip") else 0.)
    states = surface(p, labels, offsets, folds, shapes, case)
    boundaries = np.array([0] + [e.end for e in events] + [seconds])
    truth = np.repeat(labels, np.diff(boundaries))
    for e in events:
        truth[e.start:e.end] = -1
    return p, states, events, truth


def simulate(seed, subject, seconds, case, capture=0):
    """Full-rate sampling in chunks, then sufficient statistics per second.

    State transitions are smooth rotations plus a common oscillatory burst
    and local flutter. No state labels are passed to the estimator.
    """
    p, states, events, truth = make_night(seed, subject, seconds, case)
    rng = np.random.default_rng([seed, 47, subject])
    noise = np.random.default_rng([seed, 53, subject])
    breath = rng.normal(size=(12, 3)) * np.repeat([.005, .002, .0005], 4)[:, None]
    breath = breath.astype('f')
    patches = []
    for i, e in enumerate(events):
        t = (np.arange((e.end-e.start)*HZ) + .5)[:, None, None] / HZ
        phase = t / (e.end-e.start)
        f = (1-np.cos(np.pi*phase)) / 2
        curved = states[i] * (1-f) + states[i+1] * f
        curved /= np.linalg.norm(curved, axis=2, keepdims=True)
        # Displacement-induced rotation and translation are lumped into a
        # decaying-window perturbation in g. Amplitude ranges overlap.
        row = int(rng.integers(3))
        strength = rng.uniform(*[(.043, .150), (.025, .130), (.038, .155)][e.kind])
        weights = np.ones((12, 1))
        if e.kind == 1:
            weights[:] = .12
            weights[4*row:4*row+4] = 1.
        if e.kind == 2:
            weights = np.tile(np.linspace(.35, 1., 4)[::rng.choice([-1, 1])], 3)[:, None]
        if case in ("loose", "slip") and e.kind != 2:
            strength *= .64
        wave = np.sin(2*np.pi*t*rng.uniform(.6, 2.2) + rng.uniform(0, 6.28, (1,3)))
        flutter = np.sin(2*np.pi*t*rng.uniform(2.3, 5.) + rng.uniform(0, 6.28, (12,3)))
        delta = np.sin(np.pi*phase) * strength * weights * (.8*wave + .5*flutter)
        patches.append((curved + delta).astype('f'))
    end = np.array([e.end for e in events])
    mu, var = np.empty((seconds, 12, 3), 'f'), np.empty((seconds, 12), 'f')
    raw = np.empty((min(capture, seconds)*HZ, 12, 3), 'f')
    static = (states + p.bias).astype('f')
    # Slow tension drift (interpolated every 45 s), plus unlabelled, short
    # local disturbances, e.g. a single patch brushing the fabric.
    drift = rng.normal(0, .013, (seconds//45 + 2, 12, 3)).astype('f')
    taps = [(int(rng.integers(seconds*HZ-12)), int(rng.integers(12)),
             rng.uniform(.035, .18)) for _ in range(int(seconds/180))]
    for start in range(0, seconds, 600):
        stop = min(start + 600, seconds)
        sec = np.arange(start, stop)
        idx = np.searchsorted(end, sec, side='right')
        values = np.repeat(static[idx], HZ, axis=0)
        for i in range(int(idx[0]), min(int(idx[-1]) + 1, len(events))):
            e = events[i]
            lo, hi = max(e.start, start), min(e.end, stop)
            if hi > lo:
                values[(lo-start)*HZ:(hi-start)*HZ] = (
                    patches[i][(lo-e.start)*HZ:(hi-e.start)*HZ] + p.bias)
        t = np.arange(start*HZ, stop*HZ)/HZ
        j = sec // 45
        frac = ((sec % 45)/45).astype('f')[:, None, None]
        shift = drift[j]*(1-frac) + drift[j+1]*frac
        values.reshape(-1, HZ, 12, 3)[:] += shift[:, None]
        for tick, node, amp in taps:
            lo, hi = max(tick, start*HZ), min(tick+12, stop*HZ)
            if hi > lo:
                values[lo-start*HZ:hi-start*HZ, node, 2] += amp * np.sin(
                    np.arange(lo-tick, hi-tick)*np.pi/3)
        values += np.sin(2*np.pi*p.breath_hz*t).astype('f')[:,None,None] * breath
        values += .003 * noise.standard_normal(values.shape, dtype='f')
        np.clip(values, -2, 8191/4096, out=values)
        values *= 4096
        np.rint(values, out=values)
        values /= 4096
        k = max(0, min(len(values), len(raw)-start*HZ))
        if k:
            raw[start*HZ:start*HZ+k] = values[:k]
        mu[start:stop], var[start:stop] = reduce_raw(values)
    return mu, var, events, truth, raw


def reduce_raw(values):
    v = values.reshape(-1, HZ, 12, 3)
    avg = v.mean(axis=1)
    return avg, np.square(v - avg[:, None]).sum(axis=3).mean(axis=1)
