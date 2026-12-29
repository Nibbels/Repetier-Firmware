"""Independent byte geometry and interrupt timing checks for the two-interrupt slice."""
from unittest import TestCase

from joint import wait_prior as p


class Prior(TestCase):
    def test_wire(self):
        for x in p.OFFSETS:
            f = p.frames(x)
            self.assertEqual(bytes(v for a,b,v in f),p.packet.QUEUED[-5:]+p.packet.pkt.PACKET[:5])
            self.assertTrue(all(b-a==608 for a,b,v in f))
            self.assertTrue(all(c-b==32 for (a,b,_),(c,d,_) in zip(f,f[1:])))
            self.assertEqual(f[6][1]-p.ZERO,794+x)
            self.assertEqual(f[9][0]-p.ZERO,2106+x)
            self.assertLess(-2450+640+640,f[4][1]-p.ZERO)

    def test_invalid(self):
        for x in (0,-1,11,True,2.0):
            self.assertRaises(ValueError,p.frames,x)
            self.assertRaises(ValueError,p.predicted,x,False,False,False)

    def test_reopen(self):
        for defer in (False,True):
            for op in ('sei','reti'):
                self.assertFalse(p.eligible(op,(),defer))
            self.assertTrue(p.eligible('nop',(),defer))
            self.assertTrue(p.eligible('out',('0x3e','r10'),defer))
            self.assertEqual(p.eligible('out',('0x3f','r10'),defer),not defer)

    def test_loss(self):
        for defer in (False,True):
            t = 794+74+611+366+2*defer+231+2+33
            for event_first in (False,True):
                for x in p.OFFSETS:
                    read,loss = p.predicted(x,defer,event_first,False)
                    self.assertEqual(t,read)
                    self.assertEqual(loss,x<=4+2*defer+event_first)

    def test_direction(self):
        for x in p.OFFSETS:
            read = 790+12+(0 if x<=8 else 74+1+231+1)+33
            for event_first in (False,True):
                for defer in (False,True):
                    self.assertEqual(p.predicted(x,defer,event_first,True),(read,False))
