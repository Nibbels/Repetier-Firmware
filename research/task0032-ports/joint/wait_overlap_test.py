"""X44 event ordering at the FIFO and shift-register boundaries."""
from unittest import TestCase

from joint import wait_overlap as w


class Overlap(TestCase):
    def test_equal_edges(self):
        for tx in (74,84):
            read = tx+1269
            for event_first in (True,False):
                outcomes = [w.classify(read,i,event_first) for i in range(1,tx+1)]
                self.assertEqual(outcomes.count('strict'),11)
                self.assertEqual(outcomes.count('dropped'),tx-44+int(event_first))
                self.assertEqual(outcomes.count('retained'),33-int(event_first))
                self.assertEqual(w.classify(read,tx-43,event_first),
                                 'dropped' if event_first else 'retained')
                self.assertEqual(w.classify(read,tx-11,event_first),'retained')

    def test_later_step(self):
        for tx in (74,84):
            for i in range(1,tx+1):
                self.assertEqual(w.classify(tx+1036,i,True),'strict')
                self.assertEqual(w.classify(tx+1036,i,False),'strict')

    def test_scope(self):
        for args in ((1353,0,True),(1353,85,False),(1353,10,1)):
            self.assertRaises(AssertionError,w.classify,*args)
