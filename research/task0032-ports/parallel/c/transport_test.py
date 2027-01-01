"""Small checks that do not need a full AVR trace."""
from unittest import TestCase

from .transport import RX, TAIL, CMD, storage, snapshot, credits


class Ledger(TestCase):
    def setUp(self):
        self.events = [[688,RX,255,0,0x29fd0,1], [800,TAIL,255,0,0xf662,1],
                       [940,CMD,0,1,0x102a0,1], [1200,CMD,1,0,0xf3e4,0]]
        self.packets = [[15,0,640]]
        self.calls = [1100]
        self.reads = [[640,673,65]]
        self.vectors = [[640,640,722]]

    def audit(self):
        return storage(self.events,self.reads,self.vectors,self.packets,self.calls)

    def test_wrap(self):
        rx = self.audit()
        self.assertEqual((rx['rxPeak'],rx['longestInRing'],rx['fifoPeak']), (1,112,1))
        tx, depth = ([1000]*7,[1030],[1670],[1036]), ([1,1160],[1,0])
        def at(t):
            return snapshot(t,rx,tx,depth)
        self.assertEqual(at(799)['unread'],1)
        self.assertEqual(at(800)['unread'],0)
        self.assertEqual(at(1030)['txRing'],7)
        self.assertEqual(at(1030)['txHardware'],1)
        self.assertEqual(at(1036)['txRing'],6)
        self.assertEqual(at(1160)['motion'],0)
        self.assertEqual(at(1160)['fifo'],1)
        self.assertEqual(at(1200)['fifo'],0)

    def test_broken_order(self):
        for i,k,v in [(0,2,0),(0,0,673),(1,3,1),(2,0,1101),(3,3,1)]:
            old = self.events[i][k]
            self.events[i][k] = v
            with self.assertRaises(AssertionError):
                self.audit()
            self.events[i][k] = old

    def test_wire_later_than_dispatch(self):
        lines = [['ok 15',1000,1000,4350,5100]]
        args = self.packets, [[15,5100]], [940], self.calls, [1200], lines
        self.assertEqual(credits(*args)[0][6:], [5100,1100,1200])
        for i,v in [(0,'ok 16'),(2,1001),(1,1111),(4,5101)]:
            old = lines[0][i]
            lines[0][i] = v
            with self.assertRaises(AssertionError):
                credits(*args)
            lines[0][i] = old
