"""Check the cached terminal result against its parent on every reuse."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import wait_verify as w, wait_finish_test


class Verify(TestCase):
    def setUp(self):
        self.prior,cases = wait_finish_test.example()
        self.data = dict(scripts=w.run.sources(),parent=w.parent.RESULT,
                         conditional=True,firstGapOnly=True,releaseProof=False,
                         runHistory=False,physicalAcceptance=False,cases=cases,
                         coverage=w.run.coverage(self.prior,cases))
        self.raw = w.cache.encode(self.data)
        self.digest = sha256(self.raw).hexdigest()

    def test_scope_and_integrity(self):
        with patch.object(w,'RESULT',self.digest):
            self.assertEqual(w.checked(self.raw,self.prior),self.data)
            self.assertRaises(ValueError,w.checked,self.raw+b' ',self.prior)
        for k in ('conditional','firstGapOnly','runHistory','releaseProof','physicalAcceptance',
                  'scripts','parent','coverage'):
            raw = w.cache.encode(self.data|{k:None})
            with patch.object(w,'RESULT',sha256(raw).hexdigest()):
                self.assertRaises(ValueError,w.checked,raw,self.prior)

    def test_cache(self):
        with TemporaryDirectory() as folder,patch.object(w,'RESULT',self.digest), \
             patch.object(w.parent,'accept',return_value=(b'',self.prior)) as parent, \
             patch.object(w.run,'compute',return_value=self.raw) as compute:
            paths = [Path(folder)]*6
            for refresh in (False,False,True):
                self.assertEqual(w.accept(*paths,refresh=refresh),(self.raw,self.data))
            self.assertEqual((compute.call_count,parent.call_count),(2,3))
            parent.side_effect = ValueError('Different parent')
            self.assertRaises(ValueError,w.accept,*paths)
            parent.side_effect = None
            path = paths[4]/(self.digest+'.terminal.json')
            for invalid in (self.raw+b' ',b'0'*(1+(1<<20))):
                path.write_bytes(invalid)
                self.assertRaises(ValueError,w.accept,*paths)

    def test_static(self):
        earlier = w.cache.encode(dict(actualWait=self.prior))
        self.assertRaises(ValueError,w.merge,earlier,self.data)
        with patch.object(w.parent,'DATE',sha256(earlier).hexdigest()):
            merged = w.merge(earlier,self.data)
            self.assertIn(w.RESULT.encode(),merged)
            self.assertRaises(ValueError,w.merge,earlier,self.data|dict(coverage={}))
            self.assertRaises(ValueError,w.merge,earlier,self.data|dict(scripts={}))
            with patch.object(w.parent,'transfer',return_value=earlier), \
                 patch.object(w,'accept',return_value=(self.raw,self.data)):
                self.assertRaises(ValueError,w.transfer,dates=True)
                with patch.object(w,'DATE',sha256(merged).hexdigest()):
                    self.assertEqual(w.transfer(dates=True),merged)
                    self.assertEqual(w.transfer(dates=False),self.raw)

    def test_jobs(self):
        for jobs in (0,-1,13):
            self.assertRaises(ValueError,w.accept,jobs=jobs)
