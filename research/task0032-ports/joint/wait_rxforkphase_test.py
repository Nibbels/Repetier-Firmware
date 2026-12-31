from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxforkphase as p


class Phase(TestCase):
    def setUp(self):
        self.calendar=p.grid.calendar(p.FIRST-559,p.END)
        self.minimum=dict(b=232,post=245,overflow=80,rx=66)
        self.prefix=dict(subtractOld=668,subtractNew=686,down=556)
        self.paths=dict(down=dict(minFull=1372))
        lows=[3561,3471,3493,3515,3539,3562]
        self.gate=dict(times={8100+i:dict(low=t) for i,t in enumerate(lows)})

    def posted(self,d):
        return p.posted(d,self.gate,self.paths,self.prefix,self.calendar[0],self.minimum)

    def test_strict_minimum(self):
        pairs=[(self.posted(d),d) for d in range(-320,320)]
        self.assertEqual(min(pairs),(75261,49))
        self.assertEqual(max(pairs),(75625,309))
        self.assertEqual(pairs[320],(75559,0))
        with patch.object(p,'RETI6',75261),self.assertRaisesRegex(ValueError,'Post'):
            self.posted(49)

    def test_independent_absolute_clock(self):
        for d in p.SHIFTS:
            t=52186
            for i,low in enumerate((3561,3471,3493,3515,3539,3562,1372)):
                end=t+(556 if i else 668)
                rx=any(t<d+j*640<end for j in range(132))
                b=any(t<at-p.FIRST<end for _,at,_ in self.calendar[0])
                t+=low+66*rx+232*b
            self.assertEqual(self.posted(d),t,d)

    def test_two_flag8_floors(self):
        for d in (-320,0,237,319):
            flag=max(81498,81261+d)
            row=dict(stop8093=26054-d,flag8103=59495-d,return8106=75260-d,flag8108=flag-d)
            self.assertEqual(p.conditions(d,row),(26054,59495,75260,flag))
            for key,change in [('stop8093',1),('flag8103',-1),('return8106',1),('flag8108',-1)]:
                with self.assertRaises(ValueError):
                    p.conditions(d,row|{key:row[key]+change})
            with self.assertRaises(ValueError):
                p.conditions(d,row|dict(flag8108=83464-d))

    def test_unbound_sweep(self):
        with self.assertRaisesRegex(ValueError,'Missing phase'):
            p.compare({})
        rows={d:dict(peak=500,flag8103=59999,held=52000,flag8108=82000) for d in p.SHIFTS}
        with self.assertRaisesRegex(ValueError,'Different phase sweep'):
            p.compare(rows)

    def test_hold_price_and_failure(self):
        wide=[753,755,757,932,989,991]
        clock=dict(service=dict(compb=1566,overflow=1652))
        narrow=[555,557,558,734,791,793]
        single=[583,585,587,717,774,776]
        classes=dict(held=(p.FIRST+46667,p.FIRST+58397,168,wide))
        def evaluate():
            return p.early(0,self.calendar,clock,classes,narrow,single)
        self.assertEqual(evaluate()['held'],[33626]*3+[33627]*3)
        self.assertEqual(evaluate()['byRun'],[1221,1648,1787])
        single[2]+=59
        with self.assertRaisesRegex(ValueError,'Early deadline'):
            evaluate()
