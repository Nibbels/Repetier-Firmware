"""A local copy cannot replace source, profile, parent or scope checks."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from joint import step_accept as a


class Acceptance(unittest.TestCase):
    def setUp(self):
        r = a.run
        self.row = dict(models=[dict(model=k) for k in sorted(r.p.cache.CASES) if k[2]==1],
                        progress=r.accept.RESULT,scripts=r.sources(),linked={},
                        projection=r.p.resume.DIGEST,pair=['0x2d216','0xe438'],
                        conditional=True,firstGapOnly=True,independentChecks=True,
                        releaseProof=False,runHistory=False,physicalAcceptance=False)
        self.raw = r.p.cache.encode(self.row)
        self.digest = sha256(self.raw).hexdigest()

    def test_scope(self):
        r = a.run
        with patch.object(a,'RESULT',self.digest),patch.object(r,'validate'):
            a.checked(self.raw,r.sources())
            self.assertRaises(ValueError,a.checked,self.raw+b' ',r.sources())
            self.assertRaises(ValueError,a.checked,self.raw,r.sources()|{'step_gate.py':'different'})
        for k in self.row.keys()-{'linked'}:
            broken = r.p.cache.encode(self.row|{k:[]})
            with patch.object(a,'RESULT',sha256(broken).hexdigest()),patch.object(r,'validate'):
                self.assertRaises(ValueError,a.checked,broken,r.sources())

    def test_replay(self):
        r = a.run
        with TemporaryDirectory() as d,patch.object(a,'RESULT',self.digest), \
                patch.object(r,'support') as profiles,patch.object(r,'validate'), \
                patch.object(r.accept,'accept') as parent,patch.object(r,'compute',return_value=self.raw) as run:
            paths = [Path(d)]*6
            self.assertEqual(a.accept(*paths),self.raw)
            self.assertEqual(a.accept(*paths),self.raw)
            self.assertEqual((run.call_count,parent.call_count,profiles.call_count),(1,1,4))
            target = Path(d)/(self.digest+'.step.json')
            for size in (1,(1<<20)+1):
                target.write_bytes(b'0'*size)
                self.assertRaises(ValueError,a.accept,*paths)
            self.assertEqual(a.accept(*paths,refresh=True),self.raw)
            self.assertEqual(run.call_count,2)
            parent.side_effect = ValueError('Different source')
            self.assertRaises(ValueError,a.accept,*paths)
            for jobs in (-1,0,13):
                self.assertRaises(ValueError,a.accept,*paths,jobs=jobs)


if __name__=='__main__':
    unittest.main()
