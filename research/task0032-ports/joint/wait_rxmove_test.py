import struct
import unittest

from joint import wait_rxmove as proof


class Move(unittest.TestCase):
    def test_strict_witnesses(self):
        for i in range(proof.COUNT):
            bound,steps = proof.floor(i,38308,232,82)
            prior = 38308
            for b,rx,later in steps:
                self.assertLessEqual(rx,i-22)
                last = proof.LF+640*rx
                self.assertLess(last+1279+49,prior)
                self.assertEqual(b,len(range(25306,last,4096)))
                self.assertEqual(later,38308+232*b+82*rx)
                prior = later
            self.assertEqual(prior,bound)
            self.assertEqual(bound>10640+i*640+1279,i<46)
        for k in (-1,True,110):
            self.assertRaises(ValueError,proof.floor,k,38308,232,82)

    def test_boundaries(self):
        self.assertEqual(proof.floor(41,38308,232,82),(38308,[]))
        self.assertEqual(proof.floor(45,38308,232,82),
                         (41122,[[3,20,40644],[4,23,41122]]))
        self.assertEqual(proof.floor(46,38308,232,82),
                         (41204,[[3,20,40644],[4,23,41122],[4,24,41204]]))
        self.assertLess(proof.checks(38308,0,82)['closed'],46)
        self.assertLess(proof.checks(38308,232,0)['closed'],44)

    def test_settings(self):
        mem = bytearray(8704)
        for k,v in proof.memory().items():
            mem[k] = v
        def start(mem,sp):
            return {}
        self.assertEqual(proof.check(mem,0,start),dict(retained=136))
        for k in proof.memory().keys()-{*range(0x6c0,0x6cc),0x168e}:
            mem[k] ^= 1
            self.assertRaises(ValueError,proof.check,mem,0,start)
            mem[k] ^= 1
        self.assertEqual(proof.draft(True),struct.pack('<ffff',.2,0,.2,.0125)+bytes(32))
        self.assertEqual(proof.draft(False),struct.pack('<ffff',.2,0,.2,0)+bytes(32))

    def test_idle(self):
        state = dict(commands=7,edges=10704,xyz=[1432,0,256],xy=[1432,0,1432,0],
                     z=[256,256,0,0,0],e=0,queued=0,lines=0,terminal=0,loss=0)
        rows = [[t,t+5,t+622] for t in range(120230387,proof.C,3001)]
        data = dict(states=[None]*3+[dict(state,at=t) for t in (proof.M,proof.C)],
                    rows={'17':rows})
        self.assertEqual(proof.relaxed(data)['regular'],78)
        rows[10][0] += 1
        self.assertRaises(AssertionError,proof.relaxed,data)
        rows[10][0] -= 1
        data['states'][3]['z'][3] = 1
        self.assertRaises(AssertionError,proof.relaxed,data)
