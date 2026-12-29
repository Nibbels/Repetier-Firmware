"""Third byte tests independent of the forward phase masks."""
import unittest
from joint import step_third_wire as w
from joint.step_third_test import CAPS,fixture


class Wire(unittest.TestCase):
    def test_deadlines(self):
        proof = w.s.pwmprice.Proof(w.s.pwmprice.timer.Proof(CAPS))
        for tx in (74,84):
            c = fixture(tx)
            costs = c[4]|{0xf08c:(420,421,422,427,429,431,432),
                          0x2b4f8:(424,425,426,431,433,435,436)}
            row = w.qualify(proof,('recent',*c[1:4],costs,*c[5:]),{},verify=False)
            self.assertEqual(row['aFlag'],[62,tx+175])
            d = row['bounds']
            self.assertEqual([d[hex(p)]['thirdByte']-tx for p in w.ALL],[1210,1397,1301,1305])
            self.assertEqual([d[hex(p)]['zOnly']-tx for p in w.clock.SITES],[1342,1246,1250])
            self.assertIsNone(d['0x93aa']['zOnly'])
            self.assertEqual(d['0xe438']['read']['zero'],[tx+1396,tx+1480,tx+1564])
            for site in d.values():
                for group,rows in site['read'].items():
                    self.assertLessEqual(rows[-1]+49,1697)
                    self.assertLess(rows[1],1920)
                    self.assertLess(rows[0],site['thirdByte'])
                self.assertIn(site['thirdByte']-1,[r[0] for r in site['read'].values()])

    def test_timing(self):
        times = (175,1132,1133,1134)
        limit = 3000-4-1233-84-231
        self.assertEqual(w.arrivals(times,(1,limit-1),84,'long'),[])
        self.assertEqual(w.arrivals(times,(1,limit),84,'long'),[1480,1563,1646])
        self.assertEqual(w.arrivals(times,(1,limit-1),84,'age'),[1480,1563,1646])
        self.assertEqual(w.arrivals(times,(7,0),84,'long'),[1480,1563,1646])
        self.assertRaises(AssertionError,w.arrivals,(175,1132,1133,1359),(7,0),84,'long')


if __name__=='__main__':
    unittest.main()
