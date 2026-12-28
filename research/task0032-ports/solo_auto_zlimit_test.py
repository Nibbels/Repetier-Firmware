"""M205 evidence checks. No printer connection or archive needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import solo_auto_zlimit as z


def field(value):
    return 'EPR:3 2088 '+value+' Z [steps/mm]'


class TestCalibration(unittest.TestCase):
    def test_rounding(self):
        for i in range(-1024,1025):
            x = 60+i*2**-18
            display = z.report4(x)
            supported = z.classify(field(display))[1]
            if supported:
                self.assertGreaterEqual(int(x)>>2,15)
            if i in (-1,0):
                self.assertEqual(display,'60.0000')
                self.assertFalse(supported)
        self.assertEqual(z.classify(field('60.0001')),('60.0001',True))
        self.assertEqual(z.classify(field('59.0000')),('59.0000',False))

    def test_readback(self):
        line = field('1280.0000')
        ok = 'EPR:3 2084 64.0000 XY [steps/mm]\r\n'+line+'\r\nok\r\n'
        self.assertEqual(z.classify(ok),('1280.0000',True))
        for bad in ('',ok+line,ok+field('59.0000'),line.replace('2088','2091'),
                    line.replace('EPR:3','EPR:2'),'Recv: '+line,field('60'),
                    field('60.00000'),field('NaN'),field('0.0001'),field('65535.0000')):
            self.assertFalse(z.classify(bad)[1])

    def test_unverified_header_never_compiled(self):
        with TemporaryDirectory() as name:
            path = Path(name)/'other.zip'
            path.write_bytes(b'other')
            with self.assertRaises(AssertionError):
                z.run(path)


if __name__ == '__main__':
    unittest.main()
