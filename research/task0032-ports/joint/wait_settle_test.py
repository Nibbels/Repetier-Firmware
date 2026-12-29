"""X44. Endpoint, earlier G1 boundaries, eligibility and direction checks."""
from itertools import product
from unittest import TestCase

from joint import wait_settle as w


class Settle(TestCase):
    def test_strict_cut(self):
        for rewind in range(263):
            row = w.cut(rewind)
            self.assertEqual(row['available'],27787-6923-rewind)
            self.assertGreater(row['available'],row['second'])
            self.assertEqual(row['earlier'],1)
        self.assertEqual(w.cut()['margin'],91)
        self.assertEqual(w.cut(352)['margin'],1)
        self.assertEqual(w.cut(353)['margin'],0)
        self.assertLess(w.cut(354)['margin'],0)

    def test_older(self):
        # Exhaust short partitions. A line end cannot suppress the
        # final gap or two consecutive gaps. Charge the worst rewind.
        maximum = -100
        for d in range(2,15):
            gaps = [47338]+[w.end.end.ceil(16000000,w.end.speed(k)) for k in range(2,d)]
            lead = w.end.end.ceil(w.end.speed(d+1)*152,65536)
            values = []
            for skip in product((False,True),repeat=d-1):
                if skip[0] or any(a and b for a,b in zip(skip,skip[1:])):
                    continue
                elapsed = sum(t for t,x in zip(gaps,skip) if not x)-6923-262
                pulses = len(range(19585,elapsed,6666))
                values.append(1+lead-pulses)
            maximum = max(maximum,max(values))
            if d in (2,3):
                self.assertEqual(max(values),d-2)
        self.assertEqual(maximum,1)
        self.assertEqual(w.cut()['earlier'],maximum)

    def test_eligibility(self):
        # Neither a pulse nor a direction choice can initiate an
        # eligible negative run. In particular -1 after -2 remains
        # enabled, while a lone step against DIR may stay forever.
        for p,d in product(range(-39,40),(-1,1)):
            if not p or (p==-d):
                new,direction = p,d
            else:
                direction = 1 if p>0 else -1
                new = p-d if d==direction else p
            if w.eligible(new,direction):
                self.assertTrue(w.eligible(p,d))
            self.assertEqual(w.eligible(p,d),p<0 and (d<0 or abs(p)>1))
        self.assertFalse(w.eligible(-1,1))
        self.assertTrue(w.eligible(-1,-1))

    def test_last_publication(self):
        # Begin a new eligible section with at most one old open
        # reverse step. The balance cannot stay below -1 at the cut
        # and still finish below -1 after the last service budget.
        a = w.cut()
        for old,p,h,d in product(range(4),range(-1,5),range(3),(-1,1)):
            q = p-old
            if q>=-1 or not w.eligible(q+h,d):
                continue
            t = (1+(d==1))*6922+1
            while t<a['available'] and q+h<0:
                q += 1
                t += 6666
            if q+h<0:
                self.assertGreaterEqual(q,-2)
                self.assertLess(t,27787)
                self.assertGreaterEqual(q+1,-1)

    def test_idle(self):
        self.assertEqual(w.idle()['states'],[(-2,1,1),(-2,2,-1),(-2,2,1),(-3,2,1)])
        for q,h,d in w.STATES:
            self.assertFalse(w.eligible(q+h,d))
            self.assertTrue(w.eligible(q,d))
        self.assertIsNone(w.chains(-2,-1,2))
        self.assertIsNone(w.chains(-2,1,3))
        self.assertEqual(w.chains(-3,1,2),'DP')

    def test_time_windows(self):
        rows = w.bounds()['paths']
        self.assertEqual(len(rows),4)
        for row in rows:
            self.assertEqual(row['atRelease']-row['pending'],row['path'].count('P'))
            self.assertEqual(w.span.MATCHES[row['entry']]-row['directionBy'],row['age'])
            if row['path']=='D':
                self.assertEqual(row['previous'][1],row['directionBy'])
                continue
            # Reconstruct the latest possible D by forward sampling
            # without a pre-existing timer-15 grid.
            final = row['previous'][1]
            latest = max(t for t in range(-12000,final) for shift in (-1,0,1)
                         if ((t+136+shift)//64+42)*64<=final)
            self.assertEqual(latest,-7048)
            self.assertEqual(row['directionBy'],latest)
            self.assertEqual(row['age'],4087)

    def test_invalid(self):
        for x in (-1,0.5,20864):
            self.assertRaises(ValueError,w.cut,x)
        for triple in ((-4,1,2),(-2,0,2),(-2,1,4)):
            self.assertRaises(ValueError,w.chains,*triple)
