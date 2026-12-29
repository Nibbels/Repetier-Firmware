from unittest import TestCase

from joint import wait_age as age, wait_align as a


class ProjectedPhases(TestCase):
    def test_from_correction_traces(self):
        for name,(level,b) in zip(('five','four','one'),a.PHASES,strict=True):
            _,origin,credit,b17,gap = age.forecast(name,0,10)
            state,before = a.inputs_for(level,b)
            self.assertEqual(state,age.stamps(name)[1])
            self.assertEqual(b17,b+3001)
            self.assertEqual((level+2)*3001-b17,gap)
            self.assertEqual(b,credit+(-2961-origin))
            if name=='four':
                self.assertEqual((origin,credit),(-4883,34071))
                self.assertNotEqual(before,credit)
                self.assertEqual(before+3001,credit+1922)
            else:
                self.assertEqual(before,credit+(-5962-origin))

    def test_controls(self):
        for level,b in a.PHASES:
            lo,hi = a.grid.w.window(level)
            self.assertLessEqual(lo,b)
            self.assertLessEqual(b,hi)
            for outside in (lo-1,hi+1,False):
                with self.assertRaises(ValueError):
                    a.inputs_for(level,outside)
        with self.assertRaises(ValueError):
            a.inputs_for(15,48016)

    def test_compare_projection(self):
        self.assertEqual(set(age.next_codes(-4352)),set(a.grid.BAND))
        self.assertEqual(a.grid.flag(191),-1344)
