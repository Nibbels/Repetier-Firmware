"""X44. Check report identity, cache isolation, command lines and input binding."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from joint import wait_batch as b


class Batch(TestCase):
    def setUp(self):
        sandbox = TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.folder = Path(sandbox.name)
        self.path = self.folder/'preheat.json'
        self.raw = (json.dumps(dict(**b.FLAGS,source=b.sense.DIGEST,builds=list(b.pair.ORDER)))+'\n').encode()
        self.images = ['a','b','c','d']

    def test_inventory(self):
        self.assertEqual(len(b.PINS),11)
        self.assertEqual(len(set(b.PINS.values())),11)
        for name,digest in b.PINS.items():
            script,*cmd = b.args(name,'source','observer',self.images)
            self.assertTrue(script.is_file())
            self.assertEqual(script.name,f'wait_{name}.py')
            self.assertIn(digest,script.with_suffix('.md').read_text())
            prefix = ['source','observer'] if name in ('oldpwm','xdrain') else ['source']
            self.assertEqual(cmd,[*prefix,*self.images])
            self.assertRaises(ValueError,b.read,name,self.raw)
        self.assertRaises(ValueError,b.args,'unknown','s','o',self.images)
        self.assertRaises(ValueError,b.args,'preheat','s','o',self.images[:3])
        self.assertRaises(ValueError,b.run,'s','o',self.images[:3])
        self.assertRaises(AssertionError,b.join,{})

    def test_cached_and_fresh(self):
        with patch.dict(b.PINS,preheat=sha256(self.raw).hexdigest()), \
                patch.object(b.subprocess,'check_output',return_value=self.raw) as invoke:
            first = b.collect('preheat',['cmd'],self.folder)
            version = self.path.stat().st_ino
            invoke.assert_called_once_with([b.sys.executable,'-B','cmd'])
            self.assertEqual(b.collect('preheat',['cmd'],self.folder),first)
            self.assertEqual(invoke.call_count,1)
            self.assertEqual(b.collect('preheat',['cmd'],self.folder,fresh=True),first)
            self.assertEqual(invoke.call_count,2)
            self.assertEqual(version,self.path.stat().st_ino)
            invoke.return_value = self.raw.rstrip()
            self.assertRaises(ValueError,b.collect,'preheat',['cmd'],self.folder,fresh=True)
            self.assertEqual(self.path.read_bytes(),self.raw)

    def test_no_overwrite(self):
        self.path.write_bytes(self.raw)
        with patch.object(b.subprocess,'check_output') as invoke:
            for fresh in (False,True):
                self.assertRaises(ValueError,b.collect,'preheat',['cmd'],self.folder,fresh=fresh)
            invoke.assert_not_called()
        self.assertEqual(self.path.read_bytes(),self.raw)

    def test_concurrent_publication(self):
        def other(_):
            self.path.write_bytes(b'other')
            return self.raw
        with patch.dict(b.PINS,preheat=sha256(self.raw).hexdigest()), \
                patch.object(b.subprocess,'check_output',side_effect=other):
            self.assertRaises(ValueError,b.collect,'preheat',['cmd'],self.folder)
            self.assertEqual(self.path.read_bytes(),b'other')
            self.assertEqual(list(self.folder.iterdir()),[self.path])

    def test_bad_output(self):
        with patch.object(b.subprocess,'check_output',return_value=self.raw):
            self.assertRaises(ValueError,b.collect,'preheat',['cmd'],self.folder)
        self.assertFalse(self.path.exists())
        for key,value in [('releaseProof',True),('runHistory',True),('physicalAcceptance',True),
                          ('conditional',False),('source','other'),('builds',[1431,2995,3000,1436])]:
            raw = json.dumps(json.loads(self.raw)|{key:value}).encode()
            with patch.dict(b.PINS,preheat=sha256(raw).hexdigest()):
                self.assertRaises(AssertionError,b.read,'preheat',raw)

    def test_changed_checkout(self):
        with patch.object(b,'bind',side_effect=['before','after']) as bind, \
                patch.object(b,'collect') as invoke,patch.object(b,'join') as join:
            self.assertRaises(AssertionError,b.run,'source','observer',self.images,self.folder,fresh=True)
            self.assertEqual(bind.call_count,2)
            self.assertEqual(invoke.call_count,len(b.PINS))
            self.assertTrue(all(call.kwargs['fresh'] for call in invoke.call_args_list))
            join.assert_not_called()
