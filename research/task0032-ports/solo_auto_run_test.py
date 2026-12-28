"""Small mutations of the deltas and driver. No archives needed."""
import unittest
from unittest.mock import patch

import solo_auto_run as driver

audit = driver.audit


class Delta(unittest.TestCase):
    def test_round_trip(self):
        old = {(1,2):15,(1,3):16,(2,4):1}
        new = {(1,2):5,(2,4):1}
        edits = audit.delta(old,new)
        self.assertEqual(edits,[[1,2,'0xa'],[1,3,'0x10']])
        self.assertEqual(audit.apply(old,edits),new)
        self.assertEqual(old[1,2],15)
        for bad in (edits[::-1],edits+edits[:1],[[1,2,'0x0']],[[1,2,'0x10']]):
            with self.assertRaises(AssertionError):
                audit.apply(old,bad)
        with self.assertRaises(AssertionError):
            audit.delta(new,old)
        with self.assertRaises(ValueError):
            audit.restore(b'[]',{})

    def test_sparse_z(self):
        case = (None,)*10+({0xec24:{1:626},0xe802:{0:499}},)
        result = driver.z_clocks(case)
        self.assertEqual(result[-1],{0xec24:{1:619},0xe802:{0:499}})
        self.assertEqual(case[-1][0xec24][1],626)
        case[-1][0xec24][1] = 618
        with self.assertRaises(AssertionError):
            driver.z_clocks(case)

    def test_no_fallback(self):
        with patch.object(driver.cache,'prepare',side_effect=AssertionError('unexpected reuse')):
            for kind in ('firmware-date','changed-image','changed-inputs'):
                outcome = dict(classification=kind,reusable=False)
                with patch.object(driver.builds,'compare',return_value=outcome), \
                     patch.object(driver.date_transfer,'review',return_value=dict(staticRx=False,reason='test')):
                    with self.assertRaises(ValueError):
                        driver.run(None,None,None,None,candidate='other')

    def test_missing_model(self):
        with self.assertRaises(AssertionError):
            driver.check([])


if __name__ == '__main__':
    unittest.main()
