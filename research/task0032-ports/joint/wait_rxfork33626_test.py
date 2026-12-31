from unittest import TestCase

from joint import wait_rxfork33626 as f


class Fork33626(TestCase):
    def setUp(self):
        self.gate=dict(lag=872,times={8101:dict(low=3471),8108:dict(low=3690)})
        self.spans=f.intervals(50305,51469,74284,82519,self.gate)
        self.calendar=f.edge.rank.grid.calendar(f.FIRST-559,f.END)
        self.clock=dict(service=dict(compb=1566,overflow=1652),wide=[753,755,757,932,989,991])
        self.single=[583,585,587,717,774,776]
        self.narrow=[555,557,558,734,791,793]
        wide=self.clock['wide']
        self.classes=dict(plain=(f.FIRST,f.END,0,wide),
                          positive=(f.FIRST+20509,f.FIRST+51840,231,[240,242,244,349,406,408]),
                          off=(f.FIRST+22979,f.FIRST+26240,145,wide),
                          held=(f.FIRST+46667,f.FIRST+51840,168,wide),
                          turn=(f.FIRST+75577,f.END,183,[194,230,232,345,402,404]),
                          after=(f.FIRST+78047,f.END,231,wide))

    def check(self):
        return f.reads(self.calendar,self.clock,self.classes,self.narrow,self.single,self.spans)

    def test_inclusive_windows(self):
        self.assertEqual(self.spans,[[51200,52470],[75520,81899],[83772,85589]])
        for t in (49000,51200):
            for flag in (81900,82900):
                self.assertEqual(f.intervals(t,51839,75520,flag,self.gate),self.spans)
        for args in ((48999,51469,74284,82519),(51201,51469,74284,82519),
                     (50305,51840,74284,82519),(50305,51469,75521,82519),
                     (50305,51469,74284,81899),(50305,51469,74284,82901)):
            with self.subTest(args=args):
                self.assertRaises(ValueError,f.intervals,*args,self.gate)

    def test_delay_and_period(self):
        for gate in (self.gate|dict(lag=873),
                     dict(lag=872,times={8101:dict(low=3470),8108:dict(low=3690)}),
                     dict(lag=872,times={8101:dict(low=3471),8108:dict(low=3689)})):
            self.assertRaises(ValueError,f.intervals,50305,51469,74284,82519,gate)

    def test_wide_burst(self):
        result=self.check()
        self.assertEqual(result['byRun'],[1279,1779,1863])
        self.assertEqual(result['classes']['plain'][0],117+495+80+587)
        self.assertEqual(len(result['singleNeeded']),13)
        self.assertIn([80,0,'held'],result['singleNeeded'])
        self.assertIn([120,2,'after'],result['singleNeeded'])
        self.assertIn([131,0,'after'],result['singleNeeded'])

    def test_extra_clock_fails(self):
        self.single[2]+=1
        with self.assertRaisesRegex(ValueError,'1280'):
            self.check()

    def test_selection_endpoint(self):
        # The last allowed RX selection for byte 126 is 80,640 + 1,246.
        self.spans[1][1]=81886
        self.check()
        self.spans[1][1]-=1
        with self.assertRaisesRegex(ValueError,'126'):
            self.check()

    def test_all_three_required(self):
        for j,i in enumerate((80,118,131)):
            with self.subTest(removed=j):
                saved=self.spans.pop(j)
                with self.assertRaisesRegex(ValueError,str(i)):
                    self.check()
                self.spans.insert(j,saved)

    def test_held_tie(self):
        a,b,c,d=self.classes['held']
        self.classes['held']=(a,b+1,c,d)
        with self.assertRaisesRegex(ValueError,'81'):
            self.check()
