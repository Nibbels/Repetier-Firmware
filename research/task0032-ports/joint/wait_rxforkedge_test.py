from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxforkedge as f


class ForkEdge(TestCase):
    def setUp(self):
        self.calendar=f.rank.grid.calendar(f.FIRST-559,f.END)
        wide=[555,557,558,734,791,793]
        self.clock=dict(service=dict(compb=1368,overflow=1453),wide=wide)
        self.classes=dict(plain=(f.FIRST,f.END,0,wide),
                          held=(f.FIRST+46667,f.FIRST+59520,168,wide),
                          turn=(f.FIRST+75686,f.END,183,[194,230,232,345,402,404]),
                          after=(f.FIRST+78156,f.END,231,wide))

    def test_limit(self):
        result=f.check(self.calendar,self.clock,self.classes)
        self.assertEqual(result['byRun'],[1250,1796,1880])
        self.assertEqual(result['classes']['turn'][0],1220)
        self.assertIn(121,result['trimmed'])

    def test_latest_held_exclusive(self):
        a,b,c,d=self.classes['held']
        self.classes['held']=(a,b+1,c,d)
        self.assertRaises(ValueError,f.check,self.calendar,self.clock,self.classes)

    def test_reverse_tie(self):
        # At i=120 the old pair is eligible at +76800. The last allowed
        # selection is +78046. A tie may still take priority.
        a,b,c,d=self.classes['after']
        self.classes['after']=(f.FIRST+78047,b,c,d)
        f.check(self.calendar,self.clock,self.classes)
        self.classes['after']=(f.FIRST+78046,b,c,d)
        self.assertRaises(ValueError,f.check,self.calendar,self.clock,self.classes)

    def test_turn_localization(self):
        a,b,c,_=self.classes['turn']
        self.classes['turn']=(a,b,c,self.clock['wide'])
        self.assertRaises(ValueError,f.check,self.calendar,self.clock,self.classes)

    def test_predecessor_required(self):
        original=f.tr.eligible
        def untrimmed(t,u,cal,service):
            return original(t,u,self.calendar,service)
        with patch.object(f.tr,'eligible',untrimmed):
            self.assertRaises(ValueError,f.check,self.calendar,self.clock,self.classes)

    def test_input_bounds(self):
        t=f.v.C+f.FIRST
        flags=[489]+list(range(4000,58000,3600))+[59691]
        timings=[[t+q,t+q,t+q+2000] for q in flags]
        a=[]
        for i,c in ((6,145),(13,168)):
            p=timings[i][1]+550
            a.extend([[p,p,p+231],[p+2600,p+2600,p+2600+c]])
        data=dict(rows={'17':timings,'21':a})
        cut=dict(nextT=f.FIRST+489,xyz=[6714,0,251])
        self.assertEqual(f.observations(data,cut)['notBefore'],59691)
        timings[-1][0]-=1
        self.assertRaises(ValueError,f.observations,data,cut)
        timings[-1][0]+=1
        a[1][-1]+=1
        self.assertRaises(ValueError,f.observations,data,cut)
