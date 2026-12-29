"""Checked input and report boundaries for the X44 queue projections."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import zqueue_check as q


class Check(TestCase):
    def setUp(self):
        self.data = dict(scripts=q.run.sources(),parent=q.s.RESULT,progress=q.run.accept.RESULT,
                         warm=q.d.RESULT,conditional=True,firstGapOnly=True,independentChecks=True,
                         releaseProof=False,runHistory=False,physicalAcceptance=False,
                         models=[],profile=dict(releaseProof=False))
        self.raw = q.d.cache.encode(self.data)
        self.digest = sha256(self.raw).hexdigest()

    def test_scope(self):
        with patch.object(q.run,'combine',return_value=[]):
            with patch.object(q,'RESULT',self.digest):
                self.assertEqual(q.checked(self.raw,()),self.data)
                self.assertRaises(ValueError,q.checked,self.raw+b' ',())
            for key in self.data:
                raw = q.d.cache.encode(self.data|{key:{'releaseProof':True}})
                with patch.object(q,'RESULT',sha256(raw).hexdigest()):
                    self.assertRaises(ValueError,q.checked,raw,())

    def test_cache(self):
        with TemporaryDirectory() as folder,patch.object(q,'RESULT',self.digest), \
                patch.object(q.run,'compute',return_value=self.raw) as run, \
                patch.object(q.run,'inputs',return_value=(0,1,2)) as inputs, \
                patch.object(q.run,'combine',return_value=[]):
            paths = [Path(folder)]*6
            for refresh in (False,False,True):
                self.assertEqual(q.accept(*paths,refresh=refresh),(self.raw,self.data,2))
            self.assertEqual((run.call_count,inputs.call_count),(2,3))
            inputs.side_effect = ValueError('Different source')
            self.assertRaises(ValueError,q.accept,*paths)
            inputs.side_effect = None
            path = Path(folder)/(self.digest+'.queue.json')
            for invalid in (self.raw+b' ',b'0'*(1+(1<<20))):
                path.write_bytes(invalid)
                self.assertRaises(ValueError,q.accept,*paths)

    def test_date(self):
        parent = dict(motion=[],releaseProof=False)
        prior = sha256(q.d.cache.encode(parent)+b'\n').hexdigest()
        with patch.object(q,'accept',return_value=(self.raw,self.data|dict(linked={}),{})), \
                patch.object(q.d,'check',return_value={}) as review, \
                patch.object(q.s,'merge',return_value=parent), \
                patch.object(q.run.sense,'check',return_value=self.data['profile']):
            self.assertRaisesRegex(ValueError,'motion transfer',q.transfer,dates=(1,2))
            review.assert_called_once_with(1,2,jobs=4,review=True)
            with patch.object(q.s,'DATE_RESULT',prior):
                self.assertRaisesRegex(ValueError,'static queue',q.transfer,dates=(1,2))
