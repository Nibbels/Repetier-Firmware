from unittest import TestCase

from joint import wait_rxforkpair32 as p


class Pair32(TestCase):
    def setUp(self):
        self.calendar=p.w.grid.calendar(p.FIRST-559,p.w.END)
        self.clock=dict(service=dict(compa=1248,compb=1566,overflow=1652),heavy=495,
                        wide=[753,755,757,932,989,991])
        self.single=[583,585,587,717,774,776]
        self.turn=[194,230,232,345,402,404]
        self.minimum=dict(b=232,post=245,overflow=80,rx=66)
        self.lows=[3515,3539,3562,3587]

    def flags(self,floor=p.FLAG3):
        return {d:p.earliest(d,self.lows,556,self.calendar[0],self.minimum,floor)
                for d in range(-320,320)}

    def price(self,flags,**options):
        return p.price(self.calendar,self.clock,self.single,self.turn,flags,1683,2761,**options)

    def test_calendar_stays_fixed(self):
        for delta,flag in self.flags().items():
            t=59495
            for low in self.lows:
                rx=any(t<i*640+delta<t+556 for i in range(132))
                b=any(t<at-p.FIRST<t+556 for _,at,_ in self.calendar[0])
                t+=low+66*rx+232*b
            self.assertEqual(flag,t,delta)

    def test_ties_at_both_ends(self):
        def jobs(t):
            return p.eligible(t,0,self.calendar,self.clock['service'])[1]
        both=[(33632,495),(9037,80)]
        self.assertEqual(jobs(75270),both[1:])
        self.assertEqual(jobs(75271),both)
        self.assertEqual(jobs(77093),both)
        self.assertEqual(jobs(77094),both[:1])
        self.assertEqual(jobs(77157),both[:1])
        self.assertEqual(jobs(77158),[])

    def test_pair_and_b_only(self):
        result=self.price(self.flags())
        self.assertEqual(result['byRun'],[1279,1779,1863])
        self.assertEqual(result['classes'],dict(plain=[1279,1706,1845],
                                               turn=[1220,1359,1443],after=[933,1779,1863]))
        self.assertEqual((result['pairCases'],result['pairMargin']),(1823,(1,293,120)))
        self.assertEqual((result['earlyCases'],result['earlyMargin']),(63,(20,-284,121,-62)))

    def test_ties_fail(self):
        with self.assertRaisesRegex(ValueError,'after.*293.*120'):
            self.price(self.flags(59494))
        with self.assertRaisesRegex(ValueError,'plain.*-249.*118'):
            self.price(self.flags(),reti6=75272)
        with self.assertRaisesRegex(ValueError,'after.*122'):
            self.price(self.flags(),flag8=79969)

    def test_all_phases_required(self):
        flags=self.flags()
        del flags[319]
        with self.assertRaisesRegex(ValueError,'Missing phase'):
            self.price(flags)
        for d in (-321,320,False):
            with self.assertRaisesRegex(ValueError,'Different phase'):
                p.earliest(d,self.lows,556,self.calendar[0],self.minimum)
