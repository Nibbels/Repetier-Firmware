from unittest import TestCase

from joint import wait_rxturncut as c


class TurnCut(TestCase):
    def test_calendar(self):
        self.assertEqual(tuple(c.grid.TIMES),c.FIRST)
        self.assertEqual(set(c.PINS),set(c.CUTS)|set(c.HEADS)|{c.EXTRA,c.INSIDE})
        for i,at in enumerate(c.CUTS):
            packet,step,t,b,o,*_ = c.CLOCKS[at]
            self.assertEqual((packet,step),(107+i,c.STEPS[i]))
            self.assertLess(at,min(c.FIRST[i],t,b,o))
            self.assertGreater(c.FIRST[i]+c.TAIL,b)
        self.assertEqual(c.CLOCKS[c.EXTRA][:2],(118,3526))
        self.assertEqual(c.CLOCKS[c.INSIDE][:2],(107,3202))
        self.assertRaises(ValueError,c.verify,{'at':c.INSIDE},{})
        self.assertRaises(ValueError,c.table,bytes(8736))
        self.assertRaises(ValueError,c.slot,72)
        self.assertEqual(c.slot(74)-c.slot(75),39*65)

    def test_timer(self):
        row = dict(mask=519,flags=0,nextA=2560,counter0=8,ocrA=39,
                   at=512,nextO=16384,nextB=4096,compa=[[-256,-255,-110],[0,1,232]])
        c.timer(row)
        c.timer(row|dict(nextB=440,flags=4))
        for key,value in dict(mask=517,flags=4,nextA=2561,counter0=9,ocrA=40).items():
            with self.subTest(key=key):
                self.assertRaises(ValueError,c.timer,row|{key:value})
        inactive = row|dict(mask=517,nextA=None,ocrA=255,compa=[[-2560,-2559,-2328],[0,1,169]])
        c.timer(inactive)
        self.assertRaises(ValueError,c.timer,inactive|dict(ocrA=39))

    def test_depths(self):
        windows = [[107,100,150],[108,240,290]]
        events = [(120,28,27,0x28484),(270,27,28,0x1707a)]
        args = (windows,75,28,[28,27])
        self.assertEqual(c.queue(events,*args),
                         dict(minimum=27,last=28,removed=1,published=1,windows=[27,27]))
        self.assertRaises(ValueError,c.queue,events[::-1],*args)
        self.assertRaises(ValueError,c.queue,[(100,28,27,0x1707a)],*args)
        self.assertRaises(ValueError,c.queue,events,windows[:-1],*args[1:])
        self.assertRaises(ValueError,c.queue,events,windows,75,28,[28,28])

    def test_advance(self):
        states = [c.motion.initial(k,x,c.CLOCKS[at][-1])
                  for k,(at,x) in enumerate(zip(c.CUTS,c.STEPS,strict=True),107)]
        self.assertEqual([r['packet'] for r in states if r['pending']],[111])
        self.assertEqual([r['packet'] for r in states if r['mask']==519],[114,121])
        self.assertEqual(states[4]['pending'],65535)
        self.assertEqual(states[11]['step'],3525)

    def test_settled_z(self):
        before = c.settled(4048,0)
        after = c.settled(4073,-1)
        self.assertEqual(before,dict(xyz=[2676,0,256],z=[256,256,0,0,0]))
        self.assertEqual(after,dict(xyz=[2701,0,255],z=[255,256,0,-1,-1]))
        self.assertRaises(ValueError,c.same,after|dict(at=13103529,z=[255,256,0,-1,0]),after)
        for correction in (-2,1,False):
            self.assertRaises(ValueError,c.settled,4073,correction)

    def test_next_correction(self):
        self.assertEqual(c.settled(4445,-2,-1),dict(xyz=[3073,0,254],z=[254,256,0,-2,-2]))
        self.assertEqual(c.settled(4445,-2,-1),c.settled(4445,-2,-2))
        for previous in (0,-3,False):
            self.assertRaises(ValueError,c.settled,4445,-2,previous)

    def test_feature_tick(self):
        pin = (0x36304,8687,'memory')
        row = dict(at=15592034,pc=pin[0],sp=pin[1],memory=pin[2],irq=0,enabled=1,
                   skip=False,sticky=False,ticks=0x100,samples=0,high=128,unused=0,
                   counter=196,nextB=c.DATE(30695),tool=0x2a1,temperature=[190.,210.],
                   bed=dict(channel=1,target=0,request=0),wrap=c.h.prior.WRAP,
                   cleared=7308325,mask3=2,mask5=0,flags3=0,targets=[41830,41832])
        args = (pin,0,row['targets'])
        c.fixed(row,*args,0x100)
        self.assertRaises(ValueError,c.fixed,row,*args)
        self.assertRaises(ValueError,c.fixed,row|dict(ticks=0),*args,0x100)
        self.assertRaises(ValueError,c.fixed,row|dict(ticks=257),*args,257)
