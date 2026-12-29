"""Keep first-ready masks separate from the arbitrary-offer evidence."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from joint import step_replay as e


class Replay(unittest.TestCase):
    def setUp(self):
        self.row = dict(models=[dict(model=m) for m in e.MODELS],
                        parent=e.c.step_accept.RESULT,scripts=e.c.sources(),linked={},
                        conditional=True,firstReady=True,firstGapOnly=True,independentChecks=True,
                        releaseProof=False,runHistory=False,physicalAcceptance=False)
        self.raw = e.p.cache.encode(self.row)
        self.digest = sha256(self.raw).hexdigest()

    def test_scope(self):
        with patch.object(e,'RESULT',self.digest),patch.object(e.c,'validate'):
            e.checked(self.raw,e.c.sources())
            self.assertRaises(ValueError,e.checked,self.raw+b' ',e.c.sources())
            self.assertRaises(ValueError,e.checked,self.raw,e.c.sources()|{'step_third.py':'x'})
        for k in self.row.keys()-{'linked'}:
            broken = e.p.cache.encode(self.row|{k:[]})
            with patch.object(e,'RESULT',sha256(broken).hexdigest()),patch.object(e.c,'validate'):
                self.assertRaises(ValueError,e.checked,broken,e.c.sources())

    def test_cache(self):
        with TemporaryDirectory() as d,patch.object(e,'RESULT',self.digest), \
                patch.object(e.c,'validate'),patch.object(e.c.step_accept,'accept') as parent, \
                patch.object(e.c,'compute',return_value=self.raw) as run:
            paths = [Path(d)]*6
            self.assertEqual(e.first(*paths),self.raw)
            self.assertEqual(e.first(*paths),self.raw)
            self.assertEqual((run.call_count,parent.call_count),(1,1))
            for size in (1,(1<<20)+1):
                (Path(d)/(self.digest+'.first.json')).write_bytes(b'0'*size)
                self.assertRaises(ValueError,e.first,*paths)
            self.assertEqual(e.first(*paths,refresh=True),self.raw)
            parent.side_effect = ValueError('Different source')
            self.assertRaises(ValueError,e.first,*paths)
            for jobs in (-1,0,13):
                self.assertRaises(ValueError,e.first,*paths,jobs=jobs)


if __name__=='__main__':
    unittest.main()
