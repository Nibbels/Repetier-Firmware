"""Local replay must not silently accept new evidence or scopes."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from joint import replay as r


def fixture():
    models = [dict(model=k,regular={'open':[2,20]},conditionalZ15={'open':[1,1]})
              for k in sorted(r.cache.CASES)]
    return dict(models=models,scripts=r.extend.sources(),checkpoint=r.extend.pending.DIGEST,
                supplement=r.extend.verify.RESULT,independentChecks=True,conditional=True,
                firstGapOnly=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


class Replay(unittest.TestCase):
    def setUp(self):
        self.data = fixture()
        self.raw = r.cache.encode(self.data)
        self.digest = sha256(self.raw).hexdigest()

    def test_exact(self):
        with patch.object(r,'RESULT',self.digest):
            r.checked(self.raw,r.extend.sources())
            for raw in (self.raw[:-1],self.raw+b' ',self.raw.replace(b'[2,20]',b'[0,0]')):
                with self.assertRaises(ValueError):
                    r.checked(raw,r.extend.sources())
            with self.assertRaises(ValueError):
                r.checked(self.raw,r.extend.sources()|{'extend.py':'changed'})

    def test_hierarchy(self):
        for key in ('checkpoint','supplement','conditional','releaseProof','physicalAcceptance',
                    'runHistory','firstGapOnly','independentChecks','models'):
            value = self.data[key]
            bad = list(reversed(value)) if key=='models' else not value
            raw = r.cache.encode(self.data|{key:bad})
            with patch.object(r,'RESULT',sha256(raw).hexdigest()),self.assertRaises(ValueError):
                r.checked(raw,r.extend.sources())

    def test_reuse(self):
        with (TemporaryDirectory() as d,patch.object(r,'RESULT',self.digest),
              patch.object(r.extend,'compute',return_value=self.raw) as compute,
              patch.object(r.extend.pending,'prepare') as parent,patch('builtins.print')):
            inputs = (None,None,None,None,Path(d),None)
            self.assertEqual(self.raw,r.replay(*inputs))
            compute.assert_called_once()
            self.assertEqual(self.raw,r.replay(*inputs))
            parent.assert_called_once()
            compute.assert_called_once()
            path, = Path(d).iterdir()
            path.write_bytes(self.raw[:-1])
            with self.assertRaises(ValueError):
                r.replay(*inputs)
            compute.assert_called_once()
            self.assertEqual(self.raw,r.replay(*inputs,refresh=True,jobs=1))
            self.assertEqual(compute.call_count,2)
            parent.side_effect = ValueError('altered parent')
            with self.assertRaisesRegex(ValueError,'altered parent'):
                r.replay(*inputs)

    def test_jobs(self):
        for n in (0,-1,13):
            for fn in (r.replay,r.extend.extend):
                with self.assertRaises(ValueError):
                    fn(*(None,)*6,jobs=n)


if __name__=='__main__':
    unittest.main()
