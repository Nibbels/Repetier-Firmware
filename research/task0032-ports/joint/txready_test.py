"""Small independent controls for txready and the published TX marker."""
from itertools import product
import unittest

from joint import txready as ready, txring


class Ready(unittest.TestCase):
    def test_prefix(self):
        own = [0,1,2,203,1016,1027,1029,1030]
        ready.bounds(own)
        # Recount by number of preceding services. Relax release times,
        # retaining the four-R limit and the joint B/O phase restriction.
        upper = [0]*8
        for b,o,rx in product((0,739,808,850),(0,87),range(5)):
            if o and b not in (0,739):
                continue
            n = 1+bool(b)+bool(o)+rx
            upper[n] = max(upper[n],own[n]+233+b+o+82*rx)
        self.assertEqual(upper,[0,234,1085,1368,2263,2356,2440,2417])
        self.assertLess(max(upper),min(ready.GAP,2561))
        self.assertEqual(ready.EARLIEST[ready.THIRD],ready.GAP-upper[2])
        self.assertEqual(ready.EARLIEST[ready.STEP],ready.GAP-(upper[3]-203+177))

    def test_residual(self):
        rows = [('0xec24',0,1,[]), (ready.THIRD,0,1,[(1385,1)]),
                (ready.THIRD,0,1,[(1386,1)]), ('0x2d216',0,1,[(1128,1092),(1129,1)]),
                (ready.STEP,0,1,[])]
        self.assertEqual(ready.residual(rows,1091),rows[2:])
        self.assertEqual(ready.residual(rows,1092),rows[2::2])
        with self.assertRaises(AssertionError):
            ready.residual([('0xffff',0,1,[])])

    def test_wrapped_ring(self):
        # Directly consume all published marked states, including wrap.
        # The last four bytes are always sent on the short path.
        for tail in range(64):
            for size in range(5,64):
                head = (tail+size)&63
                for d in range(1,size-3):
                    mark = (tail+d)&63
                    seen = []
                    for i in range(1,size+1):
                        if (tail+i)&63 == mark:
                            seen.append(i)
                        if size-i<=4 and not seen:
                            self.fail('marker still active')
                    self.assertEqual(seen,[d])
                    self.assertEqual(txring.uart.tx_bound(True,head,(tail+d)&63,None),74)


if __name__ == '__main__':
    unittest.main()
