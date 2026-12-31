from unittest import TestCase

from joint import wait_rxleveltail as t

SERVICE = dict(compa=894,compb=1212,overflow=1297)
PAIR = (270,80)


def paths():
    base = dict(old=[177,234,236,349,406,408],fresh=[170,171,172,349,406,408],
                ret=[215,217,218,219,220,221],shortRet=107,afterProbe=115,minimum=235,full=1390)
    owner = base|dict(afterOpen=833,read=[527,581],minimum=240)
    return dict(level=base,
        levelOld=owner|dict(full=1510,old=[222,234,236,349,406,408],
            arm=[535,589],firstOpen=[615,677],minAfterRead=774),
        levelNew=owner|dict(full=1528,old=[240,242,244,349,406,408],
            arm=[553,607],firstOpen=[633,695],minAfterRead=792))


def check(old=None,plain=None):
    q = paths()
    q['levelOld'].update(old or {})
    q['level'].update(plain or {})
    return t.bound(q,('levelOld','levelNew'),t.FRONT)


class LevelTail(TestCase):
    def test_timing(self):
        proof = check()
        self.assertEqual(proof['service'],SERVICE)
        self.assertEqual(proof['first'],1238)
        self.assertEqual([proof[k][3] for k in ('wide','split','prices')],[734,560,626])
        self.assertEqual(proof['remaining'],354)
        self.assertEqual(proof['longMin'],3581)
        for key,lag in [('trial',403),('tight',362)]:
            row = proof[key]
            self.assertEqual((row['lag'],row['tested']),(lag,1480))
            witness = row['closest']
            self.assertEqual((witness['length'],witness['work'],witness['margin']),(2031,1959,72))

    def test_serial(self):
        self.assertEqual(t.serial(0),dict(rx=1,tx=2,clocks=311))
        self.assertEqual(t.serial(34)['clocks']-t.serial(33)['clocks'],82)
        self.assertEqual(t.serial(556)['clocks']-t.serial(555)['clocks'],84)
        for d in (-1,True,0.0):
            self.assertRaises(ValueError,t.serial,d)

    def test_preceding_b(self):
        row = t.geometry(172,SERVICE,339,339,PAIR)
        self.assertEqual(t.off(),(2553,2616))
        self.assertEqual([row[k] for k in ('first','last','offLatest','bLatest','latest')],
                         [2031,3510,522,397,587])
        self.assertEqual(row['priorFrom'],2701)
        for length,cost in ((2700,0),(2701,339)):
            only = row|dict(first=length,last=length)
            self.assertEqual(t.exclude(only,833,170,403)['closest']['prior'],cost)
        self.assertRaises(ValueError,t.geometry,172,SERVICE,339,340,PAIR)
        self.assertRaises(ValueError,t.geometry,172,SERVICE,339,339,(144,80))
        self.assertRaises(ValueError,t.geometry,172,SERVICE|dict(compa=6000),339,339,PAIR)

    def test_limits(self):
        self.assertEqual(check(dict(afterOpen=904))['tight']['closest']['margin'],1)
        self.assertRaises(ValueError,check,dict(afterOpen=905))
        self.assertEqual(check(dict(minAfterRead=704))['longMin'],3511)
        self.assertRaises(ValueError,check,dict(minAfterRead=703))
        self.assertEqual(check(plain=dict(shortRet=148))['first'],1279)
        self.assertRaises(ValueError,check,None,dict(shortRet=149))

    def test_inputs(self):
        for row in [dict(afterProbe=128),dict(minimum=5),dict(fresh=[170,171,172]),
                    dict(shortRet=True),dict(firstOpen=[588,677]),dict(afterOpen=-1)]:
            with self.subTest(row=row):
                self.assertRaises(ValueError,check,row)
        self.assertRaises(ValueError,t.bound,paths(),('levelNew',),t.FRONT)
        self.assertRaises(ValueError,t.bound,paths(),('levelOld','levelNew'),[171]*6)
        for key,pin in t.PINS.items():
            self.assertRaises(ValueError,t.s.load,key,b'{}\n',pin)

    def test_constant_period_with_longer_adc_predecessor(self):
        q = paths()
        for row in q.values():
            row.update(anchor=[572,622])
        args = (q,('levelOld','levelNew'),t.FRONT,407,(270,80),407,85)
        proof = t.bound(*args,period=2632)
        self.assertEqual(proof['first'],1238)
        self.assertEqual(proof['geometry']['last'],3578)
        self.assertEqual(proof['longMin'],proof['remaining']+231+3200)
        self.assertRaises(ValueError,t.bound,*args,period=True)
        self.assertRaises(ValueError,t.bound,*args,period=0)
