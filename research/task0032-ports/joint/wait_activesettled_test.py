from unittest import TestCase
from unittest.mock import patch

from joint import wait_activesettled as z
from joint.wait_settings_test import brute
from joint.wait_activepair_test import reference


class Settled(TestCase):
    def test_arbitrary_followup(self):
        for pc,limit in zip(z.SITES,(1017,1096),strict=True):
            for m in (limit-4,limit,limit+1):
                row = z.full(pc,m)
                bad,worst = brute(m,0,0) if pc==z.cut.SET else reference(m,0)
                if m>limit:
                    self.assertIsNone(row)
                    self.assertEqual(bad,z.term.COMMON)
                else:
                    self.assertFalse(bad)
                    self.assertEqual(worst,row['selections']+[0])
                    self.assertEqual(worst[0]+33,row['read'])
                    self.assertEqual(worst[2]+82,row['end'])

    def test_prices(self):
        data = z.rows()
        self.assertEqual([x['end'] for x in data['settled'].values()],[1492,1421,1422,1498])
        for x in data['short'].values():
            self.assertLess(x['regular']['selected']+82,1280)
            self.assertLess(x['closedEnd'],1280)
        self.assertEqual(data['noProbeTransport']['bothZero']['read'],1272)
        self.assertIsNone(z.full(z.cut.CLI,84+352+677))
        self.assertIsNone(z.full(z.cut.SET,84+352+647))

    def test_controls(self):
        for p,m in ((z.cut.IN,1),(False,1),(z.cut.CLI,0),(z.cut.SET,1.0)):
            self.assertRaises(ValueError,z.full,p,m)
        with patch.object(z.term,'TICKS',150):
            self.assertRaises(AssertionError,z.full,z.cut.CLI,1096)
        with patch.object(z.s,'offsets',return_value=(0,2,3,7)):
            self.assertRaises(AssertionError,z.full,z.cut.SET,1017)
