from unittest import TestCase

import networkx as nx

from joint import wait_rxsecondx as p


class SecondX(TestCase):
    def test_motion(self):
        self.assertEqual(p.trajectory(),dict(first=1263,last=1072,through=487,phase=856))
        root = 0
        for k in range(351,489):
            while (root+1)**2<=k*457140:
                root += 1
            if k>351:
                ticks = p.period(k-1)
                self.assertLess((ticks-1)*(prev+root),32000000)
                self.assertGreaterEqual(ticks*(prev+root),32000000)
            prev = root
        self.assertLess(root,14939)
        self.assertGreater(489*457140,14939**2)
        for k in (350,488,351.0,True):
            self.assertRaises(ValueError,p.period,k)

    def test_mismatched_entry(self):
        slot = bytearray(p.s.SLOT)
        slot[56:58] = (14939).to_bytes(2,'little')
        self.assertEqual(p.trajectory(slot),p.trajectory())
        for pos in (4,16,48,52,58):
            slot[pos] ^= 1
            self.assertRaises(ValueError,p.trajectory,slot)
            slot[pos] ^= 1

    def test_cycle_boundary(self):
        # Adversarial phase. The IN ends exactly on the next timer tick.
        for job,start,d in (('wait',109,37),('dir',132,41),('pulse',183,37)):
            selection = 666-start-1
            self.assertEqual(p.e.next_flag(selection,job),666+64*(d+1))
            self.assertEqual(p.e.next_flag(selection-1,job),666+64*d)
        self.assertEqual(p.e.next_flag(2039642,'dir'),2042458)
        self.assertEqual(p.e.next_flag(2042458,'pulse'),2045018)
        self.assertEqual(p.e.next_flag(2045136,'pulse'),2047706)
        self.assertRaises(ValueError,p.e.next_flag,0,'off')

    def test_missing_arm_and_gate(self):
        g = nx.DiGraph()
        nx.add_path(g,[p.w.START,p.w.END])
        self.assertRaises(ValueError,p.restrict,g,'bad',True)
        self.assertRaises(ValueError,p.restrict,g,'old',True)
        self.assertRaises(AssertionError,p.restrict,g,'new',False)
        self.assertRaises(AssertionError,p.restrict,g,'plain',False)
