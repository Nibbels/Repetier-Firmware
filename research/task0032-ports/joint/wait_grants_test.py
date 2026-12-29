from unittest import TestCase

from joint import wait_grants as g


class Grants(TestCase):
    def test_wire_edges(self):
        packets = [(15,100,200),(16,300,400)]
        for lo,hi,expected in [(5,99,1),(50,100,0),(110,111,-11),(201,299,1),
                               (200,220,0),(201,300,0),(400,460,0),(401,402,1)]:
            self.assertEqual(g.distance(lo,hi,packets)[0],expected)
        with self.assertRaises(ValueError):
            g.distance(2,1,packets)

    def test_disablement_is_an_extra_service(self):
        d = {'rows':{'26':[(100,100,174),(777,777,838)]}}
        self.assertEqual(g.services(d,[(142,None,g.actual.UDR)]),[838])
        with self.assertRaises(AssertionError):
            g.services(d,[(143,None,g.actual.UDR)])
        with self.assertRaises(AssertionError):
            g.services(d,[(142,None,g.actual.UDR),(819,None,g.actual.UDR)])

    def test_observe_split_writes(self):
        ptr = g.BASE+16*g.WIDTH
        lo,hi = ptr&255,ptr>>8
        d = dict(packets=[[15,0,9]],acknowledgements=[[15,200]],
                 depths=[[10,0,1,0],[150,1,0,0]])
        writes = [[11,2,g.watch.ACTIVE+1,hi,0,0,1,0,0],
                  [13,4,g.watch.ACTIVE,lo,0,0,1,0,hi],
                  [40,g.IN,-1,0,8,8,1,lo,hi],
                  [41,g.CLI,-1,0,8,8,1,lo,hi],
                  [145,6,g.watch.ACTIVE+1,0,0,0,1,lo,hi],
                  [147,8,g.watch.ACTIVE,0,0,0,1,lo,0]]
        self.assertEqual(g.timeline(d,writes),[(40,g.IN,1,ptr),(41,g.CLI,1,ptr)])
        for i,col in [(2,4),(2,6),(3,7),(3,8),(5,3)]:
            bad = [row[:] for row in writes]
            bad[i][col] ^= 1
            with self.assertRaises(AssertionError):
                g.timeline(d,bad)
