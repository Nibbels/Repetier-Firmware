"""Taken edge only, non-additive selection clocks and the loss boundary."""
from unittest import TestCase

from joint import wait_slots as w


class Slots(TestCase):
    def test_isolate_wait(self):
        w.branch(0xecd6,0xecda,True,False)
        for pc in (0xec0c,0xed04,0xed0e,0xecd8):
            self.assertRaises(ValueError,w.branch,pc,0xecda,True,False)
        for masked,enabled in ((False,False),(False,True),(True,True)):
            self.assertRaises(ValueError,w.branch,0xecd6,0xecda,masked,enabled)
        self.assertRaises(ValueError,w.branch,0xecd6,0xecd8,True,False)

    def test_both_positions(self):
        for tx in (74,84):
            for later in (0,1):
                for n in range(3):
                    a = (120,1144)[later]-(4 if tx==84 else 0)
                    t = tx+137
                    read = None
                    if n:
                        t += 1
                        for _ in range(n):
                            t += 1
                            if a<=t:
                                t += 231
                                a = 1<<30
                            elif read is None:
                                self.assertLess(t,640)
                                read = t+33
                                t += 82
                        t += 1
                    reti = t+474
                    t = reti+392
                    if read is None:
                        if a<=t:
                            t += 233
                        read = t+33
                    self.assertEqual((read,reti),w.expected(tx,later,n))

    def test_single_loses_one_more(self):
        for tx in (74,84):
            for event_first in (True,False):
                positions = {}
                for n in range(3):
                    read,_ = w.expected(tx,0,n)
                    positions[n] = [i for i in range(1,tx+1)
                                    if w.overlap.classify(read,i,event_first)=='dropped']
                self.assertEqual(positions[1],positions[0]+[tx-43+int(event_first)])
                self.assertFalse(positions[2])
                self.assertLess(w.expected(tx,0,2)[0]+49,640)
                self.assertLess(w.expected(tx,1,2)[0]+49,640)

    def test_outside_experiment(self):
        for args in ((61,0,1),(84,2,2),(84,1,3),(74,0,-1)):
            self.assertRaises(ValueError,w.expected,*args)
        self.assertRaises(ValueError,w.check,'.',jobs=0)
