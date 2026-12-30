from unittest import TestCase

from joint import wait_rxpostfg as p


class PostFg(TestCase):
    start = dict(feature=0,unused=0,high=128,samples=0,at=4398221)

    def test_feature_clock(self):
        self.assertEqual(p.pressure(self.start,p.BEGIN),[28152])
        self.assertEqual(p.pressure(self.start,5980889),[28152])
        self.assertEqual(p.pressure(self.start,5980890),[28152,28348])
        self.assertEqual(p.pressure(self.start,p.END),[28152,28348])
        self.assertRaises(ValueError,p.pressure,self.start,p.END+1)
        self.assertRaises(ValueError,p.pressure,self.start,p.BEGIN-1)

    def test_stale(self):
        for key,value in dict(feature=1,unused=1,high=0,samples=1,at=p.date(27962)).items():
            self.assertRaises(ValueError,p.pressure,self.start|{key:value},p.END)
        self.assertRaises(ValueError,p.pressure,self.start|dict(samples=2),p.BEGIN)
        self.assertRaises(ValueError,p.pressure,self.start|dict(samples=False),p.BEGIN)

    def test_bed(self):
        mem = bytearray(8704)
        mem[0x358] = 1
        mem[0x7ec] = 250
        self.assertEqual(p.bed(mem),dict(channel=1,target=0,request=0))
        self.assertRaises(ValueError,p.bed,mem[:-1])
        for offset in (0x358,0x362,0x363,0x364,0x365,0x7ed):
            damaged = mem.copy()
            damaged[offset] ^= 1
            self.assertRaises(ValueError,p.bed,damaged)

    def test_pins(self):
        self.assertRaises(ValueError,p.profile,b'WAIT_ACTIVEDIRECT {}\n')
        self.assertRaises(ValueError,p.initial,[])
        for name,pin in p.PINS.items():
            self.assertRaises(ValueError,p.s.load,name,b'{}\n',pin)
