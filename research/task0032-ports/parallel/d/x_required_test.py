"""Brute-force candidate cuts around all period boundaries and inverse controls."""
import unittest
from parallel.d import x_pair, x_required as r


class RequiredTests(unittest.TestCase):
    def test_strict_end(self):
        for pwm in (0,1,232,1402,4095):
            best=0
            for last in range(1,4*4096+2):
                if last>1:
                    s=last-1
                    best=max(best,s-((s-1)//4096)*pwm+1)
                self.assertEqual(r.clock(last,pwm),best)
        self.assertEqual(r.clock(4098,232),4097)
        self.assertEqual(r.clock(4096,232),4096)

    def test_inverse(self):
        for work in (901,932,1008):
            for phase in (1,170,640,809,1280,4097):
                for n in (10,16,17):
                    for left in range(3):
                        need=r.required(n,left,phase,work,82,232)
                        for fg in (need,need-1):
                            limits=x_pair.wire(fg,work,82,232,n)
                            self.assertEqual(limits[2-left]>=phase,fg>=need)

    def test_adjacent_phases(self):
        self.assertEqual([r.required(16,2,x,901,82,232) for x in (640,809,810)],
                         [6529,6698,6699])
        self.assertEqual(r.required(10,0,640,901,82,232),4529)
        self.assertEqual(r.required(17,2,640,901,82,232),7087)
        with self.assertRaises(ValueError):
            r.required(16,16,640,901,82,232)
        with self.assertRaises(ValueError):
            r.derive(b'{}','3005')

    def test_controller_budget_at_16_and_17_ends(self):
        for phase in (815,816):
            self.assertEqual(r.required(16,2,phase,901,82,232),6704+phase-815)
        self.assertEqual([r.required(16,2,640,t,82,232) for t in (932,1008,901)],
                         [6498,6422,6529])
        self.assertGreater(r.required(17,2,640,901,82,232),6704)
        with self.assertRaises(ValueError):
            r.derive(b'{}','3006')
