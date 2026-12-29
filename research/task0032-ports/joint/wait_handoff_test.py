"""X44. Check the two COMPB orderings and independent slot arithmetic."""
from unittest import TestCase

from joint import wait_handoff as h


class Handoff(TestCase):
    def test_intervals(self):
        for lag in range(6):
            selected,ack = h.handoff(lag)
            if lag:
                self.assertEqual(selected,-1280)
                self.assertLess(selected,ack)
                self.assertLessEqual(ack,selected+5)
            else:
                self.assertEqual((selected,ack),(-1279,-1279))
        for bad in (-1,6,True,None,1.0):
            self.assertRaises(ValueError,h.handoff,bad)

    def test_guard(self):
        self.assertEqual(h.TIE,2816)
        for t in range(-1,7):
            counter = (213+(-1280+t)//64)%256
            self.assertEqual(counter,192 if t<0 else 193)
        for x in h.p.OFFSETS:
            events = [at for begin,end,_ in h.p.frames(x) for at in (begin,end)]
            self.assertFalse(any(h.TIE<=t<=h.TIE+6 for t in events))
            self.assertLess(-1280+6,-1120)

    def test_foreground(self):
        r = h.bounds()
        self.assertEqual((r['heater'],r['pc'],r['at']),(6,'0xe408',40))
        prices = [231,333,1046]+5*[74,82]
        self.assertEqual(40+3090-sum(prices),706+34)
        self.assertEqual(-3090+706+sum(prices)-6,0)
        self.assertEqual(-1760+2*640,r['space'])
        self.assertEqual(r['space']+2*640,800)

    def test_same_direction(self):
        for x in h.p.OFFSETS:
            r = h.predict(x,False)
            slots = [793,794,795,796,797]
            nested = []
            if x<=3:
                nested.append((25,794+x,82,0xec20+2*x))
                for i in range(2+x,5):
                    slots[i] += 82
            if x<=2:
                nested.append((21,877+x,231,0xec22+2*x))
                for i in range(3+x,5):
                    slots[i] += 231
            if x==1:
                nested.append((26,1110,74,0xec26))
            self.assertEqual(r['places'],slots)
            self.assertEqual(r['services'],nested)
            self.assertEqual(r['reti'],1408+sum(d for n,t,d,p in nested))
            self.assertEqual(r['secondA'],877+x if x<=2 else r['reti']+2)
            self.assertEqual(r['read'],827+x if x<=3 else 1675)

    def test_turn(self):
        for x in h.p.OFFSETS:
            r = h.predict(x,True)
            self.assertEqual(r['places'],[805,888,1120,1195,1196])
            self.assertEqual(r['services'],[(25,805,82,0xec1e),(21,888,231,0xec20),(26,1120,74,0xec22)])
            self.assertEqual((r['read'],r['reti']),(838,1807))

    def test_wire_unchanged(self):
        for x in h.p.OFFSETS:
            f = h.p.frames(x)
            self.assertEqual(f[6][1]-h.p.ZERO,794+x)
            for turn in (False,True):
                read = h.predict(x,turn)['read']
                self.assertGreater(read,794+x)
                self.assertLess(read,f[8][1]-h.p.ZERO)
        for x in (0,-1,11,True,4.0):
            self.assertRaises(ValueError,h.predict,x,False)
