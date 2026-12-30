from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from joint import wait_activehistory as h


class History(unittest.TestCase):
    def test_exact_reports(self):
        for name,digest in h.PINS.items():
            text = (h.HERE/f'wait_active{name}.md').read_text()
            self.assertIn(digest,text)
            for value in (None,'',b'',b'{}',b'{}\n'):
                with self.assertRaises(ValueError):
                    h.accept(name,value)
        with self.assertRaises(ValueError):
            h.join({})
        with self.assertRaises(ValueError):
            h.join({'proof':b'{}\n'})

    def test_scope_and_labels_even_if_repinned(self):
        def read(label='HOME',**changes):
            row = dict(conditional=True,runHistory=False,physicalAcceptance=False,
                       unconditionalPairReduction=0,releaseProof=False)
            row.update(changes)
            line = f'WAIT_ACTIVE{label} {json.dumps(row)}\n'.encode()
            with patch.dict(h.PINS,home=sha256(line).hexdigest()):
                return h.accept('home',line)
        self.assertTrue(read()['conditional'])
        for changes in (dict(label='BUDGET'),dict(runHistory=True),dict(conditional=False),
                        dict(physicalAcceptance=True),dict(unconditionalPairReduction=1),
                        dict(releaseProof=True)):
            with self.assertRaises(ValueError):
                read(**changes)

    def test_invocations(self):
        root,image,traces,sketch = map(Path,('src','2995.zip','obs','Repetier-parent'))
        args = h.inputs(root,image,traces,sketch)
        self.assertEqual(len(args),15)
        self.assertEqual(set(args),h.PINS.keys()-{'proof'})
        self.assertEqual(args['ascii_host'],[traces])
        self.assertEqual(args['ascii'],[root,image])
        self.assertEqual(args['sample'],['check',traces])
        self.assertEqual(args['budget'],[traces])
        for name in ('size','ring','amort','home','credit','ack'):
            self.assertEqual(args[name],[root,image,sketch])
        for n in (False,0,5):
            with self.assertRaises(ValueError):
                h.run(root,image,traces,sketch,None,n)

    def test_clocks(self):
        for ticks,expected in ((3076815,198),(2911386,188)):
            end = ticks+21*640+47523
            self.assertLess(end,194*16384)
            for remainder in range(125):
                n = 2+end//16384
                self.assertLessEqual(n+(remainder+3*n)//125,expected)
            self.assertEqual(n+(124+3*n)//125,expected)
