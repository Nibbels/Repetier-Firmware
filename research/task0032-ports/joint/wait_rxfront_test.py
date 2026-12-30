from unittest import TestCase

from joint import wait_rxfront as front


class Foreground(TestCase):
    def test_occupied_slots(self):
        for j in range(7):
            self.assertEqual(front.bound(j),374+2*j)
            self.assertEqual(front.bound(j,'zeroE'),398+2*j)
            self.assertEqual(front.bound(j,'bothOff'),335+2*j)
        self.assertEqual(front.bound(0,'general'),455)
        self.assertEqual(front.bound(2,'noHeater'),322)
        for j in (-1,7,True,1.0):
            self.assertRaises(ValueError,front.bound,j)
        self.assertRaises(ValueError,front.bound,0,'unknown')

    def test_propagation(self):
        # A site restriction must also reach an open predecessor.
        a,b,c = 1,front.WAIT,front.HEAT
        rows = {a:(2,)+(501,)*6,b:(449,)*7,c:(368,)*7}
        arcs = {a:{(2,b),(1,c)}}
        price = {b:(208,)*7}
        curve = front.combine(rows,arcs,set(),price)
        self.assertEqual(curve[0],(368,[hex(c)]))
        self.assertEqual(curve[1],(369,[hex(a)]))
        self.assertEqual(front.combine(rows,arcs,set(),{})[1][0],451)
        self.assertEqual(front.combine(rows,arcs,{c},price)[1][0],210)
        # When even one context has a blocked continuation, the original
        # prefix bound on the predecessor remains necessary.
        self.assertEqual(front.combine(rows,{},set(),price)[1][0],501)

    def test_tied_origins_and_cycle(self):
        rows = {p:(1,2,3,4,5,6,7) for p in (1,2)}
        self.assertEqual(front.combine(rows,{1:{(1,2)},2:{(1,1)}},set(),{}),
                         [(i,['0x1','0x2']) for i in range(1,8)])
