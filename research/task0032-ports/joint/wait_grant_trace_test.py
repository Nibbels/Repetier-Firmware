"""Fresh Timer1, sample consume, marker and RX timing controls without ZIPs."""
from types import SimpleNamespace
from unittest import TestCase

from joint import wait_grant_trace as g


class Grant(TestCase):
    def setUp(self):
        self.cpu = g.core(g.wait_train.Train)(SimpleNamespace(initial=bytearray(0x2200)))

    def test_cli(self):
        for pc in (0xe432,0xe434):
            path = [(g.BEGIN,0),(pc,38),(0xe436,39),(g.CLI,40)]
            g.selection(path,40)
            for early in (-60,0,10,38,39,41):
                self.assertRaises(AssertionError,g.selection,path,early)

    def test_expired_sample(self):
        c = self.cpu
        c.prepare(1,1,'stale',84)
        c.put(0x88d,0x25)
        c.grant(1,1,'stale',200)
        for addr in (0x88d,0x7ec,0x7ed,0x98,0x9a,0x4fe,0x71,0x17d6,0x809,0xaa2):
            c.mem[addr] ^= 1
            self.assertRaises(AssertionError,c.grant,1,1,'stale',200)
            c.mem[addr] ^= 1
        self.assertRaises(AssertionError,c.grant,1,1,'stale',341)
        c.renew = 2006
        self.assertRaises(AssertionError,c.grant,1,1,'stale',200)

    def test_fresh_sample(self):
        c = self.cpu
        c.prepare(1,3,'current',84)
        c.put(0x88d,5)
        c.put(0x7ed,144)
        c.renew = 2006
        c.put(0x9a,14506,2)
        c.grant(1,3,'current',392)
        self.assertRaises(AssertionError,c.grant,1,3,'current',393)
        for addr in (0x88d,0x7ed,0x9a,0x4fe):
            c.mem[addr] ^= 1
            self.assertRaises(AssertionError,c.grant,1,3,'current',392)
            c.mem[addr] ^= 1

    def test_resync(self):
        c = self.cpu
        c.put(g.tx.FLAGS,128)
        self.assertEqual(c.publication(78),0)
        self.assertRaises(AssertionError,c.publication,84)
        c.put(0x626,2)
        self.assertRaises(AssertionError,c.publication,78)
        c.put(g.tx.FLAGS,0)
        self.assertRaises(AssertionError,c.publication,84)
        c.mem[0x526:0x528] = bytes(g.RX)
        self.assertEqual(c.publication(84),2)

    def test_wire(self):
        for offset in (1,84):
            events = g.stream(list,offset)
            self.assertEqual(events[0],(32+offset,640+offset,g.RX[0]))
            self.assertEqual(events[2][1],1920+offset)
        valid = dict(first=1087,second=1171,reads=[1120,1204],end=1253)
        for change in (dict(first=723,reads=[756,1204]),dict(end=1280),dict(end=1204),
                       dict(second=1179,reads=[1120,1212]),dict(reads=[1120,1205])):
            self.assertRaises(AssertionError,g.frame_checks,None,84,valid|change)
