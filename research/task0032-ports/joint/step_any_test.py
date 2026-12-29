"""Enumerate all prefix jobs, including earlier TX, empty openings and Timer3."""
from itertools import product
import unittest

from joint import step_any as q
from joint.step_peers_test import peers
from joint.step_third_test import CAPS,fixture


class AnyOffer(unittest.TestCase):
    def test_orders(self):
        # All windows admitting at most two B, one synchronization.
        cost = {'-':0,'A':231,'O':85,'S':111,'R':82,'T':84}
        jobs = (*cost,'B')
        highest = [0,0,0]
        for j,slots in enumerate((3,3,4)):
            for order in product(jobs,repeat=slots):
                if order.count('B')>(1 if j else 2) or order.count('A')>1:
                    continue
                for row,sync in product(range(4),(-1,0,1)):
                    b = 0
                    paid = []
                    for job in order:
                        if job=='B':
                            prices = q.s.B if b==sync else q.n.gate.QUIET
                            paid.append(prices[(row+b)%4])
                            b += 1
                        else:
                            paid.append(cost[job])
                    own = (207,204,379)[j]
                    if 'A' in order:
                        self.assertGreater(2321-own-sum(paid[order.index('A')+1:]),472 if j==2 else 259)
                    else:
                        highest[j] = max(highest[j],own+sum(paid))
        self.assertEqual(highest,[1806,1263,1549])
        self.assertEqual(q.clock()['span'],3747)

    def test_third(self):
        proof = q.s.pwmprice.Proof(q.s.pwmprice.timer.Proof(CAPS))
        for tx in (74,84):
            broad = fixture(tx)
            live = set()
            for p in q.h.SITES:
                cap = q.SHORT if p in q.n.PEERS else q.NORMAL
                bad = q.h.requirements(proof,broad,(q.s.THIRD,p),{},clock=cap,verify=False)
                if any(bad.values()):
                    live.add(p)
            self.assertEqual(live,{0x93aa,0xe436,0xe438,0xf08a,0xf08c,0x2b4f6,0x2b4f8})

    def test_step(self):
        for tx in (74,84):
            proof,case,split = peers(tx)
            for p in q.n.PEERS:
                bad = q.steps(proof,case,split,p,verify=False)
                self.assertEqual(bool(bad),p==0xe436)
        self.assertRaises(AssertionError,q.steps,proof,case,split,0xe438)


if __name__=='__main__':
    unittest.main()
