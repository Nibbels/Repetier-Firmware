from hashlib import sha256
from pathlib import Path
import unittest
from unittest.mock import patch

from joint import wait_rxcurrent as proof


class Current(unittest.TestCase):
    def test_isolated_archive(self):
        old = proof.build.audit.CI_SHA
        original = proof.build.win.watch.PINS
        candidate = proof.build.CURRENT['CI_SHA']
        def execute(source,previous,loader,objdump,root,archive,out,jobs):
            self.assertEqual(proof.build.audit.CI_SHA,candidate)
            self.assertIs(proof.build.win.watch.PINS,proof.build.PINS)
            self.assertEqual(archive,Path('current.zip'))
            self.assertEqual(root.name,'app')
            return dict(releaseProof=False,paths=73728)
        with patch.object(proof.build.audit,'prepare') as prepare, \
                patch.object(proof.pins,'run',execute), \
                patch.object(proof.prefix,'accept') as accept:
            report = proof.run(None,None,None,None,Path('current.zip'),None,2)
            self.assertEqual(report,dict(archive=candidate,build=3000,paths=73728,releaseProof=False))
            prepare.assert_called_once()
            accept.assert_called_once_with('pins',b'WAIT_RXPINS {"build": 2995, "paths": 73728, "releaseProof": false}\n')
        self.assertEqual(proof.build.audit.CI_SHA,old)
        self.assertIs(proof.build.win.watch.PINS,original)

    def test_comparison(self):
        line = b'WAIT_RXPINS {"build": 2995, "sha256": "p", "txEnabled": 24}\n'
        report = dict(sha256='p',txEnabled=24)
        with patch.dict(proof.prefix.PINS,pins=sha256(line).hexdigest()):
            self.assertEqual(proof.compare(report)['build'],3000)
            for delta in (dict(sha256='z'),dict(txEnabled=25),dict(build=2995),dict(archive='old')):
                self.assertRaises(ValueError,proof.compare,report|delta)
            self.assertEqual(report,dict(sha256='p',txEnabled=24))

    def test_mismatch(self):
        old = proof.build.audit.CI_SHA
        with patch.object(proof.build.audit,'prepare',side_effect=ValueError), \
                patch.object(proof.pins,'run') as sweep:
            self.assertRaises(ValueError,proof.run,None,None,None,None,None,None,2)
            sweep.assert_not_called()
        self.assertEqual(proof.build.audit.CI_SHA,old)
