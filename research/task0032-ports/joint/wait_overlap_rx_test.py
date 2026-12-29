import unittest

from joint import wait_overlap_rx as w


class Overlap(unittest.TestCase):
    def test_strictly_after_completion(self):
        points = list(range(1281,1289))
        self.assertEqual(w.forced(points),344)
        self.assertEqual(w.forced(points,tx=True),418)
        for bad in (points[:-1],[1280]+points[1:],points+[1288],points[::-1],[]):
            with self.assertRaises(ValueError):
                w.forced(bad)
        with self.assertRaises(ValueError):
            w.forced(points,641)
        with self.assertRaises(ValueError):
            w.forced(points,tx=1)

    def test_actual_frame_grid(self):
        first,last,count = w.wire_span()
        self.assertEqual((first,last,count),(-13894,-488,22*4*32))
        for t in (-7934,-4903,-2961):
            for r in range(-488,-453):
                ends = [r-640*i for i in range(22)]
                self.assertEqual(sum(t<u<=t+1280 for u in ends),2)
                self.assertGreaterEqual(sum(t<u<t+1380 for u in ends),2)

    def test_last_reachable_tick(self):
        # Four active pulses, queued successor, short OCR start.
        self.assertEqual(w.admission('four',1485,34071,11,180),(-4903,-4787,-116))
        self.assertEqual(w.admission('four',1485,34071,11,296),(-4903,-4903,0))
        self.assertEqual(w.admission('four',1485,34071,11,297),(-4903,-4904,1))
        self.assertEqual(w.admission('four',1485,34071,11,344),(-4903,-4951,48))
        # A later last Z stamp invalidates the exclusion at equality.
        self.assertEqual(w.admission('four',1485,34023,11,344)[2],0)

    def test_all_measured_clamps(self):
        for name,(left,d) in w.product(w.age.CASES,w.product((0,1),(0,10))):
            price,t,b,_,gap = w.age.forecast(name,left,d)
            level = w.age.stamps(name)[1]&15
            row = w.admission(name,price-91,b,level,w.D)
            self.assertEqual(row[1:],(t,-gap-1))
            self.assertGreaterEqual(w.admission(name,price-91,b,level,344)[2],48)
        for name,level in (('other',10),('four',16)):
            with self.assertRaises(ValueError):
                w.admission(name,1485,34071,level,180)
