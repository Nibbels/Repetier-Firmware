"""Arithmetic controls. Run floor15 separately to rebuild all graph inputs."""
from copy import deepcopy
import unittest

from parallel.d import floor15 as p, wrap_early_test


class Floor15Tests(unittest.TestCase):
    def setUp(self):
        fixture = wrap_early_test.EarlyTests()
        fixture.setUp()
        self.proof = fixture.proof
        self.one = dict(bound=992,ordinary=632,bodies=[853,982,1122],releaseProof=False)
        self.costs = dict(samples=[101,175,119],body=113)
        self.row = p.compute(self.proof,self.one,self.costs)

    def test_bounds(self):
        self.assertEqual([self.row[k] for k in ('direct','prior','ack')],[3946,3935,15063])
        self.assertEqual([self.row[k] for k in ('priorSlack','ackSlack')],[32,200])
        self.assertEqual(self.row['fourth'],dict(bare=2813,first=2931,charged=3017,second=3080))
        self.assertEqual(self.row['priorNoPass'],3378)
        self.assertEqual(self.row['oneGate'],dict(a=7,carry=370,kF=13,kSwitch=12,
                                                 regular=3935,switched=3935,bound=3935))

    def test_full_wait_and_restart(self):
        self.assertEqual(p.gaps(self.costs),(1126,1200,977))
        self.assertEqual(p.gaps(dict(self.costs,body=74)),(1126,1200,977))
        for sample,body in (([101,175,119],73),([100,175,119],113),([101,174,119],113)):
            with self.assertRaisesRegex(ValueError,'spacing'):
                p.gaps(dict(samples=sample,body=body))

    def test_horizons_and_initial_carry(self):
        for h,a in ((8063,7),(15263,13)):
            self.assertEqual(p.count(h),a)
            self.assertEqual(p.count(h+1),a+1)
        self.assertEqual((p.count(8128,0),p.count(8128)),(7,8))
        self.assertEqual([(r['carry'],r['a'],r['bound']) for r in self.row['alternative']],
                         [(456,7,4021),(111,8,3916)])

    def test_exact_prior_deadline_fails(self):
        # 230 previous B clocks paid is one too few for the shorter horizon.
        self.assertEqual(self.row['paid'],262)
        for paid,slack in ((231,1),(230,0)):
            limit = p.aba(self.proof,7,992,632-paid)['bound']
            if slack:
                self.assertEqual(p.check_horizon(limit,4096,8063),slack)
            else:
                with self.assertRaisesRegex(ValueError,'horizon'):
                    p.check_horizon(limit,4096,8063)
        self.assertGreaterEqual(p.aba(self.proof,7,992,632)['bound'],4032)
        with self.assertRaisesRegex(ValueError,'horizon'):
            p.check_horizon(15263,0,15263)

    def test_gate_requires_both_fragment_limits(self):
        for curve,k in ((3,3),(4,5)):
            data = deepcopy(self.proof)
            data[curve][k] = 2*977
            with self.assertRaisesRegex(ValueError,'segment'):
                p.aba(data,7,992,370)

    def test_one_heavy_gate_leaves_one_b(self):
        self.assertEqual([(r['m'],r['left'],r['j'],r['kSwitch'],r['regular'],r['switched'])
                          for r in self.row['branches']],
                         [(0,4,3,23,10665,10765),(1,3,3,22,13090,13190),
                          (2,1,3,21,14962,15063)])

    def test_reject_foreign_curves_or_prices(self):
        with self.assertRaises(AssertionError):
            p.compute(self.proof,dict(self.one,ordinary=631),self.costs)
        self.proof[1][12] += 1
        with self.assertRaises(AssertionError):
            p.compute(self.proof,self.one,self.costs)


if __name__ == '__main__':
    unittest.main()
