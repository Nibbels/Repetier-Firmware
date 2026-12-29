"""Replay must check current inputs and the exact local result on every hit."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from joint import accept as a, apply_date as date, replay_test

p = a.p


class Acceptance(unittest.TestCase):
    def setUp(self):
        data = replay_test.fixture()
        data.pop('checkpoint')
        data.pop('supplement')
        self.data = data|dict(continuation=p.replay.RESULT,projection=p.resume.DIGEST,
                              scripts=p.sources(),linked={})
        self.raw = p.cache.encode(self.data)
        self.sha = sha256(self.raw).hexdigest()

    def test_bindings(self):
        with patch.object(a,'RESULT',self.sha):
            for bad in (self.raw+b' ',self.raw[:-1],self.raw.replace(b'[2,20]',b'[0,0]')):
                self.assertRaises(ValueError,a.checked,bad,p.sources())
            self.assertRaises(ValueError,a.checked,self.raw,p.sources()|{'progress.py':'changed'})
        for k in ('continuation','projection','conditional','firstGapOnly','independentChecks',
                  'physicalAcceptance','releaseProof','runHistory','models'):
            raw = p.cache.encode(self.data|{k:[] if k=='models' else not self.data[k]})
            with patch.object(a,'RESULT',sha256(raw).hexdigest()):
                self.assertRaises(ValueError,a.checked,raw,p.sources())

    def test_reuse(self):
        with (TemporaryDirectory() as d,patch.object(a,'RESULT',self.sha),patch('builtins.print'),
              patch.object(p,'compute',return_value=self.raw) as compute,patch.object(p,'validate'),
              patch.object(p.replay,'replay') as prior):
            args = (None,None,None,None,Path(d),None)
            self.assertEqual(a.accept(*args),self.raw)
            self.assertEqual(a.accept(*args),self.raw)
            compute.assert_called_once()
            prior.assert_called_once()
            path, = Path(d).iterdir()
            for bad in (self.raw[:-1],b'0'*((1<<20)+1)):
                path.write_bytes(bad)
                self.assertRaises(ValueError,a.accept,*args)
            compute.assert_called_once()
            self.assertEqual(a.accept(*args,refresh=True,jobs=1),self.raw)
            compute.assert_called_with(*args,refresh=True,jobs=1)
            prior.side_effect = ValueError('input changed')
            with self.assertRaisesRegex(ValueError,'input changed'):
                a.accept(*args)
            with patch.object(p,'sources',side_effect=[self.data['scripts'],{}]):
                with self.assertRaisesRegex(ValueError,'changed during verification'):
                    a.accept(*args,refresh=True)
        for jobs in (-1,0,13):
            self.assertRaises(ValueError,a.accept,*(None,)*6,jobs=jobs)

    def test_date_binding(self):
        model = ['recent',84,1]
        previous = dict(models=[dict(model=model,regular=[219,90],conditionalZ15=[215,85])],
                        delta={},nativeTransfer=False,physicalAcceptance=False,releaseProof=False)
        sha = sha256(p.cache.encode(previous)+b'\n').hexdigest()
        core = dict(models=[dict(model=model,regular=dict(priorOpen=[219,90],open=[214,85]),
                                 conditionalZ15=dict(priorOpen=[215,85],open=[210,80]))])
        args = (None,)*8
        with (patch.object(date.transfer,'check',return_value=previous),patch.object(a,'accept'),
              patch.object(a,'checked',return_value=core),
              patch.object(date.transfer,'inputs',return_value={}) as inputs):
            self.assertRaises(ValueError,date.check,*args)
            with patch.object(date,'PARENT',sha):
                out = date.check(*args)
                self.assertEqual(out['models'][0]['regular'],[214,85])
                self.assertFalse(out['nativeTransfer'] or out['physicalAcceptance'] or out['releaseProof'])
                core['models'][0]['regular']['priorOpen'] = [218,90]
                self.assertRaises(ValueError,date.check,*args)
                inputs.return_value = {'changed':1}
                with self.assertRaisesRegex(ValueError,'Changed date inputs'):
                    date.check(*args)


if __name__=='__main__':
    unittest.main()
