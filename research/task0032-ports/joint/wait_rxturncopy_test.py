import unittest

from joint import wait_rxturncopy as c


class TurnCopy(unittest.TestCase):
    def setUp(self):
        self.calendar=c.grid.calendar(c.AT,c.FIRST+15359)
        self.nxt=(11,3202,6692,7080,7740)

    def test_interior(self):
        p=c.point(c.FIRST,c.AT,self.nxt,self.calendar,c.LOOP,c.Y)
        self.assertEqual(p['copy'],dict(duration=341,opening=279,delay=278))
        self.assertEqual(p['byte']-p['selectedBy'],67)
        self.assertEqual(p['doneBy']-p['byte'],13)

    def test_exact_tie(self):
        self.assertEqual(c.copy(c.LOOP,c.Y,279)['opening'],281)
        self.assertEqual(c.copy(c.LOOP,c.Y,340)['opening'],341)
        for t in (0,-1,341,342,True):
            with self.assertRaises(ValueError):
                c.copy(c.LOOP,c.Y,t)

    def test_loop_identity(self):
        with self.assertRaises(ValueError):
            c.saved(bytes(8736))
        for i,b in enumerate(c.LOOP):
            alt=bytearray(c.LOOP)
            alt[i]=b^1
            with self.assertRaises(ValueError):
                c.copy(alt,c.Y,278)
        with self.assertRaises(ValueError):
            c.copy(c.LOOP,0xc0,278)

    def test_earlier_interrupt(self):
        for seq in self.calendar:
            k,t,fee=seq[0]
            seq[0]=(k,t-64,fee)
            with self.assertRaises(ValueError):
                c.point(c.FIRST,c.AT,self.nxt,self.calendar,c.LOOP,c.Y)
            seq[0]=(k,t,fee)

    def test_timer_and_fifo(self):
        for i in range(len(self.nxt)):
            alt=list(self.nxt)
            alt[i]-=1
            with self.assertRaises(ValueError):
                c.point(c.FIRST,c.AT,alt,self.calendar,c.LOOP,c.Y)
