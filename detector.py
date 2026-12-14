"""Estimator for real or synthetic 25 Hz signals. No ground truth inputs."""
from dataclasses import dataclass
import numpy as np
from quilt import LAYOUTS, X

EPOCH = 5
MOTION_G = .017
CHANGE_G = .12
MIN_ACTIVE = .036
RIDGE = 160.


def design(g, count):
    """Normalized gravity, row moments, profile slopes and interactions."""
    nodes = LAYOUTS[count]
    n = len(g)
    cols = 2 if count == 6 else 4
    x = X[np.array(nodes[:cols]) % 4] / .27
    v = g[:, nodes, :].astype(float)
    v /= np.maximum(np.linalg.norm(v, axis=2, keepdims=True), .1)
    u = v[:, :, 0].reshape(n, -1, cols)
    z = v[:, :, 2].reshape(n, -1, cols)
    energy = np.maximum(1-z, 0)
    center = (energy*x).sum(2) / (energy.sum(2) + .04)
    features = [v.reshape(n, -1), u.mean(2), np.abs(u).mean(2),
                (u*x).mean(2), center, z.min(2), z.mean(2)]
    if len(nodes) > cols:
        features.extend([np.diff(u.mean(2), axis=1), np.diff(center, axis=1)])
    return np.concatenate(features, axis=1)


def expand(x):
    i, j = np.triu_indices(x.shape[1])
    return np.column_stack([np.ones(len(x)), x, x[:, i]*x[:, j]])


def train(g, poses, count):
    # A second-order ridge classifier, compact enough for offline inference.
    x = design(g, count)
    mean, sd = x.mean(0), np.maximum(x.std(0), .04)
    x = (x-mean)/sd
    target = np.eye(4)[poses]
    # Also output a flat/side score (the sum of the two side outputs).
    target = np.column_stack([target, np.isin(poses, [1, 2])])
    size = 1 + x.shape[1] + x.shape[1]*(x.shape[1]+1)//2
    a = np.eye(size) * RIDGE
    a[0, 0] = 0
    b = np.zeros((size, 5))
    for k in range(0, len(x), 800):
        f = expand(x[k:k+800])
        a += f.T @ f
        b += f.T @ target[k:k+800]
    return dict(mean=mean, sd=sd, weights=np.linalg.solve(a, b), count=np.array(count))


def infer(g, model):
    x = design(g, int(model['count']))
    x = (x-model['mean'])/model['sd']
    s = np.vstack([expand(x[k:k+512]) @ model['weights'] for k in range(0,len(x),512)])
    return s[:, :4].argmax(1), (s[:, 4] >= .5).astype(int)


@dataclass
class Detection:
    start: int
    end: int
    delta: float
    peak: float
    turn: bool

    @property
    def mid(self):
        return (self.start+self.end)/2


def detect(mu, var, model):
    """Group high-energy seconds, then require lasting deformation.
    Offline. At least 5 s of post-event data needed to confirm a turn.
    """
    nodes = LAYOUTS[int(model['count'])]
    energy = np.sqrt(var[:, nodes].mean(1))
    active = np.flatnonzero(energy >= MOTION_G)
    detections = []
    for idx in np.split(active, np.flatnonzero(np.diff(active)>3) + 1):
        if not len(idx):
            continue
        lo, hi = int(idx[0]), int(idx[-1])+1
        peak = float(energy[idx].max())
        # Reject a tap confined to one node.
        if (np.sqrt(var[idx][:,nodes]).max(0) >= MIN_ACTIVE).sum() < 2:
            continue
        delta = 0.
        if lo >= EPOCH and hi+EPOCH <= len(mu):
            diff = mu[hi:hi+EPOCH].mean(0) - mu[lo-EPOCH:lo].mean(0)
            delta = float(np.sqrt(np.square(diff[nodes]).sum(1).mean()))
        detections.append(Detection(lo, hi, delta, peak, False))
    check = [d for d in detections if d.delta >= CHANGE_G]
    if check:
        before = np.array([mu[d.start-EPOCH:d.start].mean(0) for d in check])
        after = np.array([mu[d.end:d.end+EPOCH].mean(0) for d in check])
        a, _ = infer(before, model)
        b, _ = infer(after, model)
        for d, changed in zip(check, a != b):
            d.turn = bool(changed)
    return detections, energy


def analyze(mu, var, model):
    events, energy = detect(mu, var, model)
    epochs = len(mu)//EPOCH
    if not epochs:
        raise ValueError("至少需要 5 秒数据")
    g = mu[:epochs*EPOCH].reshape(epochs, EPOCH, 12, 3).mean(1)
    pose, side = infer(g, model)
    return events, energy, pose, side
