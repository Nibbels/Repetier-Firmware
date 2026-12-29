"""Empty queue: independently cover entry, cadence and RX service order."""
from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_vacant as v


class Vacant(TestCase):
    def test_distance_and_idle_reset(self):
        for state,d,steps,t in product(v.pulse.STATES,(-1,1),range(1,323),(0,102033,102034)):
            level = 15 if t>=102034 or (d<0)!=(state>15) else state%16
            while level<15 and steps<16-level:
                level += 1
            self.assertEqual(v.level(state,d*steps,t),level)
        for args in ((16,1,1),(143,-1,1),(1,0,1),(0,-323,30)):
            self.assertRaises(ValueError,v.level,*args)

    def test_empty_never_implies_dispatch(self):
        for sign,n,step in product((-1,1),range(1,323),(0,1)):
            route = v.entry.route(sign*n,sign*step,True,320)
            self.assertEqual(route is None,n-step>320)
            route = v.entry.route(0,-sign*(n-step),True,320)
            self.assertEqual(route,'zeroTarget' if n!=step else 'settled')
        cases = list(v.cases())
        self.assertEqual(len(set(cases)),len(cases))
        self.assertEqual(len(cases),936)
        self.assertEqual({m for m,*_ in cases},set(v.pulse.MOTORS))

    def test_last_permitted_credit(self):
        r = v.bounds()
        horizon = max(row['timerFrom'] for row in r['oneA'].values())
        for counter,base in product((1522,1523,1524),(3001,3002,3003,3004)):
            for gap in (61,74,78,84):
                p = counter+gap+610+4
                top = min(3000,max(6002-base,p+1))
                self.assertEqual(top-counter-4>=horizon,
                                 counter<=1523 and base+counter<=4525)
                for level in range(16):
                    if counter<=1523 and base+counter<=4525:
                        due = v.c.deadline.retry(base,p,level)
                        self.assertGreater(due,p)
                        self.assertGreaterEqual(min(3000,due),counter+4+horizon)

    def test_order_and_first_gap(self):
        rows = [(old,prefix,0) for old,prefix in product(v.COST.values(),v.FRESH.values())]
        rows.extend((v.COST['future'],0,s) for s in set(v.clear.wait_reverse.COST.values()))
        for (old,prefix,a),tx in product(rows,(61,74,78,84)):
            bound = v.limit(old,prefix,a,tx)
            for x,where in product(range(1,tx+1),range(4)):
                t = tx+old+392
                for i in range(3):
                    if i==where:
                        t += prefix or a+2
                    self.assertLessEqual(t,bound['last'])
                    self.assertLess(t,1532)
                    if a:
                        self.assertLess(t,bound['timerFrom'])
                    if x>=bound['strictFrom']:
                        self.assertLess(t+33,x+(i+2)*640)
                    if x>=bound['modelFrom']:
                        self.assertLess(t+33,x+(i+3)*640-608)
                    t += 82
                    if t<x+(i+1)*640:
                        break
                    t += 1 if prefix and i>=where else 2
                self.assertLessEqual(t,bound['end'])
                self.assertLess(t,x+640*(i+1))

    def test_strict_comparisons(self):
        r = v.bounds()
        self.assertEqual(r['off']['retry']['strictFrom'],31)
        self.assertEqual(r['off']['retry']['modelFrom'],1)
        self.assertEqual(r['off']['unsplit']['first'],1278)
        row = r['oneA']['reverse']
        self.assertEqual(row['first'],row['strictFrom']-1+1280)
        self.assertEqual(row['first'],row['modelFrom']-1+1312)
        for args in ((610,202,0),(602,170,145),(595,0,232),(595,0,0,85)):
            self.assertRaises(ValueError,v.limit,*args)
        with patch.dict(v.FRESH,credit=202):
            self.assertRaises(AssertionError,v.bounds)
