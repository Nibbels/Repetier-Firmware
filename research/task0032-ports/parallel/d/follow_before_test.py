"""Enumerate displacement costs and strict phase transitions independently."""
from itertools import permutations
from unittest import TestCase
from parallel.d.follow_before import check


class Follow(TestCase):
    def test_orders(self):
        for key,jobs in [('lateTimer','BO234'), ('freshTimer','O23')]:
            row = check()[key]
            for order in permutations(jobs):
                pos = [i for i,c in enumerate(order) if c.isdigit()]
                for when in range(len(order)+1):
                    for i,k in enumerate(pos):
                        cost = sum({'O':85,'B':333}.get(c,82) for c in order[:k])
                        new = key == 'freshTimer' and when <= k
                        openings = 2*k if not new else 2*when+202+k-when
                        age = 84+313+392+cost+openings+33
                        self.assertLessEqual(age,row['reads'][i])

    def test_endpoint(self):
        for key in ('lateTimer','freshTimer'):
            row = check()[key]
            delay = row['extraWireGap']
            for tx_age in range(1,85):
                earlier = 640+delay-tx_age+row['lastSelection']
                self.assertLess(earlier,66+2544)
                if tx_age == 1:
                    self.assertEqual(earlier+1,66+2544)
        self.assertEqual(509-84-401,24)
