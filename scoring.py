"""Evaluation isolated from the detector. One-to-one event scoring."""
import numpy as np
from detector import CHANGE_G, EPOCH

TOLERANCE = 5


def match(truth, predicted):
    # Earliest feasible chronological pairing for equal tolerance intervals.
    i, j, pairs = 0, 0, []
    while i < len(truth) and j < len(predicted):
        d = truth[i].mid - predicted[j].mid
        if abs(d) <= TOLERANCE:
            pairs.append((i, j))
            i += 1
            j += 1
        elif d > 0:
            j += 1
        else:
            i += 1
    return pairs


def counts(truth, predicted):
    tp = len(match(truth, predicted))
    return [tp, len(predicted)-tp, len(truth)-tp]


def confusion(y, p, n):
    return np.bincount(n*y+p, minlength=n*n).reshape(n, n).tolist()


def evaluate(events, truth, result):
    detected, _, pose, side = result
    # Score every nonoverlapping 5 s window completely free of ground-truth
    # motion. No low-confidence windows are dropped.
    y = truth[:len(pose)*EPOCH].reshape(-1, EPOCH)
    ok = (y >= 0).all(1)
    y = y[ok, 0]
    turns = [e for e in events if e.kind == 0]
    flagged = [d for d in detected if d.turn]
    simple = [d for d in detected if d.delta >= CHANGE_G]
    tugs = [e for e in events if e.kind == 2]
    local = [e for e in events if e.kind == 1]
    return dict(cm=confusion(y, pose[ok], 4),
                binary=confusion(np.isin(y,[1,2]).astype(int), side[ok], 2),
                turn=counts(turns, flagged), baseline=counts(turns, simple),
                motion=counts(events, detected), epochs=len(pose),
                tugs=[len(tugs), len(match(tugs, flagged)), len(match(tugs, simple))],
                local=[len(local), len(match(local, detected)), len(match(local, flagged))])


def ratio(a, b):
    return float(a/b) if b else 0.


def prf(count):
    tp, fp, fn = count
    return dict(tp=int(tp), fp=int(fp), fn=int(fn), precision=ratio(tp,tp+fp),
                recall=ratio(tp,tp+fn), f1=ratio(2*tp,2*tp+fp+fn))


def quality(mat):
    m = np.array(mat)
    f = [ratio(2*m[k,k], m[k].sum()+m[:,k].sum()) for k in range(len(m))]
    return dict(acc=ratio(m.trace(), m.sum()), macro_f1=float(np.mean(f)), class_f1=f)


def aggregate(rows):
    a = {k: np.sum([r[k] for r in rows], axis=0).tolist() for k in rows[0]}
    a.update({k: prf(a[k]) for k in ['turn','baseline','motion']})
    a["four"] = quality(a["cm"])
    a["two"] = quality(a["binary"])
    m = np.array(a['cm'])
    a['lr'] = ratio(m[1,1] + m[2,2], m[1:3,1:3].sum())
    a['lr_fraction'] = ratio(m[1:3,1:3].sum(), m[1:3].sum())
    a['coverage'] = ratio(m.sum(), a['epochs'])
    a['per_night'] = {k: np.percentile(data,[10,50,90]).tolist() for k,data in (
        ('acc', [quality(r['cm'])['acc'] for r in rows]),
        ('turn_f1', [prf(r['turn'])['f1'] for r in rows]))}
    return a
