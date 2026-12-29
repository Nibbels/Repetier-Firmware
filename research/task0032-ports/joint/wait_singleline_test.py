"""Independent checks for the forward DIR, timer cost and rest period."""
from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_singleline as w


class SingleLine(TestCase):
    def test_forward_direction(self):
        for k,bounds in w.windows().items():
            flags = range(-5504,-4287,64) if k==15 else range(-2496,-1727,64)
            candidates = {t for t in range(-12000,0) for read in (132,133,134)
                          if ((t+read)//64+42)*64 in flags}
            self.assertEqual(candidates,set(range(bounds[0],bounds[1]+1)))
            self.assertEqual(-7157 in candidates,k==15)
            self.assertEqual(-7079 in candidates,k==15)
            self.assertEqual(w.MATCH[k]-1195 in candidates,k==15)

    def test_own_time(self):
        for left,delta in product((0,1),range(256)):
            prices = [w.own(m,left,delta) for m in w.MODES]
            self.assertEqual(prices[0]+78*left,1614 if delta<2 else 1632)
            self.assertEqual([b-a for a,b in zip(prices,prices[1:])],[37,44])
            self.assertLessEqual(prices[-1]+180,1893)
        for args in (('carry',0,256),('off',-1,2),('two',0,1)):
            self.assertRaises(ValueError,w.own,*args)

    def test_inclusive_clock(self):
        self.assertEqual(w.first_period(42,228570),22*32769+40988)
        self.assertEqual(w.first_period(14939,228570),66947)
        for v in range(1,479):
            top = w.first_period(v,228570)-1
            self.assertLess((top-1)*v,32000000)
            self.assertGreaterEqual(top*v,32000000)
        for args in ((0,1),(1,0),(31251,100),(42,1024000000)):
            self.assertRaises(ValueError,w.first_period,*args)

    def test_program_difference(self):
        pcs = [w.activation.MOVE,0x2d65e,0x2ee12,0xd8cc,0xe8fa]
        row = ({'direction':180},pcs)
        with patch.object(w.activation.owners,'check',return_value={'source':'model'}):
            for bad in ([],[({'direction':183},pcs)],[(row[0],pcs[:-1])]):
                with patch.object(w.pair,'collect',return_value=[row]*3+bad):
                    self.assertRaises(AssertionError,w.check,None)
