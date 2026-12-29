from collections import Counter
from itertools import product
from unittest import TestCase

from joint import wait_powered as w


class Powered(TestCase):
    def test_domain(self):
        for args in ((2,1,74),(False,1,74),(0,0,74),(0,-321,74),(1,321,74),
                     (1,1,75),(1,1,74.0),(1,1,74,71),(1,1,74,True),
                     (1,1,74,0,1),(1,1,78,0,True,True)):
            self.assertRaises(ValueError,w.predict,*args)

    def test_braking_before_and_after(self):
        # The old Z pulse, the remainder and the heater are measured independently.
        for ch,d in product((0,1),range(1,321)):
            left,right = [w.predict(ch,s*d,74) for s in (-1,1)]
            self.assertEqual(left['at'],719 if d<15 else 712)
            self.assertEqual(right['at'],left['at']+12)
            self.assertEqual(left['tail'],593 if d<=15 else 586)
            self.assertEqual(right['tail'],left['tail']-6)
            self.assertEqual(left['first'],(1314 if d<=15 else 1307)+11*ch)
            self.assertEqual(right['first'],left['first']-6)

    def test_phase_and_order(self):
        for ch,d,tx in product((0,1),w.REP,w.GAPS):
            row = w.predict(ch,d,tx)
            first = row['first']
            for x in range(1,tx+1):
                self.assertEqual(x>=row['strictFrom'],first<x+1280)
                self.assertEqual(x>=row['modelFrom'],first<x+1312)
            self.assertLessEqual(first+2*84-33,1470)
            self.assertLess(row['at']-40+first+2*84,3000)
        self.assertEqual(w.predict(0,-15,74)['modelFrom'],3)
        self.assertEqual(w.predict(1,-15,74)['modelFrom'],14)
        self.assertEqual(w.predict(1,-16,74)['modelFrom'],7)
        self.assertEqual(w.predict(1,16,74)['modelFrom'],1)

    def test_neighbours(self):
        for ch,relax,defer in product((0,1),range(71),w.FLAGS):
            first = w.predict(ch,-15,74,relax,defer)['first']
            later = w.predict(ch,-15,74,relax,defer,True)['first']
            self.assertEqual(first,1312+11*ch+2*defer-bool(relax))
            self.assertEqual(later+233,first)
            self.assertLess(later,1281)

    def test_plan_and_totals(self):
        specs = list(w.cases())
        self.assertEqual(len(set(q[1:] for q in specs)),len(specs))
        self.assertEqual({q[1] for q in specs},set(range(-320,321))-{0})
        self.assertEqual(Counter(q[0] for q in specs),
                         dict(phase=2376,distance=636,counter=140,out=148,later=148))
        for ch in (0,1):
            lost = Counter()
            for group,rest,tx,x,order,relax,defer,later in specs:
                row = w.predict(ch,rest,tx,relax,defer,later)
                self.assertGreaterEqual(row['at']-640,40)
                self.assertLess(row['at']-640,205)
                t = row['first']-x-1312
                if t>0 or t==0 and order:
                    lost[group] += 1
            self.assertEqual(lost,dict(phase=257,distance=332,counter=140,out=21) if ch else
                             dict(phase=57,distance=14,counter=70))

    def test_control_ages(self):
        for stage in (10,14):
            _,prior = w.bed.align.inputs_for(stage,dict(w.bed.align.PHASES)[stage])
            age = prior+2*3001
            due = (stage+2)*3001
            self.assertLess(age,due)
            self.assertGreaterEqual(age+290,due)
            self.assertLess(age+2000,due+3001)

    def test_out_and_tie(self):
        for ch,latest in ((0,1314),(1,1325)):
            self.assertEqual(w.predict(ch,-15,74,defer=False)['first'],latest-2)
            self.assertEqual(w.predict(ch,-15,74,later=True)['first'],latest-233)
            for x in range(1,75):
                first = w.predict(ch,-15,74)['first']
                drop = tuple(w.wire.classify(first,x,order)=='dropped' for order in w.FLAGS)
                self.assertEqual(drop,(x<latest-1312,x<=latest-1312))
