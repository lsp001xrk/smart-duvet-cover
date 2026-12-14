"""Apply the frozen 6/12-node model to a regular calibrated 25 Hz CSV file."""
import argparse
import csv
from pathlib import Path
import numpy as np
from quilt import LAYOUTS, HZ, POSES, reduce_raw
from detector import analyze, EPOCH
from simulate import ROOT, csv_writer


def read_csv(path, count):
    nodes = LAYOUTS[count]
    cols = ["time_s"] + [f"s{i+1:02d}_{a}_g" for i in nodes for a in "xyz"]
    mu, var = [], []
    part = []
    t0 = None
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader = csv.reader(f)
        header = next(reader, [])
        if not set(cols).issubset(header) or len(header) != len(set(header)):
            raise ValueError("缺少所需列或有重复列，请参照 results/sample_25Hz.csv")
        idx = [header.index(name) for name in cols]
        for rownum, row in enumerate(reader, 2):
            try:
                values = [float(row[k]) for k in idx]
            except (ValueError, IndexError) as exc:
                raise ValueError(f"第 {rownum} 行数据不完整") from exc
            if t0 is None:
                t0 = values[0]
            if not np.isfinite(values).all() or abs(values[0] - (t0+(rownum-2)/HZ)) > .010:
                raise ValueError(f"第 {rownum} 行出现无效值或时间不连续，需要连续 25 Hz 数据")
            part.append(values[1:])
            if len(part) == 60*HZ:
                m, v = to_seconds(part, nodes)
                mu.append(m)
                var.append(v)
                part = []
    if len(part) % HZ:
        raise ValueError("输入必须是整秒长度，不能自动丢弃不完整的末秒")
    if part:
        m, v = to_seconds(part, nodes)
        mu.append(m)
        var.append(v)
    if not mu or sum(len(x) for x in mu) < EPOCH*3:
        raise ValueError("至少提供 15 秒连续记录")
    return t0, np.concatenate(mu), np.concatenate(var)


def to_seconds(part, nodes):
    data = np.zeros((len(part),12,3), 'f')
    sample = np.asarray(part, 'f').reshape(len(part),len(nodes),3)
    if np.max(np.abs(sample)) > 2.001:
        raise ValueError("请用 ±2 g 量程，以 g 为单位输入")
    data[:,nodes] = sample
    return reduce_raw(data)


def main():
    parser = argparse.ArgumentParser(description="读取真实或模拟的三轴传感器 CSV")
    parser.add_argument("input",type=Path)
    parser.add_argument("--count",type=int,choices=[6,12],default=12)
    parser.add_argument("--models",type=Path,default=ROOT/"results")
    parser.add_argument("--out",type=Path,default=ROOT/"inference")
    args = parser.parse_args()
    t0, mu, var = read_csv(args.input, args.count)
    with np.load(args.models/f"model_{args.count}.npz", allow_pickle=False) as f:
        model = dict(f)
    detected, energy, pose, side = analyze(mu, var, model)
    args.out.mkdir(exist_ok=True,parents=True)
    csv_writer(args.out/"events.csv", ["起秒","止秒","事件","峰值_mg","前后变化_g"],
               [[t0+d.start,t0+d.end,"疑似翻身" if d.turn else "一般被面动作",
                 round(1000*d.peak,2), round(d.delta,4) if d.start>=EPOCH
                 and d.end+EPOCH<=len(mu) else None] for d in detected])
    rows = []
    for i, label in enumerate(pose):
        start = EPOCH*i
        moving = any(d.start < start+EPOCH and d.end > start for d in detected)
        rows.append([t0+start, t0+start+EPOCH, "动作中" if moving else POSES[label],
                     "动作中" if moving else ("侧卧" if side[i] else "仰或俯"),
                     round(float(energy[start:start+EPOCH].max())*1000,2)])
    csv_writer(args.out/"poses.csv", ["起秒","止秒","四类估计","二类估计","峰值_mg"],rows)
    print(f"{len(mu)} s | motions {len(detected)} | possible turns "
          f"{sum(d.turn for d in detected)} | {args.out}")


if __name__ == "__main__":
    main()
