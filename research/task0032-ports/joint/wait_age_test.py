"""Cross-check active Z ages, compare deadlines and the positive pulse code projection."""
from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_age as w


class Age(TestCase):
    def test_stamp_and_credit(self):
        for name,(ticks,state) in dict(
                five=([557617,606181,651744,694306,733867],138),
                one=([721862],142), four=([590576,639330,685083,727835],139),
                reset=([623679,672767,718854],15)).items():
            self.assertEqual(w.stamps(name),(ticks,state))
            for left,delta in product((0,1),(0,1,2,255)):
                price,start,credit,b17,gap = w.forecast(name,left,delta)
                self.assertEqual(credit+ticks[-1],761906)
                self.assertEqual(start+price+180+70,w.line.MATCH[w.CASES[name][3]])
                self.assertEqual(b17+gap,(2+(state&15))*3001)
                self.assertTrue(-1<=gap<=290)
        self.assertRaises(ValueError,w.stamps,'absent')

    def test_threshold(self):
        # With unraised waits, the right phase must not split #16,
        # and #17 must pass the physical age check at its first sample.
        for k in (36012,39013,48016,51017):
            valid = []
            for b17 in range(k-500,k+500):
                b16 = b17-3001
                if b16+290<k and min(3000,k-b16)==3000 and b17+290>=k:
                    valid.append(b17)
            self.assertEqual(valid,list(range(k-290,k+2)))
        self.assertEqual(w.forecast('one',0,10)[-1],4)
        # With 400 cycles less Z latency, #16 would split before #17.
        self.assertEqual(48016-(48012+400-3001),2605)

    def test_selection_code(self):
        for flag,lo in ((-4352,184),(-4288,185)):
            codes = w.next_codes(flag)
            self.assertEqual(codes[lo],[flag,flag+7])
            self.assertEqual(codes[200],[-3384,-3321])
            for code,(a,b) in codes.items():
                self.assertEqual({((t+184)//64+38)*64 for t in range(a,b+1)},
                                 {w.band.flag(code)})
        self.assertRaises(ValueError,w.next_codes,-4400)

    def test_profile(self):
        self.assertEqual(w.targets(),-322)
        self.assertEqual(divmod(20*w.RATIO,1<<23),(0,8388600))
        self.assertEqual(divmod(21*w.RATIO,1<<23),(1,419422))
        self.assertEqual(w.mesh.offset(255,20)-w.mesh.offset(0,20),327)
        self.assertLess(w.mesh.offset(180,20)-w.mesh.offset(0,20),327)
        self.assertLessEqual(322-5,w.band.c.LIMIT)

    def test_program_difference(self):
        row = ({'cases':16},[0x3121c,0x2d65e,0x2ee12,0xd8cc,0xe8fa,0xecda])
        with patch.object(w.line.activation.owners,'check',return_value={'source':'model'}):
            for bad in ([],[({'cases':15},row[1])],[(row[0],row[1][:-1])]):
                with patch.object(w.pair,'collect',return_value=[row]*3+bad):
                    self.assertRaises(AssertionError,w.check,None)
