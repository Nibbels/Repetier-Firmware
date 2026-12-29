"""Reopen all common phases, even at the three pre-CLI addresses."""
import unittest
from joint import step_third as h
from joint.timer_test import CAPS, COMMON, model


def fixture(tx=84):
    c = model()
    table = {
        0x91e0:(286,287,289,291,293,294,296), 0x92aa:(297,298,313,318,333,339,344),
        0x9338:(323,325,329,330,357,359,361), 0x93aa:(377,378,382,384,386,388,390),
        0xdc9c:(288,293,294,295,296,301,303), 0xe436:(1,538,540,542,544,546,548),
        0xe438:(537,539,541,543,545,547,549), 0xef26:(263,265,267,269,274,276,277),
        0xf08a:(1,448,449,450,455,457,459), 0xf08c:(447,448,449,454,456,458,459),
        0x1f414:(311,312,313,314,319,321,323), 0x277a0:(230,232,233,529,534,535,536),
        0x2b4f6:(1,452,453,454,459,461,463), 0x2b4f8:(451,452,453,458,460,462,463),
        0x32fe2:(300,301,303,304,306,308,310)}
    assert tuple(table)==h.SITES
    p = h.THIRD
    pairs = dict.fromkeys(((p,q) for q in table),COMMON)
    rows = {p:(619,789,800,802,923,1306,1433)}
    return (c[0],tx,1,pairs,table,h.DMS,*c[6:8],rows,c[9],{p:{1:561,2:563}},
            {p:(175,177)},*c[12:])


class Third(unittest.TestCase):
    def setUp(self):
        self.proof = h.s.pwmprice.Proof(h.s.pwmprice.timer.Proof(CAPS))

    def test_orders(self):
        for tx in (74,84):
            out = h.qualify(fixture(tx),{},CAPS)
            self.assertEqual(len(out),15)
            self.assertEqual({p for (pc,p),m in out.items() if m},{0x93aa,0xe438,0xf08c,0x2b4f8})
            phases = h.ready_grid.possible(h.THIRD,1523) & ~h.s.phase.visible(2,2315)
            self.assertEqual(phases.bit_count(),6192)
            self.assertEqual(set(out.values()),{0,phases})
            self.assertTrue(phases & h.s.phase.visible(2,2316))

    def test_entry(self):
        cases = set()
        for kind,(_,times,(i,t),*_) in h.periods(self.proof,fixture(),(h.THIRD,0x1f414),{}):
            j = 1 if times[0]==175 else 2
            self.assertEqual(times[:j],(175,) if j==1 else (9,177))
            self.assertGreaterEqual(i,j)
            if i<7:
                costs = dict(zero=170,age=167,long=165,marked=160,flag=160)
                self.assertEqual(times[i]-t,costs[kind])
                cases.add((j,kind))
        self.assertEqual(len(cases),10)

    def test_clock(self):
        args = self.proof,fixture(),(h.THIRD,0x1f414),{}
        early = h.requirements(*args,clock=1812)['long']
        late = h.requirements(*args,clock=1813)['long']
        self.assertFalse(early)
        self.assertEqual(h.f.corners(late),((259,1183),))
        self.assertEqual(4+1813+1183,3000)
        self.assertRaises(AssertionError,h.requirements,*args,clock=1858)

    def test_dms(self):
        for tx in (74,84):
            row = h.requirements(self.proof,fixture(tx),(h.THIRD,0x93aa),{})
            self.assertEqual(set(row),{'zero','marked','revoked'})
            self.assertFalse(row['revoked'])
            self.assertEqual(bool(row['zero']),tx==84)
            self.assertEqual(h.f.corners(row['marked']),((tx+175,tx+1016),))
        case = fixture()
        changed = (*case[:5],h.DMS|{0x9338:(25,*h.DMS[0x9338][1:])},*case[6:])
        self.assertRaises(AssertionError,h.requirements,self.proof,changed,(h.THIRD,0x9338),{})

    def test_previous(self):
        full,quiet = h.s.B,h.s.pwmprice.tighten(h.s.pwmprice.timer.B[1])
        lengths = [x+y for i,x in enumerate(full) for j,y in enumerate(quiet)
                   if (i-j)%4 in (1,3)]
        self.assertEqual(max(lengths),1488)
        self.assertGreater(full[1]+full[2],max(lengths))
        self.assertEqual(h.limits(),dict(clock=1780,withA=1110,withoutA=2316,overflow=2468))


if __name__=='__main__':
    unittest.main()
