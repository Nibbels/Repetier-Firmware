"""Direction, singleton hold and the two different UART bounds."""
from unittest import TestCase

from joint import wait_reverse as w


class Reversals(TestCase):
    def test_compare(self):
        self.assertEqual(w.outcome('held'),(-1,1,5,'stop'))
        self.assertEqual(w.outcome('drain'),(-1,-1,7,'turn'))
        self.assertEqual(w.outcome('turn'),(-2,-1,7,'turn'))
        self.assertEqual(w.outcome('reverse'),(0,-1,7,'step'))
        self.assertEqual(w.outcome('forward'),(0,1,7,'step'))
        self.assertEqual(w.outcome('empty'),(0,1,5,'stop'))
        self.assertRaises(KeyError,w.outcome,'unknown')

    def test_boundaries(self):
        for state,held in [('held',10),('turn',25),('drain',28),('empty',0)]:
            for tx in (74,84):
                for event_first in (True,False):
                    first = tx+1038+w.COST[state]
                    counts = w.expected(first,tx,event_first)
                    self.assertEqual(counts['dropped'],0)
                    self.assertEqual(counts['retained'],max(0,held+tx-84))
                    self.assertEqual(sum(counts.values()),tx)
        for tx in (74,84):
            for event_first in (True,False):
                early = w.expected(tx+1038+w.COST['reverse'],tx,event_first)
                self.assertEqual(early['dropped'],tx-44+int(event_first))
                self.assertEqual(early['strict'],11)
                self.assertEqual(w.expected(tx+1036,tx,event_first)['strict'],tx)
