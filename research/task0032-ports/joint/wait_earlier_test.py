"""Cross-check the earlier waiting entries without fixing intervening phases."""
from itertools import permutations, product
from unittest import TestCase

from joint import wait_earlier as w


class Earlier(TestCase):
    def test_terminal_ages(self):
        # A persistent flag wins one of the selected last places.
        for n,peers in ((2,'A'),(4,'ABB')):
            self.assertLess(len(peers),n)
            for costs in product((0,84,111,183,423),repeat=n):
                for top in (1001,207+sum(costs)+163):
                    self.assertLess(top,w.carry()['pwm' if n==2 else 'overflow'])
        self.assertLess(36-28+3*423,2744)

    def test_repeat(self):
        # Positions 0..11 are the carry and the eleven possible
        # selections. Price the prefix *before* admitting a repeat.
        latest = before = 0
        for a,b,o in permutations(range(12),3):
            values = [84]*12
            values[a],values[b],values[o] = 231,423,111
            for site in range(1,12):
                ready = 437+381+sum(values[:site])
                if min(a,b,o)<site:
                    before = max(before,ready)
                if site>a:
                    self.assertLess(ready,2321)
                if site>b:
                    self.assertLess(ready+1217,4096)
                if site>o:
                    self.assertLess(ready+2063,16384)
            latest = max(latest,381+943+sum(values)+4)
        one = w.first_wait()
        self.assertEqual((before,latest),(one['beforeRepeat'],one['lastProbe']))
        self.assertEqual(latest+128,2977)

    def test_direct_and_single(self):
        r = w.bounds()
        self.assertEqual(r['direction'][15],dict(latest=-8417,margin=88))
        self.assertEqual(r['direction'][16],dict(latest=-5416,margin=95))
        self.assertEqual(r['one']['margin'],37)
        for t in range(-5962,-2961):
            # The full waiting gap is >= 3001. A shorter one
            # would still leave too little time after D even if
            # B at -5376 were later selected in the last X call.
            if t<=-5376:
                self.assertGreater(t-(-7048),1049)
            else:
                self.assertGreater(t-(-7048),1556)

    def test_flag_windows(self):
        # Both endpoints of the TCNT0 read, and a tie at the
        # first possible opening with any of the four peers.
        for d in range(-8963,-8634):
            for delta in (136,137):
                flag = ((d+delta)//64+42)*64
                for peer in (0,84,111,423):
                    self.assertLessEqual(max(-5211,flag+peer+200+1),-5200)
        self.assertEqual(w.several(-8963,-5962)['pulse'],-5186)
        self.assertEqual(w.several(-8963,-5962)['roundedPulse'],-5200)

    def test_prior_waits(self):
        # All t in one entire overflow cycle, including either
        # side of the long gap. Earlier matches only lower the bound.
        worst = -10**6
        for t in range(-5962-16384,-5961):
            f = t-3001
            d = f+163
            for end in (-6220,-6805,-8028):
                if f<=end-3114:
                    d = max(d,min(f+381,end-3114))
            flag = d+165+137+42*64
            self.assertLess(flag,t+430)
            worst = max(worst,flag+423+201,t+423+163+165,-6220+165)
        self.assertEqual(worst,-5186)
        for gap,end,t in product((3001,3002,61001),(-6220,-6805,-8028),(-5962,-6220,-8963)):
            self.assertLessEqual(w.several(t-gap,t,end)['pulse'],worst)

    def test_premises(self):
        for f,t,e in ((-8962,-5962,-6220),(-8963,-5961,-6220),(-8963,-5962,-6219)):
            self.assertRaises(ValueError,w.several,f,t,e)
