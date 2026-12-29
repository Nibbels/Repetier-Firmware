"""Cross-build trace and instruction identity constraints."""
from hashlib import sha256
import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from joint import wait_grant_pair as g


class Pair(TestCase):
    def test_inputs(self):
        for jobs in (-1,0,5):
            self.assertRaises(ValueError,g.check,'.',jobs=jobs)
        for args in ([],[1,2],[1,2,3,4,5]):
            self.assertRaises(AssertionError,g.bind,args)
        with patch.object(g.base,'verify') as verify,patch.object(g.inventory,'compare') as compare:
            g.bind(range(4))
            self.assertEqual([x.args[1] for x in verify.call_args_list],list(g.inventory.DURABLE+g.DATE))
            self.assertEqual([x.args for x in compare.call_args_list],[(0,2),(1,3)])

    def test_fetch(self):
        def image(code=b'ab',args=('r13',),comment=''):
            return SimpleNamespace(code={0:(2,'pop',args,comment)},flash=code)
        ref = image()
        ok = g.Instructions(image(comment='label'),ref)
        self.assertEqual(ok[0][:3],ref.code[0][:3])
        self.assertEqual(ok.used,{0})
        for altered in (image(b'ac'),image(args=('r12',))):
            self.assertRaises(AssertionError,g.Instructions(altered,ref).__getitem__,0)

    def test_all_builds(self):
        pcs = [0xe438,0xec26,0x29f80]
        valid = dict(trace='x',releaseProof=False)
        row = valid,pcs
        self.assertRaises(AssertionError,g.compare,[row]*4)
        sha = sha256((json.dumps(valid,sort_keys=True)+'\n').encode()).hexdigest()
        with patch.object(g,'REPORT',sha):
            result = g.compare([row]*4)
            self.assertEqual(result['distinctFetchedAddresses'],3)
            for delta in ((valid,pcs[:-1]),(valid|dict(trace='y'),pcs)):
                self.assertRaises(AssertionError,g.compare,[row]*3+[delta])
            self.assertRaises(AssertionError,g.compare,[row]*3)
            self.assertRaises(AssertionError,g.compare,[(valid,pcs[:-1])]*4)
