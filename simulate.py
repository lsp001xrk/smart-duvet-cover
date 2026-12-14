"""Run the paired trial and export an offline report. Requires only NumPy."""
import os
os.environ["OPENBLAS_NUM_THREADS"] = "2"
os.environ["MKL_NUM_THREADS"] = "2"
from pathlib import Path
import argparse
import base64
import csv
import json
import time
import numpy as np
from quilt import HZ, POSES, KINDS, LAYOUTS, SCENARIOS, training_set, simulate
from detector import MOTION_G, CHANGE_G, EPOCH, MIN_ACTIVE, RIDGE, analyze, train
from scoring import aggregate, evaluate, match, TOLERANCE

ROOT = Path(__file__).resolve().parent
RAW_HEADER = ["time_s"] + [f"s{i:02d}_{a}_g" for i in range(1,13) for a in "xyz"]


def csv_writer(path, header, rows):
    with path.open('w', encoding="utf-8-sig", newline='') as f:
        out = csv.writer(f)
        out.writerow(header)
        out.writerows(rows)


def event_rows(events, detected):
    pairs = dict(match(events, detected))
    used = set(pairs.values())
    rows = []
    for i, e in enumerate(events):
        d = detected[pairs[i]] if i in pairs else None
        status = ('命中' if d and d.turn else '漏报') if e.kind == 0 else (
            '误报' if d and d.turn else '未判翻身')
        rows.append([e.start, e.end, KINDS[e.kind], POSES[e.before], POSES[e.after],
                     d.start if d else None, d.end if d else None,
                     round(d.peak*1000, 2) if d else None, round(d.delta,4) if d else None,
                     status])
    for j, d in enumerate(detected):
        if j not in used:
            rows.append([None, None, '无对应动作', None, None, d.start, d.end,
                         round(d.peak*1000, 2), round(d.delta, 4),
                         '误报' if d.turn else '未判翻身'])
    return sorted(rows, key=lambda r: r[0] if r[0] is not None else r[5])


def packed_g(values):
    # Milligravity, signed 16-bit little endian.
    return base64.b64encode(np.rint(values*1000).astype('<i2').tobytes()).decode('ascii')


def replay(result, log):
    _, energy, pose, side = result
    return dict(energy=packed_g(energy), pred=''.join(map(str,pose)),
                binary=''.join(map(str,side)), events=log)


def export_raw(folder, events, raw):
    first = next((e for e in events if e.kind==0), None)
    t0 = min(max(0, first.start-60 if first else 0), max(len(raw)//HZ-120,0))
    data = raw[t0*HZ:(t0+120)*HZ].reshape(-1,36)
    with (folder/"sample_25Hz.csv").open("w", encoding="utf-8-sig",newline="") as f:
        f.write(",".join(RAW_HEADER)+"\n")
        np.savetxt(f, np.column_stack([t0+np.arange(len(data))/HZ, data]),
                   delimiter=",", fmt=["%.2f"]+["%.8f"]*36)
    return t0


def render(out):
    template = (ROOT / "viewer.html").read_text(encoding="utf-8")
    summary = (out / "metrics.json").read_text(encoding="utf-8")
    data = (out / "replay.json").read_text(encoding="utf-8")
    html = template.replace('/*SUMMARY*/null',summary).replace('/*REPLAY*/null',data)
    (out / "report.html").write_text(html, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="智能被子，25 Hz 三轴加速度仿真")
    parser.add_argument("--seed", type=int, default=20261214)
    parser.add_argument("--subjects", type=int, default=20)
    parser.add_argument("--hours", type=float, default=8.)
    parser.add_argument("--out", type=Path, default=ROOT/"results")
    parser.add_argument("--render-only", action="store_true")
    args = parser.parse_args()
    if args.render_only:
        return render(args.out)
    if not (args.subjects > 0 and 1/30 <= args.hours <= 24 and args.seed >= 0):
        parser.error("人数至少 1，时长 2 分钟至 24 小时，种子为非负整数")
    start = time.perf_counter()
    out = args.out
    out.mkdir(exist_ok=True,parents=True)
    duration = int(round(args.hours*3600/EPOCH))*EPOCH
    training, labels = training_set(args.seed)
    print("Training on 80 independent simulated subjects ...", flush=True)
    models = {n: train(training, labels, n) for n in LAYOUTS}
    for n in (6,12):
        np.savez(out/f"model_{n}.npz", **models[n])
    metrics = dict(seed=args.seed, train=80, train_samples=len(training),
                   subjects=args.subjects, seconds=duration, hz=HZ, epoch=EPOCH,
                   motion_g=MOTION_G, min_active_g=MIN_ACTIVE, change_g=CHANGE_G,
                   tolerance_s=TOLERANCE, ridge=RIDGE, layouts=LAYOUTS, cases={})
    examples, night_data, event_data = {}, [], {6:[],12:[]}
    for case, name in SCENARIOS.items():
        counts = list(LAYOUTS) if case == "base" else [6,12]
        allrows = {n: [] for n in counts}
        for i in range(args.subjects):
            keep = (case=="base" and i==0)
            mu, var, events, truth, raw = simulate(args.seed, i, duration, case,
                                                   duration if keep else 0)
            if keep:
                metrics["sample_start_s"] = export_raw(out,events,raw)
            if i == 0:
                examples[case] = dict(sensors=packed_g(mu),
                    truth=''.join(str(j) for j in np.where(truth<0,4,truth)))
            del raw
            for n in counts:
                result = analyze(mu,var,models[n])
                row = evaluate(events,truth,result)
                allrows[n].append(row)
                m = aggregate([row])
                night_data.append([name, i+1, n, m['four']['acc'], m['four']['macro_f1'],
                                   m['two']['acc'], m['turn']['tp'], m['turn']['fp'],
                                   m['turn']['fn'], m['turn']['precision'],m['turn']['recall'],
                                   m['turn']['f1'],m['motion']['f1'],*m['tugs']])
                if n in event_data:
                    log = event_rows(events,result[0])
                    event_data[n].extend([[name,i+1,*r] for r in log])
                    if i == 0:
                        examples[case][str(n)] = replay(result,log)
            if i == 0 or (i+1)%5 == 0:
                print(f"{case}: {i+1}/{args.subjects}",flush=True)
        metrics['cases'][case] = {str(n):aggregate(allrows[n]) for n in counts}
        for n in counts:
            m = metrics["cases"][case][str(n)]
            print(f"  {n:2} sensors | pose {m['four']['acc']:.2%} | "
                  f"flat/side {m['two']['acc']:.2%} | turn {m['turn']}",flush=True)
    csv_writer(out/"nights.csv",["场景","个体","点数","四类准确率","四类宏F1","二类准确率",
               "翻身命中","翻身误报","翻身漏报","翻身精确率","翻身召回率","翻身F1","动作F1",
               "拉被次数","拉被误判翻身","仅看幅度时拉被误判翻身"],night_data)
    for n, data in event_data.items():
        csv_writer(out/f"events_{n}.csv",["场景","个体","真值起秒","真值止秒","动作类型","动作前",
                   "动作后","检测起秒","检测止秒","峰值_mg","前后变化_g","翻身判断"],data)
    (out/"metrics.json").write_text(json.dumps(metrics,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"replay.json").write_text(json.dumps(examples,ensure_ascii=False,separators=(',',':')),encoding="utf-8")
    render(out)
    print(f"Done in {time.perf_counter()-start:.1f} s. {out}", flush=True)


if __name__ == "__main__":
    main()
