"""Reopen the STEP × heater pair and compare all 210 orderings."""
import unittest
from joint import step_retry as s, rx_tail
from joint.timer_test import CAPS, COMMON, model
from joint.zmove_select import Proof

f = s.front


def fixture(fg=516,tx=84):
    c = model()
    table = {s.GRANT:tuple(fg+2*i for i in range(7))}
    rows = {s.STEP:(839,850,851,853,855,1258,1264)}
    inside = {s.STEP:(839,850,851,853,855,856,858)}
    case = (c[0],tx,1,{s.KEY:COMMON},table,{},*c[6:8],rows,c[9],
            {s.STEP:{0:386}},inside,*c[12:])
    return s.pwmprice.Proof(Proof(CAPS)),case,{}


def need(bad):
    return max((a for a,t in bad),default=0)+1


class StepRetry(unittest.TestCase):
    def test_orders(self):
        for fg,tx,expected in ((516,84,[1123,1016,1061,1,1]),
                               (516,74,[1113,1,1051,1,1]),
                               (501,84,[1108,1,1046,1,1]),
                               (392,84,[1]*5),
                               (537,84,[1144,1037,1082,1,1088])):
            cases = s.requirements(*fixture(537,tx),fg)
            self.assertEqual(list(cases),['zero','marked','age','flag','long'])
            self.assertEqual(list(map(need,cases.values())),expected)
            for bad in cases.values():
                self.assertTrue(f.covered(bad,need(bad),1))
                if bad:
                    self.assertFalse(f.covered(bad,need(bad)-1,1))

    def test_late_timer(self):
        # Equality at TOP 3000 cannot be excluded. Retain all the
        # failures exactly at the boundary, including the first timer.
        for grant,limit in ((516,1612),(537,1591)):
            def price(clock):
                return s.requirements(*fixture(grant),grant,clock=clock)['long']
            self.assertFalse(price(limit))
            late = price(limit+1)
            self.assertTrue(late)
            self.assertEqual({t+4+limit+1 for a,t in late},{3000})
        with self.assertRaises(AssertionError):
            s.requirements(*fixture(),516,clock=s.GENERAL+1)

    def test_mixed_entry(self):
        # Only the very first timer gets the smaller short-return
        # price. Subsequent entries retain their original allowances.
        seen = set()
        for kind,(_,times,(i,t),*_) in s.periods(*fixture(),516):
            if i==7:
                self.assertEqual(t,0)
                if kind=='long':
                    self.assertIn(times[0],(386+516,386+392))
                continue
            if kind in ('marked','flag'):
                self.assertEqual(i,0)
                self.assertEqual(tuple(x-t for x in times),(160,161,162,180,181,182,183))
            expected = dict(zero=170-2*(i==0),marked=160,age=167-2*(i==0),flag=160,long=165)
            self.assertEqual(times[i]-t,expected[kind])
            seen.add(kind)
        self.assertEqual(seen,{'zero','marked','age','flag','long'})
        # The additional two clocks require the separate capacity proof.
        self.assertFalse(s.requirements(*fixture(),516,mark_credit=2)['marked'])
        with self.assertRaises(AssertionError):
            s.requirements(*fixture(),516,mark_credit=2,ready=False)

    def test_general(self):
        for fg,tx,expected in ((516,84,1315),(516,74,1305),(537,84,1336)):
            proof,c,split = fixture(fg,tx)
            old = rx_tail.rectangles(proof,c,s.KEY,split,verify=True)
            new = s.general(proof,c,split)
            self.assertTrue(f.dominates(old,new))
            self.assertEqual(need(old),expected+5)
            self.assertEqual(need(new),expected)
            if fg==516 and tx==84:
                self.assertEqual(f.sufficient(f.corners(new)),((1,1384),(1067,1067),(1315,1)))
        # The observed-flag retry can use long programming again when
        # the counter is too old for the short proof.
        for clock,expected in ((2347,209),(2348,364),(s.GENERAL,364)):
            rows = s.periods(*fixture(),516,clock=clock,ready=False)
            self.assertEqual({t-expected for k,(_,_,(i,t),*_) in rows if k=='flag'},{392,516})

    def test_threshold(self):
        for sample in range(0,s.GENERAL+84+386+1):
            # Neither a split nor the new short TOP can generate an
            # unmarked positive remainder in the path being priced.
            self.assertLess(sample+160,32768)
            self.assertLess(sample+115+4,max(512,sample+160))
            self.assertGreaterEqual(max(3000,sample+128),3000)
        self.assertEqual(118+143+3*66+61+64+38+160-4,778)
        self.assertGreater(778,115+537+172+4-160)
        self.assertLessEqual(778-3*66,115+537+172+4-160)


if __name__=='__main__':
    unittest.main()
