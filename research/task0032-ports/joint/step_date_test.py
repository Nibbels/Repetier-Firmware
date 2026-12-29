"""Static X44 date-only transfer and local replay boundaries."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from joint import step_date as d


class Transfer(unittest.TestCase):
    def setUp(self):
        e = d.e
        models = [dict(model=list(k)) for k in sorted(d.cache.CASES) if k[2]==1]
        self.row = dict(models=models,parent=e.r.accept.RESULT,linked=e.RESULT,clock=e.step_any.clock(),
                        scripts=e.sources(),firstGapOnly=True,firstReady=False,conditional=True,
                        independentChecks=True,physicalAcceptance=False,runHistory=False,releaseProof=False)
        self.raw = d.cache.encode(self.row)
        self.digest = sha256(self.raw).hexdigest()

    def test_scope(self):
        with patch.object(d,'RESULT',self.digest):
            d.checked(self.raw,d.e.sources())
            self.assertRaises(ValueError,d.checked,self.raw+b' ',d.e.sources())
            self.assertRaises(ValueError,d.checked,self.raw,d.e.sources()|{'step_any.py':'changed'})
        for key in self.row:
            bad = d.cache.encode(self.row|{key:[]})
            with patch.object(d,'RESULT',sha256(bad).hexdigest()):
                self.assertRaises(ValueError,d.checked,bad,d.e.sources())

    def test_cache(self):
        with TemporaryDirectory() as folder,patch.object(d,'RESULT',self.digest), \
                patch.object(d.e,'compute',return_value=self.raw) as run,patch.object(d.e,'first') as parent:
            paths = [Path(folder)]*6
            self.assertEqual(d.accept(*paths),self.raw)
            self.assertEqual(d.accept(*paths),self.raw)
            self.assertEqual((run.call_count,parent.call_count),(1,1))
            (Path(folder)/(self.digest+'.warm.json')).write_bytes(b'0'*(1+(1<<20)))
            self.assertRaises(ValueError,d.accept,*paths)
            self.assertEqual(d.accept(*paths,refresh=True),self.raw)
            parent.side_effect = ValueError('Different source')
            self.assertRaises(ValueError,d.accept,*paths)
            self.assertRaises(ValueError,d.accept,*paths,jobs=13)

    def test_join(self):
        e = d.e
        parent = dict(progress=e.r.accept.RESULT,models=deepcopy(self.row['models']))
        first = dict(parent=e.c.step_accept.RESULT,models=[dict(model=m) for m in e.MODELS])
        for label in e.p.e.pending.LABELS:
            for m in parent['models']:
                m[label] = [9,20]
            for m in self.row['models']:
                m[label] = dict(prior=[9,20],open=[6,13])
            for m in first['models']:
                m[label] = dict(ages=[dict(rx=691,pairs=[0],open=[2,4,3])])
        digest = sha256(d.cache.encode(parent)+b'\n').hexdigest()
        with patch.object(d,'PARENT',digest):
            merged = d.merge(parent,self.row,first)
            self.assertEqual(merged['models'][0]['regular'],[9,20])
            self.assertEqual(merged['warm'][0]['regular'],[6,13])
            self.assertEqual(merged['firstReady'][0]['regular'],[dict(rx=691,open=[2,4,3])])
            self.assertRaises(ValueError,d.merge,parent|{'runHistory':True},self.row,first)
            self.assertRaises(ValueError,d.merge,parent,self.row,first|{'models':first['models'][::-1]})
            self.row['models'][0]['regular']['prior'] = [8,17]
            self.assertRaises(ValueError,d.merge,parent,self.row,first)


if __name__=='__main__':
    unittest.main()
