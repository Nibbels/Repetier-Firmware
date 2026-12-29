from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_firstpump as f


class Host(TestCase):
    def test_strict_delay(self):
        self.assertEqual(f.host(),dict(wait=240000,begin=250001,first=250641,last=264081))

    def test_early_start(self):
        queue = f.binary.Stream.queue
        def early(h,earliest):
            queue(h,earliest-1)
        with patch.object(f.binary.Stream,'queue',early):
            self.assertRaises(AssertionError,f.host)

    def test_ascii_binary(self):
        body,crc = f.RESET.rstrip().split(b'*')
        check = 0
        for b in body:
            check ^= b
        self.assertEqual(check,int(crc))
        self.assertEqual(f.OK+f.gap.reply(15),b'ok\r\nok 15\r\n')
        self.assertEqual(f.gap.PACKETS[0][:8],bytes.fromhex('cd1100000f000100'))


class Carry(TestCase):
    def test_charge(self):
        b = f.drain(693)
        self.assertEqual(b['windows'],140)
        self.assertEqual(b['work'],81*693+60*850+16*85+63*714+140*557)
        self.assertEqual(b['margin'],8545)
        self.assertEqual(f.drain(693,618)['margin'],5)
        self.assertEqual(f.drain(693,619)['margin'],-135)
        self.assertLess(b['margin']-b['timer']*557,0)

    def test_start_flag_and_divisors(self):
        for key,p in (('timer',3001),('pwm',4096),('overflow',16384)):
            for n in range(1,20):
                for d in (-1,0,1):
                    self.assertEqual(f.drain(693,horizon=n*p+d)[key],2+n-(d<0))

    def test_distinct_charges(self):
        # Each finished foreground excursion contains at least one independent
        # service. A Timer1 cut before its first opening can finish the prefix.
        choices = [(1,0,0),(0,1,0),(0,0,1),(1,1,1),(0,2,1)]
        tight = 0
        for sequence in product(choices,repeat=5):
            tx,b,o = map(sum,zip(*sequence))
            self.assertLessEqual(len(sequence)+1,tx+b+o+1)
            tight += len(sequence)==tx+b+o
        self.assertEqual(tight,3**5)

    def test_old_ring(self):
        for n in range(1,64):
            self.assertEqual(f.drain(693,old=n)['margin'],8545+(63-n)*(714+557))
        for args in ((0,),(-1,),(693,False),(693,1,0),(693,3,64),(693,3,4,0)):
            self.assertRaises(ValueError,f.drain,*args)
