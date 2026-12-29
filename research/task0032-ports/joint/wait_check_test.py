"""X44 cache, parent bindings and static transfer constraints."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import wait_check as w


class Check(TestCase):
    def setUp(self):
        self.data = dict(scripts=w.run.sources(),parent=w.run.queue.RESULT,
                         progress=w.run.PARENT.RESULT,conditional=True,firstGapOnly=True,
                         independentChecks=True,releaseProof=False,runHistory=False,
                         physicalAcceptance=False,pulse=w.run.wait_window.pulse(),
                         prefix={},linked=dict(prefix={}),states=4194304,
                         broad={},grants={},models=[],profile={})
        self.raw = w.cache.encode(self.data)
        self.digest = sha256(self.raw).hexdigest()

    def test_scopes(self):
        with patch.object(w.run.wait_window,'prefix',return_value={}), \
             patch.object(w.run.wait_window,'combine',return_value=[]):
            with patch.object(w,'RESULT',self.digest):
                self.assertEqual(w.checked(self.raw,None,None),self.data)
                self.assertRaises(ValueError,w.checked,self.raw+b' ',None,None)
            for k in ('conditional','firstGapOnly','releaseProof','independentChecks','runHistory',
                      'physicalAcceptance','parent','progress','scripts','pulse','prefix','states','models'):
                raw = w.cache.encode(self.data|{k:None})
                with patch.object(w,'RESULT',sha256(raw).hexdigest()):
                    self.assertRaises(ValueError,w.checked,raw,None,None)

    def test_cache(self):
        with TemporaryDirectory() as folder,patch.object(w,'RESULT',self.digest), \
             patch.object(w.run,'inputs',return_value=(0,1)) as verify, \
             patch.object(w.run,'compute',return_value=self.raw) as compute, \
             patch.object(w.run.wait_window,'prefix',return_value={}), \
             patch.object(w.run.wait_window,'combine',return_value=[]):
            paths = [Path(folder)]*6
            for refresh in (False,False,True):
                self.assertEqual(w.accept(*paths,refresh=refresh),(self.raw,self.data))
            self.assertEqual((compute.call_count,verify.call_count),(2,3))
            verify.side_effect = ValueError('Different source')
            self.assertRaises(ValueError,w.accept,*paths)
            verify.side_effect = None
            path = paths[4]/(self.digest+'.wait.json')
            for invalid in (self.raw+b' ',b'0'*(1+(1<<20))):
                path.write_bytes(invalid)
                self.assertRaises(ValueError,w.accept,*paths)

    def test_transfer(self):
        earlier = w.cache.encode(dict(queue=[]))
        self.assertRaises(ValueError,w.merge,earlier,self.data,None)
        with patch.object(w.run.queue,'DATE',sha256(earlier).hexdigest()), \
             patch.object(w.run,'profiles',return_value={}) as profiles:
            self.assertIn(w.RESULT.encode(),w.merge(earlier,self.data,None))
            self.assertRaises(ValueError,w.merge,earlier,self.data|dict(models=[dict(model=[])]),None)
            profiles.return_value = dict(mesh=True)
            self.assertRaises(ValueError,w.merge,earlier,self.data,None)

    def test_workers(self):
        for jobs in (-1,0,13):
            self.assertRaises(ValueError,w.accept,jobs=jobs)
