"""N15 activation, phasing, service count and negative controls."""
from unittest import TestCase

from joint import wait_rxfirste as e


class FirstE(TestCase):
    def test_cut(self):
        def read(*args):
            return {}
        mem = bytearray(8704)
        mem[e.s.B:e.s.B+65] = e.s.SLOT
        mem[0xa35:0xa46] = e.E
        mem[0x6e] = 5
        self.assertEqual(e.checked(read,(),mem,b'')['mask'],5)
        for k in [0x6e,0x809,0xa69,0x466,e.s.B+58,*range(0xa35,0xa46),*range(0x7da,0x7e2)]:
            mem[k] ^= 1
            self.assertRaises(ValueError,e.checked,read,(),mem,b'')
            mem[k] ^= 1

    def test_old_target(self):
        for d in (0,1):
            self.assertEqual(e.chain(True,d),(d,['wait','dir','pulse','pulse','off']))
            self.assertEqual(e.chain(False,d),(d,['pulse','off']))
        for d in (2,255):
            self.assertEqual(e.chain(True,d),(37,['dir','pulse','pulse','off']))
            self.assertEqual(e.chain(False,d),(2,['pulse','off']))
        for d in (-1,256,False):
            self.assertRaises(ValueError,e.chain,True,d)

    def test_phases(self):
        for d in (0,1,2,37,41):
            for counter in range(256):
                t = 666+64*counter
                flags = {e.flag(t+p,d) for p in range(64)}
                self.assertEqual(flags,{t+64*(d+1)})
        self.assertRaises(ValueError,e.flag,666,40)
        self.assertEqual(e.flag(2039642+132,41),2042458)

    def test_counter_tick_at_end_of_in(self):
        for kind in ('wait','dir','pulse'):
            q,d,_ = e.A[kind]
            tick = 666+64*200
            start = tick-q-1
            self.assertEqual(e.next_flag(start-1,kind),tick+64*d)
            self.assertEqual(e.next_flag(start,kind),tick+64*(d+1))
            self.assertEqual(e.next_flag(start,kind)-e.flag(start+q,d),64)
        self.assertRaises(ValueError,e.next_flag,0,'off')

    def test_service(self):
        for d,expected in ((0,1695),(2,1539)):
            jobs = e.chain(True,d)[1]+2*e.chain(False,d)[1]
            self.assertEqual(sum(e.A[k][2] for k in jobs),expected)
            self.assertEqual(jobs.count('pulse'),4)
        self.assertEqual(e.separation(3963),34419)
        self.assertLess(e.separation(6641),349*137)
        for n in (6642,-1,True):
            self.assertRaises(ValueError,e.separation,n)
