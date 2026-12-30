import itertools
import unittest

from joint import wait_rxchain as chain


class Host(unittest.TestCase):
    def test_wire_intervals(self):
        for gap in (640,641,644,3200640):
            spans = [(100,104),(100+gap,106+gap),(744+gap,749+gap)]
            for last in range(640,646):
                count = sum(b-a>=gap and c-b>=last for a,b,c in
                            itertools.product(*(range(lo,hi+1) for lo,hi in spans)))
                self.assertEqual(chain.ways(spans,[0,gap,last]),count)

    def test_exact_fifth_credit(self):
        # States 0, 2 and 4 release the three blocks. At zone 7 packet 6
        # needs the first reply. Its endpoint is 1,280 clocks after that LF.
        d = dict(states=[{'at':n} for n in (100,200,810,1000,1500)],
                 acknowledgements=[[15,4500]])
        zones = [(n,n+1) for n in range(8)]
        times = [770,1460,2150,2800,3500,4200,4900,5800]
        d['reads'] = [(t,t+33,0) for t in times]
        spans = chain.relax(d,[(t-150,t) for t in times],zones)
        self.assertEqual([lo for lo,hi in spans],[740,1450,2140,2780,3420,4060,4750,5780])
        d['acknowledgements'][0][1] += 21
        self.assertRaises(AssertionError,chain.relax,d,[(t-150,t) for t in times],zones)

    def test_no_time_travel_across_a_pause(self):
        spans = [(5,7),(3200645,3200647)]
        self.assertEqual(chain.ways(spans,[0,3200640]),6)
        self.assertEqual(chain.ways(spans,[0,640]),9)

    def test_isolated_wide_range(self):
        w = [(35636,36115),(35636,36930)]
        self.assertEqual(chain.age(w,1,0),1327)
        self.assertEqual(chain.age(w,1,1),687)
        self.assertEqual(chain.age(w,1,10),687)
        self.assertRaises(ValueError,chain.age,w,-1,1)
        self.assertRaises(ValueError,chain.age,w,1,-1)

    def test_predecessor_carry(self):
        w = [(500,500),(501,1150),(501,1900)]
        self.assertEqual([chain.age(w,2,i) for i in range(3)],[1432,792,153])
