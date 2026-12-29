"""Independent checks for the Advance PUSH predecessor and joint WAIT bound."""
import unittest

import networkx as nx

from joint import timer, timer_phase as phase
from joint.timer_test import CAPS, COMMON, model


class Compare(unittest.TestCase):
    def test_strict_read(self):
        data = model()
        key = phase.KEY
        prior = timer.Proof(CAPS)
        now = phase.Proof(CAPS)
        self.assertEqual(prior.rectangles(data,key,{},verify=True),{(710,1047):COMMON})
        self.assertEqual(now.rectangles(data,key,{},verify=True),{})
        self.assertEqual(COMMON.bit_count(),10196)
        self.assertEqual(84+625+107+231+199+33,1279)
        # A single recovered clock would still leave every phase open.
        bits = 0
        for prices,times,when,slots,a,o in now.timelines(data,key,{}):
            if when!=(1,732) or times[1]-when[1]!=199:
                continue
            times = times[:1]+tuple(t+1 for t in times[1:])
            for b,mask in zip(prices,timer.frontier.cost.geometry(),strict=True):
                result = timer.frontier.independent(times,when,b,84,1,mask & COMMON,slots,a,o)
                bits |= result.get((710,1047),0)
        self.assertEqual(bits,COMMON)

    def test_only_second_positive(self):
        regular = model()
        z15 = (*regular[:10],{0xec24:{1:619},0xec26:{0:618}},*regular[11:])
        edits = []
        for data in (regular,z15):
            for key in data[3]:
                before = timer.Proof(CAPS).timelines(data,key,{})
                after = phase.Proof(CAPS).timelines(data,key,{})
                for x,y in zip(before,after,strict=True):
                    if x==y:
                        continue
                    self.assertIs(data,regular)
                    self.assertEqual((x[0],x[2:]),(y[0],y[2:]))
                    self.assertEqual(tuple(a-b for a,b in zip(x[1],y[1],strict=True)),
                                     (0,2,2,2,2,2,2))
                    edits.append((key,x[2],x[1][1]-x[2][1]))
        self.assertEqual(edits,[(phase.KEY,(1,732),201)])

    def test_arms(self):
        # A loop elsewhere is fine, an arm inside a loop must be refused.
        graph = nx.DiGraph()
        nodes = [(p,i) for i,p in enumerate((0,1,2,3,2,4,2))]
        nx.add_path(graph,nodes)
        graph.add_edge(nodes[1],nodes[0])
        self.assertEqual(phase.count(graph,{2}),3)
        graph.add_edge(nodes[3],nodes[2])
        with self.assertRaises((ValueError,AssertionError)):
            phase.count(graph,{2})
        graph.remove_edge(nodes[3],nodes[2])
        graph.add_edge(nodes[2],nodes[2])
        with self.assertRaises(AssertionError):
            phase.count(graph,{2})

    def test_first_overrun(self):
        # Permit one extra immediate service per arm and one initially,
        # even after a short final chunk. Charge its entire tail.
        h = phase.H
        count = 3*4+h//2300
        self.assertEqual(count,38)
        total = (12925+10+count*262+16*855+1567+5*87+191*82+64*84+2*111)
        self.assertEqual(total,59833)
        self.assertLess(total,h)
        self.assertLess(4+h+2+10+390,61000)

    def test_last_sample(self):
        phase.possible()
        for old in range(623,626):
            for skew in range(-2,3):
                latest = 107+231+204-13
                first = old-113+skew
                self.assertGreater(first+128,latest)
                self.assertLessEqual(max(old-5 if old==625 else old-2,622),622)


if __name__=='__main__':
    unittest.main()
