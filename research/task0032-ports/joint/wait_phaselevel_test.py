"""X44. Independent checks of the two visits with the original UART phase."""
from itertools import product
from unittest import TestCase

from joint import wait_phaselevel as w


class PhaseLevel(TestCase):
    def test_windows(self):
        r = w.bounds()
        self.assertEqual(r['ages'],15*448)
        self.assertEqual(r['windows'][0],(2555,3002))
        self.assertEqual(r['windows'][-1],(44569,45016))
        for level in range(15):
            # One pulse-free wait with TOP 3000 and the next
            # pulse at the first opportunity with TCNT1=446.
            k = 3001*(level+2)
            accepted = []
            for b in range(k+1):
                if b+319>=k:
                    continue
                request = k-b if b+785<k else 786
                if max(min(3000,request),963+128)==3000 and b+3001+446>=k:
                    accepted.append(b)
            lo,hi = w.window(level)
            self.assertEqual(accepted,list(range(lo,hi+1)))
            self.assertEqual(hi-1,3001*(level+1))

    def test_wrong_state(self):
        for x in (-1,15,True,3.0,142):
            self.assertRaises(ValueError,w.window,x)

    def test_prefix(self):
        # The foreground resumes for one instruction after each RETI.
        for extra in (0,6):
            reti = -2932+1040+extra
            tx = reti+1+82+1
            o = max(-3090+1280,tx+42)
            self.assertEqual(o+1280,-486+extra)
            self.assertEqual(tx+74+1,-1733+extra)
        self.assertEqual(64*(192+1-213),w.BFLAG)

    def test_last_slot(self):
        # An always-enabled TX cannot pass a free earlier NOP.
        last = 794+3
        for t in range(last-8,last+2):
            first = next((p for p in range(last-4,last+1) if p>=t),None)
            self.assertEqual(first==last,t==797)
            if t==794:
                self.assertEqual(w.FIVE[first-(last-4)],0xec20)
        self.assertEqual(last-2*640,-483)
        self.assertLess(last-2*640,-1760+2*640)

    def test_foreground_budget(self):
        used = {82*r+74*t for r,t in product(range(12),repeat=2)}
        self.assertIn(780,used)
        self.assertNotIn(774,used)
        self.assertEqual(w.ledger(1046,333),(774,[]))
        self.assertEqual(w.ledger(1040,333),(780,[(5,5)]))
        self.assertEqual([b for b in range(232,424) if (5,5) in w.ledger(1046,b)[1]],[327])

    def test_openings(self):
        for turn,prices in ((False,[0,74,231,82,0]),(True,[82,231,74,0,0])):
            first = 793+12*turn
            slots = [(pc,first+i+sum(prices[:i]),prices[i]) for i,pc in enumerate(w.FIVE)]
            self.assertEqual(w.unoccupied(slots),list(range(first,first+5)))
            self.assertEqual(slots[-1][1],1184+12*turn)
            rx = slots[prices.index(82)]
            self.assertEqual(rx[1]+33,838 if turn else 1134)

    def test_original_frames(self):
        for x in w.p.OFFSETS:
            f = w.p.frames(x)
            self.assertEqual(f[6][1]-w.p.ZERO,794+x)
            self.assertTrue(794<794+x<805)
            self.assertLess(1134,f[7][1]-w.p.ZERO)
        cases = product(w.p.OFFSETS,(False,True),(False,True),(False,True))
        self.assertEqual(sum(w.p.predicted(*args)[1] for args in cases),22)
