"""Independent Timer0 phase and heater-clock controls on X44 #2995."""
import unittest
from joint import step_grant as g
from joint.step_retry_test import fixture


class Grant(unittest.TestCase):
    def test_common(self):
        for tx,need in ((84,1111),(74,1101)):
            proof,case,split = fixture(516,tx)
            with self.assertRaises(AssertionError):
                g.qualify(proof,case,split)
            data = g.qualify(proof,('recent',*case[1:]),split,verify=False)
            self.assertEqual((data['phases'],data['open']),(10196,0))
            self.assertEqual(data['priorA']['requiredFlag'],need)
            self.assertEqual(data['priorA']['earliestFlag'],1118)
            self.assertEqual(data['priorA']['requiredSelection'],need+12)
            self.assertEqual(set(data['caps']),{'zero','marked','age'})

    def test_positions(self):
        for r in range(64):
            direct = sum(1<<(p-1) for p in range(r or 64,16385,64))
            self.assertEqual(g.residue_mask(r),direct)
        self.assertRaises(AssertionError,g.residue_mask,64)

    def test_enumerated_losses(self):
        # Try every amount missing from TX, old and the CLI prefix
        # together. A 15-clock loss already reaches the first-test cap.
        for tx in (74,84):
            for old in (212,255,271):
                costs = [501]*64
                for first,end in ((153,510),(165,516)):
                    for loss in range(16):
                        start = tx+old+first-loss
                        for tick in range(start,start+15):
                            r = tick%64
                            costs[r] = max(costs[r],end-loss)
                self.assertEqual([g.cap(tx,old,r) for r in range(64)],costs)
                self.assertEqual((min(costs),max(costs)),(501,516))

    def test_reti(self):
        # Enumerate service choices without combining B in the frame
        # row with the overflow. An earlier B before the first NOP
        # leaves at most the O+RX+RX case.
        suffixes = [85+2*82]
        for q,b in enumerate((582,691,651,651)):
            suffixes.append(b+2*82)
            if q==0:
                suffixes.append(b+85+82)
        self.assertEqual(2321-1-170-177-max(suffixes),g.earliest())
        self.assertEqual(g.earliest(),1118)
        self.assertLess(2321-1-196-177-max(suffixes),1111)
        self.assertLess(2321-1-170-177-837-2*82,1111)

    def test_gap(self):
        self.assertEqual(g.obstruction(74),[])
        lo,hi = g.obstruction(84)
        self.assertEqual((lo,hi),(516,534))
        flags = range(1118,1123)
        self.assertFalse(any((a-t)%64==0 for a in flags for t in range(lo,hi+1)))
        # If the divider were independent, either trial could win.
        self.assertEqual(g.cap(84,271,520%64),516)
        self.assertTrue(all(g.cap(84,271,a%64)<=511 for a in flags))
        self.assertEqual((1118-542)%64,0)
        self.assertEqual((1122-482)%64,0)


if __name__=='__main__':
    unittest.main()
