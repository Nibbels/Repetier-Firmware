"""Stationary X44 cutoff checks with no observed V1 dates."""
from unittest import TestCase
from parallel.d.before_current import bounds

OWN = (71,36,25,235,207,66,82,33)


class Stationary(TestCase):
    def test_strict_cut(self):
        b = bounds(*OWN)
        for key,cuts in [('firstStart',(-71-36-25,-71-36-28)),
                         ('fixedQueueStart',(-25,-28))]:
            self.assertTrue(all(b[key]+640 > t for t in cuts))
            self.assertFalse(all(b[key]+639 > t for t in cuts))

    def test_assumed_selection(self):
        b = bounds(*OWN)
        # Equality with TX is deliberately not credited.
        self.assertEqual((b['shiftedSite'],b['fixedSite']),(402,442))
        self.assertEqual(b['requireABy'],401)
        self.assertEqual(b['requireFlagFromResumeBy'],502)
        # A smaller minimum RX cost lowers the allowed A deadline.
        self.assertEqual(bounds(*OWN[:5],65,82,33)['requireABy'],400)
        # A shorter lock moves only the shifted case, so the fixed one limits A.
        self.assertEqual(bounds(26,*OWN[1:])['requireABy'],441)

    def test_rx_gaps(self):
        b = bounds(*OWN)
        for case,latest in [('changedPulse',400),('changedQueue',-25)]:
            p = b[case]
            for ready in range(-131,latest+1):
                for selected in range(ready,latest+1):
                    self.assertLessEqual(selected+33-ready,p['age'])
                    self.assertGreaterEqual(ready+640-selected-82,p['gap'])
        self.assertEqual((b['changedPulse']['gap'],b['changedQueue']['gap']),(27,452))
        self.assertEqual(bounds(*OWN[:6],108,33)['changedPulse']['gap'],1)
        self.assertRaises(ValueError,bounds,*OWN[:6],109,33)
