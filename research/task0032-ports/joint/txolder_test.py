"""X44 #2995, one older A, strict B phases and independent slot counts."""
from itertools import product
import unittest

from joint import later_again_test as ex, txforward_test as tr, txolder as s


WAIT = hex(s.q.WAIT)
STEP = hex(s.STEP)
EARLY = tr.clock([50,49,19,18,17,16,2,1,0],[0,1,672,673,674,675,691,693,694,695])


class EarlierA(unittest.TestCase):
    def test_deadlines(self):
        for price in (74,84):
            site = s.window(s.q.WAIT,tr.WAIT,price,s.REPEATED)
            self.assertEqual(site['elapsed'],[682,793])
            terms = list(s.requirements(ex.example(price),{},ex.ROW))
            x = s.assess(terms,{WAIT:site})
            self.assertEqual((x['ageAfterReti'],x['ageFromSelection']),(350-price,507-price))
            self.assertEqual(x['limiting'],[[WAIT,'0xe438',0]])
            self.assertEqual(x['remaining'],[])
            # For each age convention, one more clock loses the proof.
            for age,gap in ((x['ageAfterReti'],2321),(x['ageFromSelection'],2478)):
                self.assertEqual(gap-age-682,terms[0][3][0])
                self.assertLess(gap-age-1-682,terms[0][3][0])
        self.assertIsNone(s.qualify(('recent',84,2),None,None,None))

    def test_intervening_a(self):
        site = s.window(s.q.WAIT,tr.WAIT,84,s.REPEATED)
        terms = [(WAIT,'0xe438',10196,(1373,636))]
        # Increase only the gross interval with a competing A.
        x = s.assess(terms,{WAIT:site|dict(elapsedWithA=3200)})
        self.assertEqual(x['ageAfterReti'],2321+2478-3200-1373)
        self.assertEqual(x['limiting'],[[WAIT,'0xe438',2]])
        with self.assertRaises(AssertionError):
            s.assess(terms,{WAIT:site|dict(latestPossibleA=2321-266)})

    def test_whole_prefix_cannot_be_replaced_by_last_slot(self):
        site = s.window(s.q.WAIT,tr.WAIT,84,s.SHORT)
        self.assertEqual(site['elapsed'],[84+174,84+174+111])
        self.assertEqual(site['noBFrom'],'previousTX')
        self.assertEqual(s.window(s.STEP,tr.STEP,84,s.FIRST)['elapsed'],[860,971])
        self.assertEqual(s.window(s.STEP,tr.STEP,84,s.REPEATED)['elapsed'],[263,374])

    def test_step_slots(self):
        # Exhaust the three actual openings when A is absent. If T3
        # occurs before B, a B flag can first occur after its selection.
        # Otherwise a T3 itself must start at or before 681.
        x = s.window(s.STEP,tr.STEP,84,s.FIRST)
        cost = {'R':82,'O':87,'H':111,'-':0}
        worst = 0
        for jobs in product('BROH-',repeat=3):
            if jobs.count('B')!=1 or jobs.count('O')>1 or jobs.count('H')>1:
                continue
            cost['B'] = 739 if 'O' in jobs else 850
            b = jobs.index('B')
            first = 0
            initial = 681
            if 'H' in jobs:
                first = jobs.index('H')
                if first<b:
                    initial = 0
                elif 'O' in jobs[first:]:
                    continue
            upper = initial+179+sum(cost[p] for p in jobs[first:])
            self.assertGreater(4097-upper,x['sufficientNextBAtMost'])
            worst = max(worst,upper)
        self.assertEqual(worst,1874)

    def test_phases(self):
        # Count on the timer grid directly, with no phase bitset.
        site = s.window(0xe7f4,EARLY,84,s.REPEATED)
        self.assertEqual(site['latestPossibleA'],1729)
        self.assertEqual(site['sufficientNextBAtMost'],2214)
        limit = site['sufficientNextBAtMost']
        per = [1+(o+63)%4096 for o in range(1532,16385)]
        self.assertEqual(sum(1532<=b<=limit for b in per),2668)
        self.assertEqual(sum(1532<=b<=limit+1 for b in per),2672)
        # One more clock would allow B at the earliest prior instant.
        self.assertEqual(4097-(111+850+3*82+675),limit+1)


if __name__=='__main__':
    unittest.main()
