"""X44 #2995, receipt at the two Z tests, all phases and one-clock boundaries."""
import unittest

from joint import zqueue_rx as z


TIGHT = {0xec24:(1,170,172,174,176,179,181),0xec26:(169,171,173,175,178,180,182)}


class QueueRX(unittest.TestCase):
    def test_graph(self):
        rows = {k:(v,{}) for k,v in z.BASE.items()}
        self.assertEqual(z.unblocked({'unblocked':rows}),z.BASE)
        rows[0xec26][1][0] = 625
        self.assertRaises(AssertionError,z.unblocked,{'unblocked':rows})
        self.assertRaises(AssertionError,z.analyze,{0xec24:TIGHT[0xec24]},84)
        self.assertRaises(AssertionError,z.analyze,z.BASE|{0xec26:(231,)*7},84)

    def test_all_phases(self):
        for rows,covered,earliest,gap,read in (
                (z.BASE,14132,1154,629,1273),(TIGHT,14440,1093,568,1212)):
            for tx in (84,74):
                tests = z.analyze(rows,tx)
                for pc,offset in ((0xec26,0),(0xec24,1)):
                    result = tests[hex(pc)]
                    self.assertEqual(result['firstReturn'],gap+tx-84-offset)
                    self.assertEqual(result['quietRead'],read+tx-84-offset)
                    self.assertEqual(result['allWithAFrom'],earliest+tx-84-offset)
                    self.assertEqual(result['warmCovered'],covered+4*(offset+84-tx))
                    self.assertLess(result['thirdReturn'],1920)
                    self.assertLess(result['beforeRX'],1537)

    def test_wire_and_timer3(self):
        # Prior TOV3 clear. Seven increments remain with TCNT3 = 65529.
        for divider in range(1,257):
            self.assertGreater(divider+(65535-65529)*256,1386)
        self.assertLessEqual(1+(65535-65530)*256,1386)
        # With one more expensive B at the same phase, RX1 can reach 1280.
        for table,delta in ((z.BASE,7),(TIGHT,68)):
            times = table[0xec26]
            for step in (delta-1,delta):
                b = (582,691+step,651,651)
                self.assertEqual(bool(z.replay(times,84,b,1)[0]),step==delta)


if __name__=='__main__':
    unittest.main()
