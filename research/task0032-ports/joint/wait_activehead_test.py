import unittest

from joint import wait_activehead as h


class Stamp(unittest.TestCase):
    @staticmethod
    def rows():
        return h.parts(dict(wrapper=45,prefix=9,suffix=20,success=3,stale=6,
                            profile=((18,4),(109,61),(131,72))))

    def test_exact_limit(self):
        for row in self.rows():
            self.assertEqual(h.packet.millis(h.FIRST+14801),200)
            self.assertEqual(h.packet.millis(h.FIRST+14802),201)
            self.assertEqual(row['allows']+h.demand(h.FIRST,row['fixed']),h.FIRST-1)
            with self.assertRaises(ValueError):
                h.close(row,row['allows']+1)

    def test_spin(self):
        # Exhaust the A/B/O changes in the relaxed time range. No RX.
        spin = h.spin()
        possible = []
        for t in range(spin['readyTicks']+1):
            a,b,o = 1+t//2470,2+t//4096,2+t//16384
            if t<=5*97+231*a+850*b+85*o+226*(a+b+o):
                possible.append(a+b+o)
        self.assertLessEqual(max(possible),spin['h'])
        self.assertEqual(spin['readyCalls'],max(possible)//4)
        self.assertEqual(spin['busyCalls'],641//130)

    def test_slot_counts(self):
        # After an old sample, allow the winning TX at any of the six
        # remaining instructions, with or without a carry at tick 641.
        row = self.rows()[-1]
        cases = [9+cross+1+(7-winner)+3+20
                 for cross in (0,1) for winner in range(1,8)]
        self.assertEqual(72+45+6*max(cases),row['slots'])
        self.assertEqual(row['calls'],row['slots']+6*(641//130+8//4))

    def test_independent_calendar(self):
        for row in self.rows():
            for price in (0,1500,195444,row['allows']):
                t = h.close(row,price)['firstBy']
                a = len(range(0,t+1,2470))
                b = len(range(0,t+1,4096))+1
                o = len(range(0,t+1,16384))+1
                bcost = sum(1102 if i%32==0 else 576 for i in range(b))
                self.assertEqual(t,price+row['fixed']+231*a+bcost+85*o)
