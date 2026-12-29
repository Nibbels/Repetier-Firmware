"""Tests for the X44 dispatch accounting. No linked inputs needed."""
from random import Random
import unittest

from joint import timer

frontier = timer.frontier
COMMON = frontier.chain.COMMON
CAPS = {0xd854:(103,108),0xd852:(1,104,109),0x2715c:(106,108),
        0x2715a:(1,107,109),0x1f40e:()}


def model():
    # Selected broad checkpoint rows. Re-open all phases in the region,
    # including those settled separately before the dispatch check.
    table = {
        0x2715a:(1,112,114,119,124,126,127),
        0x2715c:(111,113,118,123,125,126,128),
        0x1f40e:(2,3,314,315,316,317,322),
        0x1f412:(1,312,313,314,315,320,322),
        0xd852:(1,106,111,116,118,119,230),
        0xd854:(105,110,115,117,118,229,234)}
    short = (172,173,174,239,240,861,862)
    fresh = (172,173,174,375,1188,1199,1201),{4:742,5:744}
    rows = {0xec24:(1,828,834,840,1005,1088,1515),
            0xec26:(827,833,839,1004,1087,1514,1520)}
    old = {0xec24:{1:626},0xec26:{0:625}}
    inside = {0xec24:(1,231,233,235,237,240,242),0xec26:(230,232,234,236,239,241,243)}
    keys = [(0xec24,p) for p in (0x2715c,0x1f412,0xd854)] + [(0xec26,p) for p in table]
    return ('broad',84,1,dict.fromkeys(keys,COMMON),table,{},short,fresh,rows,
            timer.B[0],old,inside,13,(204,205,206,224,225,226,227))


class Timer(unittest.TestCase):
    def test_single_charge(self):
        times = (1,627,950,951,952,1153,1154)
        self.assertEqual(timer.dispatch(times,(2,780)),(1,627,948,949,950,1151,1152))
        self.assertEqual(timer.dispatch(times,(7,0)),times)
        with self.assertRaises(AssertionError):
            timer.dispatch(times,(2,949))
        with self.assertRaises(AssertionError):
            timer.dispatch(times,(7,2))

    def test_earliest_positive(self):
        # The sample and four clocks of skew still leave the first
        # service too slow to beat Timer1 twice.
        latest = 128-113+4
        self.assertEqual(latest,19)
        for t in range(3000):
            for elapsed in (1,2,511,626):
                last = t+elapsed
                top = max(min(3000,t+1),last+128)
                if top<3000:
                    self.assertEqual(top,last+128)
                    self.assertLessEqual(top-last-113+4,latest)
        self.assertGreater(93,latest)
        self.assertGreater(7*2+3+5,latest)

    def test_choices(self):
        data = model()
        proof = timer.Proof(CAPS)
        # Both zero remainder and the possible service before RETI stay.
        for key in ((0xec24,0x2715c),(0xec26,0x2715c),(0xec26,0x2715a),(0xec26,0x1f40e)):
            old,p = key
            j = int(old==0xec24)
            found = []
            for price,times,(i,base),slots,a,o in proof.timelines(data,key,{}):
                self.assertEqual((a,o,slots),(231,85,7))
                self.assertIn(tuple(n+2 for n in price),timer.B)
                if j:
                    self.assertEqual(times[0],1)
                if i<7:
                    found.append((i-j,base,times[i]-base))
            if p==0x2715c:
                self.assertIn((1,625+j+108-7,202),found)
                self.assertIn((1,625+j+108,169),found)
            elif p==0x2715a:
                self.assertIn((1,625+107,201),found)
            else:
                self.assertIn((1,625+3,201),found)
                self.assertIn((2,625+314-7,202),found)

    def test_selected_pairs(self):
        case = model()
        masks,_ = frontier.summarize(case,{},evaluate=timer.Proof(CAPS).rectangles,verify=True)
        self.assertEqual(set(masks),{(0xec24,0x1f412),(0xec26,0x1f412),(0xec26,0x2715a)})
        original,_ = frontier.summarize(case,{},evaluate=timer.heat.rectangles)
        self.assertEqual(set(original),set(case[3]))
        self.assertTrue(all(not b & ~original[k] for k,b in masks.items()))
        # Omitting the WAIT proof must lose these particular conclusions.
        untied,_ = frontier.summarize(case,{},evaluate=timer.Proof({}).rectangles)
        self.assertEqual(set(untied),set(case[3])-{(0xec24,0xd854)})

    def test_prices(self):
        rng = Random(2995)
        for _ in range(70):
            times = tuple(sorted(rng.randrange(200,1900) for _ in range(7)))
            i = rng.randrange(8)
            when = i,0 if i==7 else times[i]-170
            args = times,when,rng.choice(timer.B[0]),84,1,COMMON,rng.randrange(8)
            self.assertEqual(frontier.failures(*args),frontier.failures(*args,233,87))
            a,o = rng.choice(((233,87),(231,85)))
            left = frontier.failures(*args,a,o)
            right = frontier.independent(*args,a,o)
            self.assertTrue(frontier.dominates(left,right) and frontier.dominates(right,left))


if __name__=='__main__':
    unittest.main()
