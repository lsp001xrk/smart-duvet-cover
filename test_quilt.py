"""Fast regression checks for the simulator, estimator, and bundled artifacts."""
import csv
import json
import unittest
from pathlib import Path
import tempfile
import numpy as np
from detector import analyze
from quilt import Event, person, simulate, surface, make_night, reduce_raw, training_set
from scoring import counts
from infer_csv import read_csv
from simulate import ROOT, RAW_HEADER


class GeneratorChecks(unittest.TestCase):
    def test_unit_gravity_and_identifiability(self):
        p = person(np.random.default_rng(0))
        args = (p, np.array([1,2]), np.zeros(2), np.zeros((2,2,3,4)), np.zeros((2,9)))
        g = surface(*args,'sym')
        np.testing.assert_allclose(np.linalg.norm(g,axis=2),1.)
        np.testing.assert_array_equal(g[0],g[1])
        g = surface(*args,'base')
        self.assertGreater(np.max(abs(g[0]-g[1])),.01)

    def test_scenarios_paired(self):
        _, _, a, y = make_night(919,3,3600,"base")
        self.assertGreater(len(a),5)
        for case in ("loose","slip","sym","shift"):
            _, _, b, z = make_night(919,3,3600,case)
            self.assertEqual(a,b)
            np.testing.assert_array_equal(y,z)

    def test_training_balance(self):
        x, y = training_set(7,subjects=4)
        self.assertEqual(x.shape,(320,12,3))
        self.assertEqual(np.bincount(y).tolist(),[80]*4)

    def test_raw_matches_reduction_across_chunks(self):
        a,b,_,_,raw=simulate(292,4,1250,"base",1250)
        x,y=reduce_raw(raw)
        np.testing.assert_array_equal(a,x)
        np.testing.assert_array_equal(b,y)
        self.assertLessEqual(abs(raw).max(),2)
        self.assertEqual(np.max(abs(raw*4096-np.rint(raw*4096))),0)

    def test_evaluation_counts_repeated_and_distant_detections(self):
        e = lambda t: Event(t,t+2,0,0,1)
        self.assertEqual(counts([e(10),e(50)],[e(9),e(11),e(56)]),[1,2,1])
        self.assertEqual(counts([e(10)],[e(15)]),[1,0,0])


class PipelineChecks(unittest.TestCase):
    folder = ROOT/'results'

    def test_zero_motion(self):
        mu = np.zeros((30,12,3))
        mu[:,:,2] = 1
        with np.load(self.folder/'model_6.npz') as model:
            detections,*_ = analyze(mu,np.zeros((30,12)),model)
        self.assertEqual(detections,[])

    def test_missing_row_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'bad.csv'
            with p.open('w',newline='') as f:
                writer = csv.writer(f)
                writer.writerow(RAW_HEADER)
                writer.writerows([[0]+[0]*36,[.08]+[0]*36])
            with self.assertRaisesRegex(ValueError,"时间不连续"):
                read_csv(p,6)

    def test_sample_and_event_log_agree(self):
        for n in (6,12):
            t0,mu,var = read_csv(self.folder/'sample_25Hz.csv',n)
            with np.load(self.folder/f'model_{n}.npz') as model:
                detected,*_ = analyze(mu,var,model)
            with (self.folder/f'events_{n}.csv').open(encoding='utf-8-sig') as f:
                expected = [int(e['检测起秒']) for e in csv.DictReader(f)
                            if e['个体']=='1' and e['场景']=='正常覆盖'
                            and e['翻身判断'] in ('命中','误报')
                            and t0+6<=int(e['检测起秒'])<t0+len(mu)-10]
            self.assertEqual([t0+d.start for d in detected if d.turn
                              and 6<=d.start<len(mu)-10],expected)

    def test_summary_matches_csv(self):
        metrics = json.loads((self.folder/'metrics.json').read_text(encoding="utf-8"))
        with (self.folder/'nights.csv').open(encoding='utf-8-sig') as f:
            rows = list(csv.DictReader(f))
        from quilt import SCENARIOS
        for case,name in SCENARIOS.items():
            for n in (6,12):
                m=metrics['cases'][case][str(n)]
                these=[r for r in rows if r['场景']==name and int(r['点数'])==n]
                self.assertEqual(len(these),metrics['subjects'])
                for key,label in zip(('tp','fp','fn'),('翻身命中','翻身误报','翻身漏报')):
                    self.assertEqual(sum(int(r[label]) for r in these),m['turn'][key])
                self.assertEqual(sum(map(sum,m['cm'])),sum(map(sum,m['binary'])))


if __name__=='__main__':
    unittest.main()
