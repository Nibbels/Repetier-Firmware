"""X44 #2995, boundaries of the shared-divider exclusion."""
from functools import reduce
from operator import or_
import unittest

from joint import grant_sensor as s
from joint.timer_test import CAPS, COMMON, model


class Sensor(unittest.TestCase):
    def test_calendar(self):
        # Independent absolute clocks. Include a tie on both sides.
        observed = set()
        for phase in range(256):
            next0 = 1532+(-1532-phase)%64
            for start in range(1532-311-202,1025):
                wrap = start+65+(-start-65-phase)%256
                if wrap>start+79:
                    continue
                self.assertGreater(next0,start+311+200)
                observed.add(wrap-start)
        self.assertEqual(observed,set(range(65,80)))
        # Without the second-match exclusion, two upper bounds could
        # coincide. An independent Timer3 phase also admits collisions.
        self.assertEqual(1023+311+202,1023+65+7*64)
        self.assertLessEqual(1532,1024+311+200)
        self.assertEqual(s.distance(),(429,446))

    def test_orders(self):
        # Enumerate all 210 orders, stopping at the first gap or RX3.
        # Exclude B/O at slot three only after A,R and only if requested.
        def failed(z,guard):
            bad = set()
            for order in s.rx_tail.f.chain.grid.ORDERS:
                paid,r = 84,0
                for i,event in enumerate(order):
                    tick = paid+s.TIMES[i]
                    if event=='R':
                        r += 1
                        if tick+33 >= (r+1)*640:
                            bad.add(''.join(order[:3]))
                            break
                        if r==3 or tick+82<r*640:
                            break
                        paid += 82
                    elif event=='A':
                        paid += 231
                    else:
                        if tick<1532 or guard and i==2 and ''.join(order[:2])=='AR':
                            break
                        paid += s.RATES[z] if event=='B' else 85
            return bad
        for z in range(4):
            self.assertIn('ARB',failed(z,False))
            self.assertFalse(failed(z,True))
        self.assertEqual(s.settled(s.RATES,s.TIMES,s.WHEN,7,231,85),(1536,2414))

    def test_whole_region(self):
        before = model()
        base = s.pwmprice.Proof(s.zpath.Proof(CAPS))
        proof = s.Proof(base)
        for mode in ('recent','broad'):
            case = (mode,*before[1:])
            self.assertEqual(case[3][s.KEY],COMMON)
            old = s.rx_tail.rectangles(base,case,s.KEY,{},verify=True)
            bits = reduce(or_,old.values(),0)
            phases = {i+1 for i in range(16384) if bits>>i & 1}
            self.assertEqual(phases,{p+j for p in (1532,5564,9660,13756) for j in range(5)})
            self.assertFalse(s.rx_tail.rectangles(proof,case,s.KEY,{},verify=True))
            for key in case[3].keys()-{s.KEY}:
                self.assertEqual(list(proof.timelines(case,key,{})),list(base.timelines(case,key,{})))
        with self.assertRaises(AssertionError):
            s.settled(s.RATES,s.TIMES,s.WHEN,7,232,85)


if __name__=='__main__':
    unittest.main()
