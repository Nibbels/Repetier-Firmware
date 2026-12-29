"""X44. Queue-count bounds independent of timer cadence."""
from hashlib import sha256
from itertools import product
from unittest import TestCase

from joint import wait_occupancy as q


class Occupancy(TestCase):
    def test_reference(self):
        xs = q.job.moves()
        self.assertEqual(len(xs),257)
        self.assertEqual(xs[:8],(1432,30,61,91,122,152,183,213))
        self.assertEqual(sha256(b''.join(q.job.binary.packets()[:256])).hexdigest(),
                         '0262606d11c0fd8ca2093642265d6eacfccb26ecd7d1d676843e103e8150f613')

    def test_bound_and_first_wait(self):
        rows = q.sweep(256)
        self.assertEqual([r['before'] for r in rows[:7]],[0,5,6,7,8,9,10])
        self.assertEqual([r['after'] for r in rows[:7]],[5,6,7,8,9,10,11])
        self.assertEqual(rows[35]['line'],50)
        self.assertEqual((rows[35]['before'],rows[35]['after']),(39,40))
        self.assertEqual(rows[36]['line'],51)
        self.assertTrue(all(r['before']==40 for r in rows[36:]))
        self.assertRaises(ValueError,q.append,40,True)

    def test_warmups_restart(self):
        self.assertEqual(q.append(0,False),(1,0))
        self.assertEqual(q.append(0,True),(5,4))
        for depth in range(1,40):
            for relaxed in (False,True):
                self.assertEqual(q.append(depth,relaxed),(depth+1,0))
        final = q.sweep(7)[-1]
        self.assertEqual(final['cumulativeWarm'],28)
        self.assertEqual(final['warmAtPeak'],4)

    def test_explicit_queue(self):
        # Independent slot enumeration with arbitrary retirements, skipped
        # and admitted commands. Delayed/blocked service is allowed.
        live = {((),0)}
        for row in q.sweep(7):
            nxt = set()
            for queue,total in live:
                for i in range(len(queue)+1):
                    rest = queue[i:]
                    nxt.add((rest,total))
                    nxt.add((rest+('G',),total))
                    if not rest:
                        nxt.add((('W','W','W','W','G'),total+4))
            live = nxt
            self.assertEqual(max(len(entries) for entries,n in live),row['after'])
            self.assertEqual(max(n for entries,n in live),row['cumulativeWarm'])
            self.assertEqual(max(n for entries,n in live if len(entries)==row['after']),row['warmAtPeak'])

    def test_pending_n15(self):
        result = q.retained([-1402,31,30])
        self.assertEqual(result['pending'],[3,4,5,6,7])
        self.assertEqual(result['active'],3)
        self.assertEqual(result['withoutWarmup'],3)
        # Reversed direction alone does not establish a difference in absolute steps.
        for steps in ([-31,31,30],[1402,31,31],[0,31,30],[1,2],[-1,True,3]):
            self.assertRaises(ValueError,q.retained,steps)

    def test_domain(self):
        for value in (True,-1,1.5):
            self.assertRaises(ValueError,q.ceiling,value)
        for value in (0,257,False):
            self.assertRaises(ValueError,q.sweep,value)
        for count,relaxed in product((-1,False,40),(True,False)):
            self.assertRaises(ValueError,q.append,count,relaxed)
        self.assertRaises(ValueError,q.append,0,1)
