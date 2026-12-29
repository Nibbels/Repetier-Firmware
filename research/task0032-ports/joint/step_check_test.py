"""Checked motion result, scope controls and date-only transfer."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from joint import step_check as a


class Check(unittest.TestCase):
    def setUp(self):
        models = [dict(model=list(k)) for k in sorted(a.d.cache.CASES) if k[2]==1]
        self.row = dict(models=models,parent=a.d.RESULT,linked=a.motion.fault.limits(),
                        limits=a.motion.limits(),scripts=a.motion.sources(),
                        firstGapOnly=True,firstReady=False,conditional=True,independentChecks=True,
                        physicalAcceptance=False,runHistory=False,releaseProof=False)
        self.raw = a.d.cache.encode(self.row)
        self.digest = sha256(self.raw).hexdigest()

    def test_wrappers(self):
        a.verify_wrappers()
        for name in a.WRAPPERS:
            with patch.dict(a.WRAPPERS,{name:'0'*64}):
                self.assertRaisesRegex(ValueError,'Changed verification script',a.verify_wrappers)

    def test_scope(self):
        with patch.object(a,'RESULT',self.digest):
            a.checked(self.raw,a.motion.sources())
            self.assertRaises(ValueError,a.checked,self.raw+b' ',a.motion.sources())
            self.assertRaises(ValueError,a.checked,self.raw,a.motion.sources()|{'step_motion.py':'other'})
        for key in self.row:
            bad = a.d.cache.encode(self.row|{key:[]})
            with patch.object(a,'RESULT',sha256(bad).hexdigest()):
                self.assertRaises(ValueError,a.checked,bad,a.motion.sources())

    def test_reuse(self):
        with TemporaryDirectory() as folder,patch.object(a,'RESULT',self.digest), \
                patch.object(a.motion,'compute',return_value=self.raw) as run, \
                patch.object(a.d,'accept') as parent:
            paths = [Path(folder)]*6
            self.assertEqual(a.accept(*paths),self.raw)
            self.assertEqual(a.accept(*paths),self.raw)
            self.assertEqual((run.call_count,parent.call_count),(1,1))
            (Path(folder)/(self.digest+'.active.json')).write_bytes(b'0'*(1+(1<<20)))
            self.assertRaises(ValueError,a.accept,*paths)
            self.assertEqual(a.accept(*paths,refresh=True),self.raw)
            parent.side_effect = ValueError('Different source')
            self.assertRaises(ValueError,a.accept,*paths)
            self.assertRaises(ValueError,a.accept,*paths,jobs=0)

    def test_transfer(self):
        parent = dict(warmResult=a.d.RESULT,warm=deepcopy(self.row['models']))
        for label in a.motion.p.e.pending.LABELS:
            for m in parent['warm']:
                m[label] = [9,20]
            for m in self.row['models']:
                m[label] = dict(prior=[9,20],ageAndCapacity=[6,13],plusClear=[3,9])
        digest = sha256(a.d.cache.encode(parent)+b'\n').hexdigest()
        with patch.object(a,'TRANSFER',digest):
            merged = a.merge(parent,self.row)
            self.assertEqual(merged['warm'][0]['regular'],[9,20])
            self.assertEqual(merged['motion'][0]['regular']['plusClear'],[3,9])
            self.assertRaises(ValueError,a.merge,parent|{'runHistory':True},self.row)
            self.assertRaises(ValueError,a.merge,parent,self.row|{'models':self.row['models'][::-1]})
            self.row['models'][0]['regular']['prior'] = [8,17]
            self.assertRaises(ValueError,a.merge,parent,self.row)


if __name__=='__main__':
    unittest.main()
