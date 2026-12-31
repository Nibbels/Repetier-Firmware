"""Independent terminal windows and negative controls for variable E flow."""
from math import isqrt
from unittest import TestCase
from unittest.mock import patch

from advance import terminal as t


class Terminal(TestCase):
    def test_deadlines(self):
        results = t.bounds()
        self.assertEqual(list(results),list(range(36,41)))
        for i,row in results.items():
            self.assertEqual(row['prior'],int(i>=39))
            self.assertEqual(row['fresh'],-4)
            for name,count in (('long',4),('short',6),('mixed',7)):
                goal = row['profiles'][name]
                self.assertEqual(goal['pending'],[-count,1])
                self.assertEqual(goal['drainToLast'],18530+(count-1)*(6666+(i-36)*64))

    def test_deletions(self):
        # Either keep this gap or drop it and force the preceding six
        # gaps to be inner. Include every arrangement of line boundaries.
        costs = [47338]+[(16000000+v-1)//v for v in
                         (min(14939,isqrt(480000*k)) for k in range(2,512))]
        minimum = [0]
        for k,c in enumerate(costs,1):
            best = minimum[-1]+c
            if k>=7:
                best = min(best,minimum[k-7]+sum(costs[k-7:k-1]))
            minimum.append(best)
        self.assertEqual(minimum,t.elapsed())
        self.assertEqual(minimum[-1],899538)

    def test_booking_suffix(self):
        # Reconstruct the actual subtract-and-wrap slots. Charge the
        # highest possible ECMP carry into each suffix separately.
        observed = set()
        for n,milli in t.bookings.CAP.items():
            for e in range((milli+999)//1000+1):
                phase = (n-6)*(-e)%n
                slots = []
                for _ in range(6):
                    phase -= e
                    slots.append(int(phase<0))
                    if phase<0:
                        phase += n
                self.assertEqual(phase,0)
                for k in range(1,7):
                    count = sum(slots[-k:])
                    total = count+((2**23-1+count*419431)>>23)
                    self.assertLessEqual(total,t.debit(k))
                    observed.add((k,total))
        self.assertTrue(all((k,t.debit(k)) in observed for k in range(1,7)))

    def test_strict_cut(self):
        times = t.elapsed()
        # At equality the second reverse pulse at I=40 cannot be credited.
        boundary = 47338-19585-6922
        self.assertEqual(t.reverse(times,6922,491,boundary-1)[1],7)
        self.assertEqual(t.reverse(times,6922,491,boundary)[1],8)
        self.assertRaises(ValueError,t.reverse,times,6922,491,47339)
        self.assertRaises(ValueError,t.reverse,times[:128],6922,491,19551)
        # One more prior step or omitting the sixth gap breaks q<=1.
        with patch.object(t,'DEBT',12):
            self.assertEqual(t.forward(times,6922)[0],2)
        times[6] = times[5]
        self.assertEqual(t.forward(times,6922)[0],2)

    def test_energy_and_density(self):
        with patch.object(t.wait_end,'MAX_SLOPE',480001):
            self.assertRaises(AssertionError,t.bounds)
        with patch.dict(t.bookings.CAP,{7:3001}):
            self.assertRaises(AssertionError,t.bounds)
