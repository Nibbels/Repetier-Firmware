"""Parking conversions and the first E selection during a motion fault."""
import unittest

from joint import zmove_park as park
from joint.timer_test import CAPS, COMMON, frontier, model

SPLIT = {0x246ce:((1,649,654,656,657,661,663),(1,649,654,656,658,660,662)),
         0x246d0:((648,653,655,656,660,662,664),(648,653,655,657,659,661,663))}


def fixture(tx=84):
    base = model()
    fees = {0x246ce:(1,590,595,597,599,602,604),0x246d0:(589,594,596,598,601,603,605)}
    rows = {0xe7f4:(1,686,692,698,863,946,1373),0xe7f6:(685,691,697,862,945,1372,1378)}
    old = {0xe7f4:{1:506},0xe7f6:{0:505}}
    return ('broad',tx,1,dict.fromkeys(park.PAIRS,COMMON),fees,*base[5:8],rows,base[9],old,{},*base[12:])


class Parking(unittest.TestCase):
    def test_orders(self):
        for tx in (74,84):
            case = fixture(tx)
            def run(proof):
                return frontier.summarize(case,SPLIT,verify=True,evaluate=proof.rectangles)[0]
            self.assertEqual(run(park.zmove.Proof(CAPS)),case[3])
            self.assertFalse(run(park.Proof(CAPS)))

    def test_retain_short_paths(self):
        case = fixture()
        def lines(key,proof):
            return list(proof.timelines(case,key,SPLIT))
        for key in park.PAIRS:
            before = lines(key,park.zmove.Proof(CAPS))
            after = lines(key,park.Proof(CAPS))
            changed = [(x,y) for x,y in zip(before,after,strict=True) if x!=y]
            self.assertEqual(len(changed),1)
            (x,y), = changed
            self.assertEqual(x[3],1)
            self.assertEqual(y,(*x[:3],0,*x[4:]))
            self.assertEqual(y[1][1]+84+33,1212)
            self.assertGreaterEqual(x[1][1]+84+33+x[4],1280)

    def test_bounds(self):
        self.assertEqual(park.envelope(),dict(maxE=1310720,maxXYZ=1<<51))
        self.assertEqual(park.bits(-0.0*(1<<18)),0x80000000)
        self.assertEqual(park.bits(1<<31),0x4f000000)
        self.assertLess(park.bits(5*(1<<18)),0x4f000000)
        self.assertEqual(park.f32((1<<31)-1),1<<31)
        # Reusing the E conversion for XYZ would reject this legal
        # clamped magnitude after a scale change.
        self.assertGreater(park.bits(1<<51),0x4f000000)
        self.assertLess(park.bits(1<<51),0x7f800000)


if __name__=='__main__':
    unittest.main()
