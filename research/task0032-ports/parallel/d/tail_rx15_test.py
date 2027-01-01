"""Recheck the sole possible A,B,A pass and the 15-tick selection limit."""
from itertools import permutations, product
from math import ceil
from struct import pack, unpack
import unittest

from parallel.d import tail_rx15 as t, wrap_early_test


class Tail15Tests(unittest.TestCase):
    def setUp(self):
        fixture = wrap_early_test.EarlyTests()
        fixture.setUp()
        self.proof = fixture.proof
        self.costs = dict(samples=[101, 175, 119], body=113)

    def test_synthetic_pilot_input(self):
        def bits(n):
            return unpack('<I',pack('<f',n))[0]
        def value(n):
            return unpack('<f',pack('<I',n))[0]
        step = 250000//(99*15)+1
        self.assertEqual(step,169)
        rate = 99*step
        self.assertLess(14*rate,250000)
        self.assertLess(250000,15*rate)
        upper = value(bits(250000/value(bits(rate)-1))+1)
        self.assertEqual(upper,14.942325592041016)
        self.assertEqual(ceil(upper),15)

    def test_gate_words(self):
        # P is the sole possible publication. A-A and A-light-A cannot
        # pay for the autonomous gap. Permit every other ordering.
        def allowed(word):
            return 'AA' not in word and word not in ('ALA', 'AOA')
        remaining = []
        for six in set(permutations('PLLOAAAA', 6)):
            words = (''.join(six[:3]), ''.join(six[3:]))
            if not all(map(allowed, words)):
                continue
            left = list('PLLO')
            for x in six:
                if x != 'A':
                    left.remove(x)
            self.assertLessEqual(len(left), 1)
            self.assertNotIn('P', left)
            for w in words:
                if 'A' not in w:
                    self.assertNotIn('P', w)
            remaining.append(len(left))
        self.assertEqual(set(remaining), {0, 1})

    def test_maximum(self):
        q = t.bounds(self.proof, self.costs, (231,85,82), 992,632)
        self.assertEqual((q['selection'], q['reti']), (12271,12353))
        self.assertEqual((q['before'], q['earliest']), (11460,11926))
        self.assertEqual(q['branches'], dict(hold=10501, upToOne=11412,
                                              regular=12271, switch=12072))
        raw, sw, fg, _, pre, end = self.proof
        for changes in (False, True):
            times = []
            for old, i, j in product(range(7), range(3,8), range(3,8)):
                returns = 11+1+2+4+(0 if changes else 2)
                left = returns-max(0,old-1)-i-j
                if left < 0:
                    continue
                count = left+1+1+2+(2 if changes else 1)
                price = sw[count] if changes else max(raw[count],fg[count]-31)
                times.append(4999+800+end[old]+pre[i]+pre[j]+price)
            if changes:
                self.assertEqual(max(times)-231, q['before'])
            else:
                self.assertEqual(max(times)+404, q['selection'])

    def test_refund(self):
        # A maximum without a release must not receive the discount.
        self.assertEqual(t.foreground([100,100],[120,400],231), [100,369])
        with self.assertRaisesRegex(ValueError, 'selection horizon'):
            t.bounds(self.proof, self.costs, (233,85,82),992,632)
        with self.assertRaisesRegex(ValueError, 'selection horizon'):
            t.bounds(self.proof, self.costs, (231,85,82),1009,632)

    def test_strict_separation(self):
        for curve, slot, wanted, message in ((3,7,3*977-6-632,'fourth'),
                                              (4,7,3*977-6-2*632-85,'eighth')):
            proof = [list(c) for c in self.proof]
            proof[curve][slot] = wanted
            with self.assertRaisesRegex(ValueError, message):
                t.bounds(proof, self.costs, (231,85,82),992,632)
