"""Directed extrema, blocked entry, publication order and V2 input controls."""
from itertools import product
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_job as job

class Job(unittest.TestCase):
    def test_positions(self):
        xs = job.moves()
        self.assertEqual(len(xs),257)
        self.assertEqual(xs[:4],(1432,30,61,91))
        self.assertEqual(list(job.travel((4,2,2,3))),[4,3,2,3])
        self.assertEqual((xs[88-14],int(job.scaled(15)),xs[89-14]),(2255,2285,2286))
        self.assertEqual(len(list(job.travel(xs))),9175)

    def test_wrong_packet(self):
        packets = job.binary.packets()
        for bad in (packets[1],packets[0][:-2]+b'\0\0'):
            with patch.object(job.binary,'packets',return_value=[bad]+packets[1:]):
                self.assertRaises(AssertionError,job.moves)

    def test_correct_checksum_wrong_axis(self):
        packets = job.binary.packets()
        packet = job.binary.encoded(job.struct.pack('<HHHHfff',0x11dd,0,15,1,0.2,0.0125,5880))
        with patch.object(job.binary,'packets',return_value=[packet]+packets[1:]):
            self.assertRaises(AssertionError,job.moves)

    def test_column_and_rounding(self):
        x = (2285,5333)
        p = job.local.Profile(x,(4500,7600),((0,10000),(20000,0)))
        self.assertEqual(job.directed(job.heights(p,job.moves()[:75],6000)),(0,0))
        self.assertEqual(job.directed(job.heights(p,job.moves()[:76])),(3,0))
        # One step less than 1432 is too small to guarantee constancy.
        p = job.local.Profile((1431,2285),(4500,7600),((10000,0),(0,0)))
        self.assertEqual(job.directed(job.heights(p,job.moves()[:4])),(11,0))

    def test_fixture(self):
        p = job.profile()
        self.assertEqual(p.depths[0][:3],(0,8,0))
        track = list(job.heights(p,job.moves()))
        self.assertEqual((track[0],min(track),track[-1]),(0,-8,-2))
        self.assertEqual(job.directed(track),(8,6))

    def test_opposite_directions(self):
        xs = (1432,30,5333)
        p = job.local.Profile((2285,5333),(4500,7600),((810,0),(0,0)))
        self.assertEqual(job.bound(p,xs),dict(fall=0,rise=810,movableDown=0,settledUp=842))
        p = job.local.Profile((2285,5333),(4500,7600),((0,322),(0,0)),-50)
        self.assertEqual(job.bound(p,xs),dict(fall=322,rise=0,movableDown=322,settledUp=33))
        self.assertTrue(job.sense.delays(-321,0,True,False))
        self.assertFalse(job.sense.delays(-321,-1,True,False))
        self.assertTrue(job.sense.delays(-322,-1,True,False))

    def test_subsequences(self):
        for hs in product(range(3),repeat=5):
            deltas = [v-w for j,w in enumerate(hs) for v in hs[:j+1]]
            self.assertEqual(job.directed(hs),(max(deltas),-min(deltas)))
            for mask in range(1,32):
                sub = [v for i,v in enumerate(hs) if mask>>i&1]
                self.assertTrue(all(x<=y for x,y in zip(job.directed(sub),job.directed(hs))))

    def test_clipped_start(self):
        # The lower stop is a fixed applied coordinate while nominal Z is
        # constant. Permit arbitrary stalls including a transient upper stop.
        for hs in product(range(-2,1),repeat=4):
            fall,rise = job.directed(hs)
            for lower in range(-3,2):
                for a0 in range(lower,3):
                    if a0>hs[0] and a0!=lower:
                        continue
                    states = {(a0,0,True)}
                    for h in hs:
                        after = set()
                        for a,s,can_grow in states:
                            for grow in range(1+can_grow):
                                q = h+s+grow
                                if a>lower:
                                    self.assertLessEqual(a-q,fall)
                                if a0>=hs[0]:
                                    self.assertLessEqual(q-a,rise+1)
                                for b in range(max(lower,min(q,a)),max(q,a)+1):
                                    after.add((b,s+grow,(can_grow and not grow) or b==q))
                        states = after

    def test_excluded_histories(self):
        # A downward offset reset or an old upper-stop residual which is
        # suddenly released invalidates the corresponding directed claim.
        self.assertTrue(job.sense.delays(-1,job.mesh.offset(300),True,False))
        self.assertTrue(job.sense.delays(400,0,True,False))

if __name__=='__main__':
    unittest.main()
