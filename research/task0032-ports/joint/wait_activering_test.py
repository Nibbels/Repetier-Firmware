import unittest

from joint import wait_activering as r


class RingTest(unittest.TestCase):
    def test_last_full_even_at_wrap(self):
        # At each of the d publications allow every legal drop before
        # and after it. Keep only states able to end at occupancy 63.
        states = {(size,size,0,size) for size in range(64)}
        for d in range(6):
            valid = [(start,tx,low) for start,q,tx,low in states if q==63]
            self.assertTrue(valid)
            self.assertEqual(max(tx for _,tx,_ in valid),d)
            self.assertGreaterEqual(min(low for _,_,low in valid),63-d)
            for start,tx,low in valid:
                self.assertEqual(start+d-tx,63)
                self.assertLessEqual(7*(tx+1)+tx,r.span(d))
            states = {(start,q-k+1-j,tx+k+j,min(low,q-k,q-k+1-j))
                      for start,q,tx,low in states
                      for k in range(max(q-62,0),q+1) if q-k+1>=63-(5-d)
                      for j in range(q-k+2) if q-k+1-j>=63-(5-d)}

    def test_last_slot(self):
        info = dict(wrapper=45,prefix=9,suffix=20,success=3,stale=6,profile=[(131,72)])
        self.assertEqual(r.cases(info),[285,294,274,254,234,214,194])
        for bad in (-1,6,True):
            with self.assertRaises(ValueError):
                r.span(bad)

    def test_each_tag_is_required(self):
        paths = {'active':{0:4859,2:4960,7:9933,15:10714},'null':{0:1944,13:8479}}
        self.assertEqual(r.price(paths,0),0)
        self.assertEqual(r.price(paths,1),11180)
        self.assertEqual(r.price(paths,294),2311647)
        for tag,value in ((4,6158),(7,9938),(12,6939),(15,10719)):
            with self.assertRaises(ValueError):
                r.price(dict(paths,active={tag:value}),294)

    def test_timer_boundary(self):
        row = dict(fixed=14925,allows=2377308)
        def lag(n):
            return r.finish.combine([row],[6619*n+3780*80+781*81],47523)[0]
        self.assertEqual(lag(294),dict(firstBy=3076815,ageTicks=3137778,ms=198))
        self.assertEqual(lag(298)['ms'],200)
        with self.assertRaises(ValueError):
            lag(299)
