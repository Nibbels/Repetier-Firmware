"""X44. Check all bundle dependencies before reusing local data."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import wait_bundle as b


class Bundle(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.images = list('abcd')
        self.raw = (json.dumps(dict(**b.batch.FLAGS,source=b.batch.sense.DIGEST,
                                   builds=list(b.batch.pair.ORDER),prepared=True,
                                   unconditionalPairReduction=0,progress=b.accept.RESULT))+'\n').encode()

    def test_dependencies(self):
        all_checks = b.batch.PINS|b.PINS
        self.assertEqual(len(all_checks),16)
        self.assertEqual(len(set(all_checks.values())),16)
        available = set()
        for k in b.PINS:
            script,src,*cmd = b.args(k,'source','observer','progress',self.images,self.folder)
            self.assertTrue(script.is_file())
            self.assertEqual((script.name,src),(f'wait_{k}.py','source'))
            self.assertEqual(cmd[-4:],self.images)
            self.assertEqual(cmd[0],'observer' if k=='creditflow' else 'progress')
            refs = cmd[1:-4]
            self.assertTrue(set(refs)<=available)
            self.assertEqual([p.stem for p in refs],dict(fresh=['dispatch'],joined=['dispatch'],
                                                         slowgrant=['dispatch','fresh']).get(k,[]))
            available.add(self.folder/f'{k}.json')
            self.assertRaises(ValueError,b.read,k,self.raw)
        self.assertRaises(ValueError,b.args,'other','s','o','p',self.images,self.folder)
        self.assertRaises(ValueError,b.join,{},None,{})

    def test_progress_checked_even_with_cache(self):
        bad = self.folder/'progress.json'
        bad.write_bytes(self.raw)
        with patch.object(b.batch,'run') as invoke:
            self.assertRaises(ValueError,b.run,'s','o',bad,self.images,self.folder)
            invoke.assert_not_called()

    def test_cache(self):
        with patch.dict(b.PINS,dispatch=sha256(self.raw).hexdigest()), \
                patch.object(b.subprocess,'check_output',return_value=self.raw) as invoke:
            data = b.collect('dispatch',['command'],self.folder)
            self.assertEqual(b.collect('dispatch',['command'],self.folder),data)
            self.assertEqual(invoke.call_count,1)
            self.assertEqual(b.collect('dispatch',['command'],self.folder,fresh=True),data)
            self.assertEqual(invoke.call_count,2)
            path = self.folder/'dispatch.json'
            path.write_bytes(self.raw.rstrip())
            self.assertRaises(ValueError,b.collect,'dispatch',['command'],self.folder,fresh=True)
            self.assertEqual(invoke.call_count,2)
            self.assertEqual(path.read_bytes(),self.raw.rstrip())

    def test_changed_parent_or_scope(self):
        for name,key in [('dispatch','progress'),('dispatch','source'),('joined','dispatch'),
                         ('slowgrant','activation'),('fresh','dispatch'),('dispatch','releaseProof')]:
            raw = json.dumps(json.loads(self.raw)|{key:'changed'}).encode()
            with patch.dict(b.PINS,{name:sha256(raw).hexdigest()}):
                self.assertRaises(AssertionError,b.read,name,raw)
