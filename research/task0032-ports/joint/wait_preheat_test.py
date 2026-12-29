"""X44. Controls for the ACK-to-planner projection and the narrow host window."""
from itertools import product
from unittest import TestCase

from joint import wait_preheat as p


class Preheat(TestCase):
    def test_domain(self):
        for points,end in (([],640),([640],650),([640,639],700),([0],641),
                           ([700],700),([654,654],700),([False],1000),([641],700)):
            self.assertRaises(ValueError,p.windows,points,end)
        for args in ((True,1999,False),(641,1999,False),(-1,1999,False),
                     (1,2001,True),(320,2000,1)):
            self.assertRaises(ValueError,p.Watch.stream,None,*args)
        for args in (('other',0),('direct',False),('direct',-1),('single',41)):
            self.assertRaises(ValueError,p.Probe.run_case,None,*args)

    def test_regular_grid(self):
        end = 17500
        # The closed 608 or 566 intervals include both endpoints.
        points = list(range(642,end,2))
        actual = p.windows(points,end)
        self.assertEqual(p.windows([1,639,640]+points,end),actual)
        for row,per in zip(actual,(305,284),strict=True):
            def diff(n):
                return len(points)-n*per-p.column.bound(end,n,'mixed')[1]
            n = row['through']
            self.assertGreater(diff(n),0)
            self.assertLessEqual(diff(n+1),0)
            self.assertEqual((row['slack'],row['next']),(diff(n),diff(n+1)))
            self.assertEqual(row['at14'],len(points)-14*per)
            self.assertEqual(row['at21'],len(points)-21*per)

    def test_host_latest(self):
        self.assertEqual(p.host_bound(),(42240,56320))
        base = 10000+3*22*640
        for offset,prior in product((0,10,26239,26240,26241,65536),(-1000,0,640,1280)):
            pub = base+offset
            ack15 = pub+prior
            end = max(base+2*22*640,ack15+640)+22*640
            rows = p.job.host(ack15,end-640)
            self.assertEqual(rows[5][2],rows[6][1])
            self.assertLessEqual(rows[5][2]-pub,42240)
            self.assertLessEqual(rows[6][2]-pub,56320)
        # One later credit need not keep N21 adjacent to N20.
        rows = p.job.host(base,base+42240-639)
        self.assertEqual(rows[6][1]-rows[5][2],1)

    def test_no_access_to_old_slot_or_sender(self):
        c = object.__new__(p.Probe)
        c.inside,c.old,c.active,c.retry = True,39,True,False
        for a in (0x524,0x525,0xc1,0xc6,p.TX,p.TX+63,0x66a,0x66b):
            self.assertRaises(AssertionError,c.transport,a)
        for a in (0xc63,0xc63+65*39-1):
            self.assertRaises(AssertionError,c.read,a)
        c.transport(p.RX)
        c.inside = False
        c.transport(0x66a)
