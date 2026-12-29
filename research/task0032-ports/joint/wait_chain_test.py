"""Cross-check the controller and ACK16 bounds without a CPU model."""
from itertools import product
from unittest import TestCase

from joint import wait_chain as c


class Chain(TestCase):
    def test_credit(self):
        for x in range(1,11):
            lf = c.deadline(x)
            self.assertEqual(lf+640+22*640,-486+x)
            self.assertGreaterEqual(-3090-lf,12106)
        self.assertEqual(c.deadline(10),-15196)

    def test_tenth(self):
        # Order the higher vectors freely at the first nine opportunities.
        # The tenth must either be TX or require a seventh RX.
        last = 0
        for a,b,o in product(range(2),repeat=3):
            r = 9-a-b-o
            elapsed = (432-165)+231*a+691*b+111*o+82*r
            last = max(last,elapsed)
            self.assertLess(elapsed,(r+1-3-1)*640)
        self.assertEqual(last,c.service(9))
        self.assertGreaterEqual(c.service(9,c.LIMIT|{22:(3,819)}),1920)
        for k in (-1,10,True):
            self.assertRaises(ValueError,c.service,k)

    def test_partial_timers(self):
        # Pick an interval starting inside one isolated wait and
        # ending inside the next. Neither may expose all ten slots.
        suffix = max(1040-t for t in range(1041) if t>=c.OPEN[0])
        prefix = max(t for t in range(1041) if t<=c.OPEN[-1])
        self.assertEqual(suffix+prefix,1307)
        self.assertLess(1040,suffix+prefix)

    def test_distributed_cost(self):
        best = [0]*7
        for flags in product((False,True),repeat=6):
            k = sum(flags)
            work = sum((32+42+5) if f else 640 for f in flags)
            work += 214+4*5+6*236+3*696+116+23*87
            work += min(4*1040,k*(875+432))
            best[k] = max(work,best[k])
        self.assertEqual(best,[c.wall(k,214) for k in range(7)])
        self.assertEqual(max(best),11933)
        self.assertEqual(best.index(max(best)),3)
        self.assertEqual(c.wall(3,214,c.LIMIT|{25:(25,82)}),12107)
        self.assertGreater(c.wall(3,214,chars=7),12106)
        for k in (7,-1,True):
            self.assertRaises(ValueError,c.wall,k,214)

    def test_longer_timer(self):
        # Extend the own duration and the time of the tenth opportunity
        # together. Keep the first opportunity no earlier than 165.
        def maximum(extra):
            values = []
            for k in range(7):
                old = min(4160,1307*k)
                new = min(4*(1040+extra),(1307+2*extra)*k)
                values.append(c.wall(k,214)+new-old)
            return max(values)
        self.assertLess(c.service(9)+28,1920)
        self.assertEqual(maximum(2),11945)
        self.assertEqual(maximum(28),12101)
        self.assertEqual(maximum(29),12107)
