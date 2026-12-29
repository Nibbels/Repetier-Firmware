"""Cross-check deadlines, timer masks, and strict arrival inequalities."""
import unittest
from joint import step_wire as w
from joint.step_retry_test import fixture


class HeaterWire(unittest.TestCase):
    def test_orders(self):
        for tx in (74,84):
            proof,case,split = fixture(516,tx)
            row = w.qualify(proof,('recent',*case[1:]),split)
            want = [0,0,0,10,8,23,10,25] if tx==84 else [0,0,0,0,0,13,0,15]
            self.assertEqual([v[2] for v in row['limits']],want)
            self.assertEqual(row['newEntry'],[168,169,170,371])
            self.assertEqual(row['noSimultaneousRetry'],0)
            self.assertFalse(row['releaseProof'])
        self.assertEqual(w.check_orders(84,516,271),(25,1719))
        self.assertEqual(w.check_orders(84,516,271,206)[0],0)
        self.assertEqual(w.check_orders(84,516,271,207)[0],1)

    def test_wire(self):
        for rx,h,expected in ((691,1523,[1688,3573,3579]),(968,1206,[1928,4032,4032]),
                              (223,1523,[390,802,802]),(224,1523,[390,802,922])):
            rows = [w.profile(84,x,rx,h) for x in (256,269,271)]
            self.assertEqual([row['open'] for row in rows],expected)
            self.assertEqual([row['extra'] for row in rows],[10,23,25])
            self.assertEqual([row['requireSelection'] for row in rows],[1025,1038,1040])

    def test_history(self):
        for rx,h in w.AGES:
            allowed = w.gate.eligible(rx,h)
            for slack in (1,10,25):
                result = w.histories(rx,h,slack)
                for p in range(1,16385):
                    b = (p+63)%4096+1
                    prev = b-4096
                    q = ((prev-p-64)//4096)%4
                    tick = 2*640-rx-slack+1
                    cost = (582,691,651,651)[q]
                    rr = tick<=177+2*82+cost and tick+prev<=166
                    orr = q==0 and tick<=426
                    obr = q==0 and prev+177+582+82+85-64>=-312
                    active = (orr or obr or rr) and bool(allowed & (1<<(p-1)))
                    self.assertEqual(active,bool(result & (1<<(p-1))))
        self.assertRaises(AssertionError,w.histories,691,1523,26)


if __name__=='__main__':
    unittest.main()
