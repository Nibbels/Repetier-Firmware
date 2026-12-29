"""Small controls for reuse, proof scope and the last quiet timer tick."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from joint import recheck as check, window

joint = check.joint


def encode(data):
    return check.cache.encode(data)+b'\n'


def key(data):
    return sha256(encode(data)).hexdigest()


class Review(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name)
        self.paths = [home / n for n in ('root','observer','a','b','cache','report')]
        for p in self.paths[2:4]:
            p.write_bytes(p.name.encode())
        self.durable = tuple(map(joint.digest,self.paths[2:4]))
        self.base = dict.fromkeys(check.FIELDS,False) | dict(base={},linked='old',scripts={},transfer=None)
        self.paths[-1].write_bytes(encode(self.base))
        self.output = dict(scripts={'joint':'ok'},inputs=[*self.durable,key(self.base)],
                           jointOrderChecks=True,releaseProof=False,runHistory=False,
                           physicalAcceptance=False)
        self.cached = self.paths[4]/(key(self.output)+'.joint.json')
        self.enterContext(patch.object(check,'BASE',key(self.base)))
        self.enterContext(patch.object(check,'RESULT',key(self.output)))
        self.enterContext(patch.object(joint.txring.inv,'DURABLE',self.durable))
        self.enterContext(patch.object(check.cache,'inputs',return_value={}))
        self.enterContext(patch.object(joint.base.audit,'key',return_value='old'))
        self.enterContext(patch.object(joint.base,'fingerprints',return_value={}))
        self.sources = self.enterContext(patch.object(joint,'sources',return_value={'joint':'ok'}))
        self.solver = self.enterContext(patch.object(joint,'run',return_value=self.output))

    def test_project_reference_only(self):
        self.assertEqual(check.replay(*self.paths),(encode(self.output),False))
        self.paths[-1].write_bytes(encode(self.base | dict(transfer='new',native='other')))
        self.assertEqual(check.replay(*self.paths),(encode(self.output),True))
        self.assertEqual(check.replay(*self.paths,refresh=True),(encode(self.output),False))
        self.assertEqual(self.solver.call_count,2)

    def test_corrupt_and_oversized(self):
        check.replay(*self.paths)
        for data in (b'{}',encode(self.output)+b' ',bytes(1048577)):
            self.cached.write_bytes(data)
            with self.assertRaises(ValueError):
                check.replay(*self.paths)
            self.assertEqual(self.cached.read_bytes(),data)
        self.solver.assert_called_once()

    def test_changed_sources(self):
        check.replay(*self.paths)
        self.sources.return_value = {'joint':'new'}
        with self.assertRaises(ValueError):
            check.replay(*self.paths)

    def test_changed_during_run(self):
        self.sources.side_effect = [{'joint':'ok'},{}]
        with self.assertRaises(ValueError):
            check.replay(*self.paths)
        self.assertFalse(self.cached.exists())

    def test_different_input(self):
        for name in check.FIELDS:
            with self.assertRaises(ValueError):
                check.core(self.base | {name:'new'})
        self.paths[2],self.paths[3] = self.paths[3],self.paths[2]
        with self.assertRaises(ValueError):
            check.replay(*self.paths)
        self.solver.assert_not_called()

    def test_never_promote_scope_even_if_pinned(self):
        for name in ('releaseProof','physicalAcceptance','runHistory','jointOrderChecks'):
            data = self.output | {name:not self.output[name]}
            with patch.object(check,'RESULT',key(data)),self.assertRaises(ValueError):
                check.verify(encode(data),data['scripts'])

    def test_divider_edge(self):
        for t in (0,1,255,256,257,483,717,782,1024,1025):
            n = window.latest(t)
            for phase in range(1,257):
                self.assertLess(t,phase+256*(65535-n))
            self.assertGreaterEqual(t,1+256*(65534-n))

    def test_no_wider_phase_set(self):
        joint.fewer({7:2},{7:6})
        for row in ({7:1},{7:0},{6:1}):
            with self.assertRaises((KeyError,AssertionError)):
                joint.fewer(row,{7:6})


if __name__=='__main__':
    unittest.main()
