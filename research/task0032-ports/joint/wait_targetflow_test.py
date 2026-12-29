"""Independent checks for the ECMP and publication arguments of wait_targetflow."""
from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_targetflow as flow


class TargetFlow(TestCase):
    def test_strict_depth(self):
        # All positive integer reliefs, with and without a layer crossing.
        f = flow.mesh.sense.f32
        def grid(a,b):
            return int(f(f(a)/f(b))*8388608+0.5)
        best = 0
        for d in range(1,65536):
            best = max(best,grid(d-1,20*d),grid((d-1)*(2**32-1),20*d*(2**32-1)))
            self.assertEqual(grid(d,20*d),419430)
        self.assertEqual(best,flow.ratio_ceiling(65535))
        self.assertLess(best,419430)
        for d in (0,-1,65536,1.0,True):
            self.assertRaises(ValueError,flow.ratio_ceiling,d)

    def test_fade_end_and_intermediate_depth(self):
        max_drop = 0
        for d in (0,1,49,50,51,340,65535):
            for depth in {0,d//2,d-1 if d else 0,d}:
                for start in range(1,1281):
                    left = max(0,min(20*d,20*d+start-1000))
                    expected = -(depth*left//(20*d)) if d else 0
                    self.assertEqual(flow.mesh.shape(-depth,1000,start,d),expected)
                    max_drop = max(max_drop,expected+depth)
        self.assertEqual(max_drop,flow.bounds()['drop'])

    def test_minimum_offset(self):
        for name,(s,r) in flow.CASES.items():
            n = flow.age.CASES[name][1]
            self.assertEqual(flow.mesh.offset(s,r)-flow.mesh.offset(0,r),n+322)
            for drop in (0,50):
                low = flow.minimum_sense(n+322,drop)
                self.assertGreater(low,180)
                # Residue within half a step keeps the post-reset offset at zero.
                delta = lambda t:max(flow.mesh.offset(t,a) for a in range(-49,50))
                self.assertEqual(delta(low)+drop,n+322)
                self.assertLess(delta(low-1)+drop,n+322)
        for args in ((1.0,0),(-1,50),(10,-1)):
            self.assertRaises(ValueError,flow.minimum_sense,*args)

    def test_seam(self):
        # Enumerate placements of one X step relative to two complete calculations.
        accepted = []
        for bits in product((0,1),repeat=4):
            if bits.count(1) and bits.index(1)<4-bits.count(1):
                self.assertRaises(ValueError,flow.visits,*bits)
            else:
                result = flow.visits(*bits)
                accepted.append(result)
                if result=='deepest':
                    self.assertEqual(bits[0:3],(0,0,0))
                else:
                    self.assertEqual(bits[2:],(1,1))
        self.assertEqual(accepted.count('deepest'),2)
        self.assertEqual(accepted.count('sameXY'),3)
        self.assertEqual(flow.visits(0,0,0,1),'deepest')

    def test_three_requests(self):
        # Start immediately after a COMPB match, before any of 1..63 services
        # remaining in the old period. The last ISR can lag by one full slot.
        periods = []
        for initial in (62,63):
            for remaining in range(1,initial+1):
                countdown = remaining
                long = initial==63
                due = []
                for i in range(1,190):
                    countdown -= 1
                    if not countdown:
                        due.append(i)
                        long = not long
                        countdown = 63 if long else 62
                periods.append(due[2])
        result = flow.bounds()
        self.assertEqual(max(periods),result['periods'])
        limit = 32769+(max(periods)+1)*4096
        self.assertEqual(result['limit'],limit)
        earliest = 22*32769+40988+16*32769
        self.assertEqual(result['quiet'],dict(five=earliest,four=earliest+32769,one=earliest+5*32769))
        self.assertEqual(earliest-limit,479297)

    def test_reject_image_difference(self):
        pcs = [0x7442,0x7900,0x7910,0x9034,0x9198,0x2d65e,0xecda]
        row = ({'age17':36007},pcs)
        with patch.object(flow,'sources',return_value='model'):
            for bad in ([],[({'age17':36008},pcs)],[(row[0],pcs[:-1])]):
                with patch.object(flow.pair,'collect',return_value=[row]*3+bad):
                    self.assertRaises(AssertionError,flow.check,'.')
