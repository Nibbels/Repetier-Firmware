from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import wait_renew as r


class Renew(TestCase):
    def setUp(self):
        self.raw = (json.dumps(dict(**r.density.STATUS,builds=list(r.pair.ORDER)))+'\n').encode()
        sandbox = TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.folder = Path(sandbox.name)

    def test_inventory(self):
        self.assertEqual(len(r.PINS),16)
        self.assertEqual(len(set(r.PINS.values())),16)
        self.assertEqual(r.PINS['lastbook'],r.density.PINS['lastbook'])
        self.assertLess(list(r.PINS).index('lastbook'),list(r.PINS).index('density'))
        images = ['a','b','c','d']
        for name in r.PINS:
            script,*cmd = r.args(name,'source',images,'finish',self.folder)
            self.assertTrue(script.is_file())
            self.assertEqual(script.name,f'wait_{name}.py')
            self.assertEqual(cmd[0],'source')
            if name=='density':
                self.assertEqual(cmd[1:],[self.folder/'lastbook.json','finish','--host','--extended',*images])
            elif name=='writers':
                self.assertEqual(cmd,['source'])
            elif name=='lastbook':
                self.assertEqual(cmd[1:],[*images,'--graph'])
            else:
                self.assertEqual(cmd[1:],images)

    def test_reject_foreign_reports(self):
        for name in (*r.PINS,'finish'):
            self.assertRaises(ValueError,r.read,name,self.raw)
        self.assertRaises(ValueError,r.args,'new','src',range(4),'f',self.folder)
        self.assertRaises(ValueError,r.args,'age','src',range(3),'f',self.folder)

    def test_cache_and_rerun(self):
        with patch.dict(r.PINS,age=sha256(self.raw).hexdigest()), \
                patch.object(r.subprocess,'check_output',return_value=self.raw) as invoke:
            first = r.collect('age',['command'],self.folder)
            self.assertEqual(r.collect('age',['command'],self.folder),first)
            self.assertEqual(invoke.call_count,1)
            self.assertEqual(r.collect('age',['command'],self.folder,fresh=True),first)
            self.assertEqual(invoke.call_count,2)
            path = self.folder/'age.json'
            path.write_bytes(self.raw+b' ')
            self.assertRaises(ValueError,r.collect,'age',['command'],self.folder)
            self.assertEqual(invoke.call_count,2)
            self.assertEqual(path.read_bytes(),self.raw+b' ')

    def test_bad_output_is_never_saved(self):
        with patch.object(r.subprocess,'check_output',return_value=self.raw):
            self.assertRaises(ValueError,r.collect,'age',['command'],self.folder)
            self.assertFalse((self.folder/'age.json').exists())

    def test_no_release_or_unpaired_evidence(self):
        for key,value in [('releaseProof',True),('runHistory',True),('physicalAcceptance',True),
                          ('conditional',False),('builds',[2995,1431]),('builds',[1431,2995,3000,1436])]:
            raw = json.dumps(json.loads(self.raw)|{key:value}).encode()
            with patch.dict(r.PINS,age=sha256(raw).hexdigest()):
                self.assertRaises(AssertionError,r.read,'age',raw)
