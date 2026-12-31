from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxforkwide as w


class ForkWide(TestCase):
    def setUp(self):
        self.calendar=w.grid.calendar(w.FIRST-559,w.END)
        self.minimum=dict(b=232,post=245,overflow=80,rx=66)
        self.prefix=dict(subtractOld=668,subtractNew=686,down=556)
        self.clock=dict(service=dict(compa=1248,compb=1566,overflow=1652),heavy=495,
                        wide=[753,755,757,932,989,991])
        self.single=[583,585,587,717,774,776]
        self.narrow=[555,557,558,734,791,793]
        lows=[3561,3471,3493,3515,3539,3562,3587,3611,3690]
        self.gate=dict(lag=872,limits=dict(rearm=dict(pulse=[2553,2616],turn=[2761,2824])),
                       times={8100+i:dict(low=t) for i,t in enumerate(lows)})
        pos=dict(minimum=359,read=[527,581],arm=[553,607],minAfterRead=1001,
                 old=[240,242,244,349,406,408],fresh=[170,171,172,349,406,408],
                 ret=[215,217,218,219,220,221])
        self.paths=dict(down=dict(minFull=1372),subtractOld=pos,subtractNew=pos,
                        turnOld=dict(read=[1683,1836]),turnNew=dict(read=[1683,1836]))

    def limits(self):
        return w.limits(self.gate,self.paths,self.prefix,self.clock,self.calendar[0],self.minimum)

    def test_return_contradiction(self):
        result=self.limits()
        self.assertEqual(result['ifPosted'],[52186,55813,59582,63307,66888,70493,74121,75559])
        self.assertEqual(result['fromPositive'],[1944,4032])
        self.assertEqual(result['heldThrough'],58656)
        self.assertEqual(result['from8103'],[59240,62821,66426,70054,73707])
        self.assertEqual((result['turn'],result['after']),(75390,78151))
        with patch.object(w,'RETI6',75559),self.assertRaisesRegex(ValueError,'B33626'):
            self.limits()

    def test_lower_prices_and_prefix_required(self):
        self.minimum['rx']=60
        with self.assertRaisesRegex(ValueError,'B33626'):
            self.limits()
        self.minimum['rx']=66
        self.prefix['down']=551
        with self.assertRaisesRegex(ValueError,'B33626'):
            self.limits()

    def test_five_displacements(self):
        self.minimum['b']=240
        with self.assertRaisesRegex(ValueError,'guaranteed openings'):
            self.limits()

    def test_other_pair_tie(self):
        self.gate['limits']['rearm']['pulse'][1]=1944+3471-1246-1248-168
        with self.assertRaisesRegex(ValueError,'Another Timer1 pair'):
            self.limits()

    def check(self,bounds):
        first=w.FIRST
        wide=self.clock['wide']
        classes=dict(plain=(first,w.END,0,wide),
                     held=(first+46667,first+bounds['heldThrough']+1,168,wide),
                     after=(first+bounds['after'],w.END,231,wide))
        return w.reads(self.calendar,self.clock,classes,self.narrow,self.single,bounds)

    def test_all_six(self):
        result=self.check(self.limits())
        self.assertEqual(result['byRun'],[1279,1779,1863])
        self.assertEqual(result['heldNeeded'],[80,81,82,86,87,88])
        self.assertEqual(result['classes']['held'],[1221,1648,1787])
        self.assertEqual(len(result['singleNeeded']),12)
        self.narrow[2]=588
        with self.assertRaisesRegex(ValueError,'narrow pair'):
            self.check(self.limits())

    def test_timing_ties(self):
        bounds=self.limits()
        bounds['single'][0][1]-=1
        with self.assertRaisesRegex(ValueError,'126'):
            self.check(bounds)
        bounds=self.limits()
        bounds['after']=78046
        with self.assertRaisesRegex(ValueError,'120'):
            self.check(bounds)

    def test_only_retained_observations(self):
        base=w.v.C+w.FIRST
        flags=[489+i*3600 for i in range(14)]+[51999,55599,59240,62821,66426,70054,75520,81887]
        timers=[[base+t,base+t,base+t+2000] for t in flags]
        timers[19][2]=base+75520
        a=[[base+s,base+s,base+s+c] for s,c in ((22639,231),(26094,145))]
        data=dict(rows={'17':timers,'21':a})
        cut=dict(nextT=w.FIRST+489,xyz=[6714,0,251])
        for ret in (48789,51589):
            timers[13][2]=base+ret
            self.assertEqual(w.observations(data,cut),[26239,59240,75520,81887])
        for row,j,bad in ((a[1],2,26240),(timers[16],0,59239),(timers[19],2,75521),
                          (timers[21],0,81886),(timers[21],0,82901)):
            old=row[j]
            row[j]=base+bad
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                w.observations(data,cut)
            row[j]=old
