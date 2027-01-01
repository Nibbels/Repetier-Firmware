"""Recompute both early-return windows from the six linked curve fingerprints."""
from contextlib import redirect_stderr
from hashlib import sha256
from io import StringIO
import json
import unittest
from unittest.mock import patch

from parallel.d import wrap_current_test, wrap_early as e


class EarlyTests(unittest.TestCase):
    def setUp(self):
        fixture = wrap_current_test.CurrentTests()
        fixture.setUp()
        raw = [994,996,998,1000,1002,1004,1006,1008,1010,1018,1019,1020,
               1022,1023,1025,1030,1032,1053,1115,1118,1119,1347,1348,1349]
        switched = [812,814,817,819,820,822,827,833,835,1018,1019,1020,
                    1022,1023,1025,1028,1029,1030,1032,1033,1035,1037,1039,1041]
        self.proof = (raw,switched,*fixture.curves)
        self.assertEqual(sha256(json.dumps(self.proof).encode()).hexdigest(),e.CURVES)

    def test_both_intervals(self):
        with redirect_stderr(StringIO()):
            result = e.compose(self.proof,dict(sha=e.w.current.CURRENT))
        self.assertFalse(result['releaseProof'])
        self.assertEqual(result['legalLongWaitFrom30'],[3946,3817,14779])
        short = result['ticks18to254']
        self.assertEqual([(short[k]['regular'],short[k]['active'],short[k]['bound'])
                          for k in ('direct','prior','ack')],
                         [(3952,3628,3955),(3271,1665,3576),(15334,8333,15334)])
        self.assertEqual([r['bound'] for r in short['direct']['new']],[3768,3955])

    def test_spent_b_not_counted_again(self):
        rows = e.windows(self.proof)['ack']['new']
        self.assertEqual([(r['m'],r['left'],r['j'],r['kSwitch'],r['bound']) for r in rows],
                         [(0,4,3,23,11137),(1,2,3,22,13562),(2,0,2,20,15127)])
        self.assertEqual([e.hold.bounded_returns(self.proof[0],b) for b in range(5)],
                         [2,3,3,3,3])

    def test_24th_open_not_covered(self):
        bound = e.hold.bounded_returns
        with patch.object(e.hold,'bounded_returns',
                          side_effect=lambda raw,b:4 if b==4 else bound(raw,b)):
            with self.assertRaises(AssertionError):
                e.windows(self.proof)

    def test_grant_not_excluded(self):
        self.proof[1][-1] = e.hold.PENALTY
        with self.assertRaises(AssertionError):
            e.windows(self.proof)

    def test_exact_deadline_rejected(self):
        switched = self.proof[1]
        switched[9:] = [n+4032-3955 for n in switched[9:]]
        with self.assertRaisesRegex(ValueError,'deadline'):
            e.windows(self.proof)


if __name__ == '__main__':
    unittest.main()
