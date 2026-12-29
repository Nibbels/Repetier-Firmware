from itertools import product
from unittest import TestCase
from unittest.mock import patch

from joint import wait_directrx as w


class Direct(TestCase):
    def test_graph(self):
        a,b,c,d = ((n,()) for n in range(4))
        g = {a:[b,c],b:[d],c:[],d:[]}
        self.assertEqual(w.prefix(g,a,{a,b,c},{0:1}),({a,b,d},{d}))
        self.assertEqual(w.prefix(g,a,{a,b,c},{})[1],{c,d})
        self.assertRaises(AssertionError,w.prefix,g,a,{a,b,c},{0:3})
        self.assertRaises(AssertionError,w.prefix,{a:[b],b:[a]},a,{a,b},{})

    def test_no_double_count(self):
        # Direct higher, Timer1 with one or more nested higher, Timer1
        # with a nested TX and an early return without an opening.
        choices = [(0,1,0),(1,1,0),(1,3,0),(1,0,1),(1,0,0)]
        for sequence in product(choices,repeat=5):
            direct = sum(1 for t,h,x in sequence if not x)
            non_timer = sum(h for t,h,x in sequence)
            exceptions = sum(t and not (h or x) for t,h,x in sequence)
            self.assertLessEqual(direct,non_timer+exceptions)
            if not exceptions:
                self.assertLessEqual(direct,non_timer)
        self.assertGreater(direct,non_timer)

    def test_unchanged_budget(self):
        for own,k,mode in product((990,4873,4883,5797,12945),range(7),w.clock.MODES):
            t,before,after = w.direct(own,k,mode)
            self.assertEqual((t,before),w.clock.bound(own,k,mode))
            self.assertEqual(before-after,2+t//3001)
        self.assertEqual(w.direct(4885,6),(110221,296,258))
        self.assertEqual(w.direct(4895,6),(110231,296,258))

    def test_interval_and_failure(self):
        with patch.object(w,'direct',return_value=(0,1,0)):
            self.assertEqual(w.costs([641,1249],1300)[0][:2],[None,0])
            self.assertEqual(w.costs([641,1250],1300)[0][:3],[None,1,0])
        for pts,end in (([],639),([640],1000),([1000],1000)):
            self.assertRaises(ValueError,w.costs,pts,end)
        self.assertRaises(ValueError,w.minimum,{},-1)
        rows = {(i,j):[None]*6+[1] for j in range(1,23) for i in range(j)}
        self.assertEqual(w.minimum(rows,0),(7,(22,)))
        self.assertEqual(w.minimum(rows,1),(6,(22,)))
