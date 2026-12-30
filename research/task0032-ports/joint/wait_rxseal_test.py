import unittest
from unittest.mock import patch

from joint import wait_rxseal as seal


class Reports(unittest.TestCase):
    def test_record(self):
        line = b'WAIT_RXADC {"conditional": true}\n'
        with patch.dict(seal.PINS,{'adc':seal.sha256(line).hexdigest()}):
            self.assertEqual(seal.accept('adc',line),{'conditional':True})
            for bad in (line[:-1],line+b'\n',line.replace(b'true',b'false')):
                self.assertRaises(ValueError,seal.accept,'adc',bad)
            self.assertRaises(ValueError,seal.accept,'arm',line)

    def test_scope(self):
        valid = {key:dict(conditional=True,releaseProof=False) for key in seal.PINS}
        for change in ({'extra':{}},{'tick':{}},{'adc':dict(conditional=True,releaseProof=True)}):
            self.assertRaises(ValueError,seal.summarize,valid|change)
        del valid['null']
        self.assertRaises(ValueError,seal.summarize,valid)

    def test_jobs(self):
        for jobs in (0,-1,6,True):
            self.assertRaises(ValueError,seal.run,*(None,)*5,jobs=jobs)
