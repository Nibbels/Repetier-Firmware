"""X44. Counterchecks for the composition of the denser terminal X histories."""
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import wait_density as w


class Density(TestCase):
    def test_no_seven_step_lag(self):
        # The old, 7307-based forward argument must be unnecessary.
        with patch.object(w.end.interval,'envelope',side_effect=AssertionError):
            data = w.bounds()
        self.assertEqual(data['reverse']['beforeRelease'],48)
        self.assertEqual(data['reverse']['afterRelease'],37)
        self.assertEqual(data['forward'][3]['priorMax'],1)
        self.assertEqual(data['forward'][5]['priorMax'],0)

    def test_reversal_needs_lead_drop(self):
        for q,h,d in product(range(-34,13),range(35),(-1,1)):
            def pulse(p):
                return p<0 and (d==-1 or abs(p)>1)
            p = q+h
            if not pulse(p):
                for b in (0,1,2):
                    self.assertFalse(pulse(p+b))
        # A negative base step defeats the preceding argument.
        self.assertFalse(w.settle.eligible(0,-1))
        self.assertTrue(w.settle.eligible(-1,-1))
        self.assertTrue(w.valid(0,0,36))
        self.assertFalse(w.valid(-1,0,36))
        # A reset after a positive pulse defeats the known wait.
        self.assertTrue(w.valid(-1,1,0))
        self.assertFalse(w.valid(-1,1,40))

    def test_temporal_limits(self):
        self.assertEqual(w.older(47338),(0,537708))
        self.assertEqual(w.older(40153),(1,530523))
        self.assertEqual(w.older(40153-6666)[0],2)
        self.assertEqual(w.settle.cut(262)['margin'],91)
        self.assertEqual(w.settle.cut(353)['margin'],0)

    def test_separate_gain_bound(self):
        for gain,cap in ((152,34),(188,42),(189,43)):
            self.assertEqual(w.transitions(gain)['leadCap'],cap)
            self.assertEqual(w.reverse(gain)['states'],sorted(w.settle.STATES))
        self.assertEqual(w.older(40153,190)[0],2)
        self.assertEqual(w.settle.release.lead(692*190,3,0),3)
        with self.assertRaises(AssertionError):
            w.reverse(190)

    def test_near_end_and_global_cap(self):
        # Every terminal product at integer rate 0..692 and gain 0..189.
        values = {s*g for s,g in product(range(693),range(190))}
        self.assertLess(max(values),2*65536)
        for value in values:
            for h,p in product((0,1,2,3,43),(-1,0,1)):
                new = w.settle.release.lead(value,h,p)
                self.assertLessEqual(new,2)
                if new==2:
                    self.assertLessEqual(p+new-h,0)
        self.assertEqual(w.settle.release.lead(14939*189,43,0),43)
        self.assertEqual(w.settle.release.lead(14939*189,44,0),44)

    def test_different_axes_and_signs(self):
        for row in ((1,0,0),(2,2,0),(3,-1,50),(3,1,-1)):
            with self.assertRaises(ValueError):
                w.classify([row])
        self.assertEqual(w.classify([(7,0,150)])['maxGain'],150)
        self.assertEqual(w.classify([(2,1,1)])['outside'][3],1)
        self.assertEqual(w.classify([(3,1,152)])['outside'][3],0)

    def test_neutral_and_changed(self):
        xs = w.wait_live.job.moves()
        f = w.wait_live.job.sense.f32
        targets = [(f(i/5),f(i/80)) for i in range(1,257)]
        def profile(flow,level):
            return w.project(xs,targets,flow,level)
        neutral = profile(100,20)
        self.assertEqual(neutral[0],(1402,4,3))
        self.assertEqual(sum(e for n,e,g in neutral),896)
        self.assertEqual(min(n/e for n,e,g in neutral),7.5)
        for rate,flow in ((7,114),(5,171),(3,285)):
            self.assertTrue(all(n>=rate*e for n,e,g in profile(flow,20)))
            self.assertTrue(any(n<rate*e for n,e,g in profile(flow+1,20)))
        self.assertEqual(min(i for i,(n,e,g) in enumerate(profile(286,6),15) if n<3*e),65)
        with self.assertRaises(ValueError):
            w.project(xs,targets,301,20)

    def test_reject_partial_report(self):
        with TemporaryDirectory() as work:
            p = Path(work)/'partial.json'
            p.write_text('{"releaseProof":false}\n')
            for key in w.PINS:
                with self.assertRaises(ValueError):
                    w.load(p,key)
