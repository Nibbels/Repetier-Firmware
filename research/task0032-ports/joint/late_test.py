"""Small independent controls for the late first TX. Run with assertions."""
import unittest

import networkx as nx

from joint import late


class Late(unittest.TestCase):
    def test_enable(self):
        # Start after initialization with an empty UART data register.
        # Neither the ring nor the shift register is represented by full.
        reached = {(False,False)}
        while True:
            after = set(reached)
            for enabled,full in reached:
                if full:
                    after.add((enabled,False))  # moved to shifter
                if not enabled:
                    self.assertFalse(full)
                    after.add((True,full))       # foreground re-enables
                elif not full:
                    after.add((True,True))       # nonempty TX writes UDR
                    after.add((False,False))     # empty TX disables
            if after==reached:
                break
            reached = after
        self.assertEqual(reached,{(False,False),(True,False),(True,True)})
        self.assertNotIn((False,True),reached)  # foreign UDR writer would break this

    def test_origins(self):
        # The two times cannot be interchanged. The ordinary entry with
        # a full age update also suffices from just the completed STS.
        self.assertLessEqual(640-34-32-118,462)
        self.assertGreater(640-32-118,462)
        self.assertLessEqual(640-32-157,462)

    def test_congestion(self):
        # Find a simultaneous bound on demand and available releases.
        for own in (25,58):
            t = own
            while True:
                due = (1+t//2470,2+t//4096,2+t//16384,4+t//640)
                later = own+sum(a*b for a,b in zip(due,(233,850,87,82),strict=True))
                if later==t:
                    break
                self.assertLess(t,later)
                self.assertLess(later,3200)
                t = later
            self.assertLessEqual(t,late.congestion(own))
            self.assertLess(sum(due),15)
        with self.assertRaises(AssertionError):
            late.congestion(204)

    def test_count_previous_only(self):
        # Include a masked detour. The cheaper arrival and longer tail
        # are allowed to come from different paths.
        start,x,y,z,goal = [(p,) for p in (late.ready.ENTRY,1,2,3,4)]
        h = nx.DiGraph()
        for u,v,dt in ((start,x,2),(start,y,1),(x,z,7),(y,z,2),(z,goal,1)):
            h.add_edge(u,v,hi=dt)
        low = nx.single_source_dijkstra_path_length(h,start,weight='hi')
        self.assertEqual(late.preceding(h,{z},low,[goal],1),(1,8))
        self.assertEqual(late.preceding(h,{z},low,[goal],2),(0,10))
        with self.assertRaises(AssertionError):
            late.preceding(h,{z},low,[goal],3)

    def test_mixed_edges(self):
        # The upper graph can merge branches with identical destinations.
        ins = {0:(2,'breq',''),2:(2,'cpse',''),4:(4,'lds','')}
        self.assertEqual(late.cycles(ins,{'target':lambda _:2},(0,),(2,)),1)
        self.assertEqual(late.cycles(ins,{},(2,),(4,)),1)
        self.assertEqual(late.cycles(ins,{},(2,),(8,)),3)


if __name__=='__main__':
    unittest.main()
