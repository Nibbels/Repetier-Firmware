"""One program load per worker and independent acceptance of all subreports."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from joint import wait_replay as w


class Combined(TestCase):
    def test_instruction_sets(self):
        code = SimpleNamespace(used=set())
        def check(root,inputs):
            self.assertFalse(code.used)
            code.used.add(54)
            return True
        with patch.dict(w.CHECKS,dict.fromkeys(w.CHECKS,check)):
            rows = w.evaluate(None,(None,SimpleNamespace(code=code)))
            self.assertEqual(code.used,{54})
            self.assertTrue(all(v==(True,[54]) for v in rows.values()))
            self.assertRaises(AssertionError,w.evaluate,None,(None,SimpleNamespace(code=code)))

    def test_binding(self):
        sites = [0xd8cc,0xd996,0xd99a,0xda16,0xda80]
        prior = dict(conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False,
                     rows=[dict(ocr=225,nextFlag=832),dict(ocr=241,nextFlag=1856)])
        wire = {f'{tx}-before-RX{i}-{name}':dict(positions=dict(
                    dropped=list(range(tx-44+j if i==1 else 0))))
                for tx in (74,84) for i in (1,2) for j,name in enumerate(('read','event'))}
        parts = dict(grant=({},[]),erx=({},[]),overlap=(wire,[]),previous=(prior,sites))
        row = parts,sites
        with patch.object(w.pair,'compare',return_value={}),patch.object(w.wait_erx,'merge',return_value={}):
            self.assertRaises(AssertionError,w.summary,[row]*4)
            with patch.object(w,'digest',side_effect=lambda x:(
                    w.PINS['overlap'] if x else w.PINS['grant'])),patch.dict(w.PINS,erx=w.PINS['grant']):
                self.assertTrue(w.summary([row]*4)['modelLossReproduced'])
                different = deepcopy(row)
                different[0]['previous'][0]['rows'][0]['ocr'] = 224
                self.assertRaises(AssertionError,w.summary,[row]*3+[different])
                self.assertRaises(AssertionError,w.summary,[different]*4)
                self.assertRaises(AssertionError,w.summary,[(parts,sites[:-1])]*4)
                wire['84-before-RX1-read']['positions']['dropped'].pop()
                self.assertRaises(AssertionError,w.summary,[row]*4)

    def test_args(self):
        for jobs in (0,-1,5):
            self.assertRaises(ValueError,w.check,'.',jobs=jobs)
