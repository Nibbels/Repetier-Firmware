from hashlib import sha256
from unittest import TestCase

from joint import wait_rxrasterspan as r, wait_rxrastercut_test as cut
from joint import wait_rxrastergrid_test as grid


class RasterSpan(TestCase):
    def setUp(self):
        self.plan = r.z.plan(17)
        self.at = cut.first()|dict(step=1434,descriptor=sha256(r.x.SLOTS[1]).hexdigest())
        self.env = dict(byRun=[1258,1571,1655],prices=grid.PRICES,pairs=[[28040,4719322,7639,350]])
        self.proof = dict(pair=350,pairs=[28040])

    def test_inheritance(self):
        r.entrance(self.at,self.plan)
        for key in ('lead','descriptor','phase','mask','energy','completed','braking','delay',
                    'pending','neutral','fifo','received','step'):
            with self.subTest(key=key):
                self.assertRaises(ValueError,r.entrance,self.at|{key:None},self.plan)
        self.assertRaises(ValueError,r.entrance,self.at,self.plan|dict(stable=False))
        self.assertRaises(ValueError,r.entrance,self.at,self.plan|dict(start=3037))

    def test_packet(self):
        self.assertEqual(r.packet(62,self.at,4785115,self.env,self.proof),63450)
        self.assertRaises(ValueError,r.packet,62,self.at,4721665,self.env,self.proof)
        self.assertRaises(ValueError,r.packet,62,self.at,4785115,self.env,self.proof|dict(pairs=[]))
        self.assertRaises(ValueError,r.packet,62,self.at,4785115,self.env,self.proof|dict(pair=349))

    def test_spacing(self):
        paths = {k:dict(head=163,anchor=[anchor,800],afterProbe=115,full=2000)
                 for k,anchor in zip(r.KINDS,[572,572,684,702],strict=True)}
        clocks = dict(lag=739,wall=9296,off=5167)
        limits = r.motion(paths,clocks,self.at,self.plan)
        self.assertEqual(limits['stop'],4785115)
        self.assertEqual(limits['bookings'],[1441,1449,1456])
        self.assertEqual(limits['clearance'],26465)
        edge = limits['clearance']+clocks['off']-r.rx.GAP
        self.assertRaises(ValueError,r.motion,paths,clocks|dict(off=edge),self.at,self.plan)

    def test_reports(self):
        for name,pin in r.PINS.items():
            self.assertRaises(ValueError,r.s.load,name,b'{}\n',pin)
