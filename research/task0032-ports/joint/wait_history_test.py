"""Drift and coverage checks for the combined heater-history replay."""
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from joint import wait_history as h


class History(TestCase):
    def test_merge(self):
        row = dict(builds=h.pair.ORDER,conditional=True,runHistory=False,
                   physicalAcceptance=False,releaseProof=False)
        reports = {k:dict(row) for k in h.PINS}
        def signatures(rows):
            return {k:h.wait_replay.digest(v) for k,v in rows.items()}
        with patch.object(h,'PINS',signatures(reports)):
            self.assertEqual(h.validate(reports),h.PINS)
            for k in reports:
                self.assertRaises(AssertionError,h.validate,{n:r for n,r in reports.items() if n!=k})
                self.assertRaises(AssertionError,h.validate,reports|{k:dict(row,trace='different')})
        for key in ('conditional','runHistory','physicalAcceptance','releaseProof','builds'):
            changed = reports|dict(ack=row|{key:() if key=='builds' else not row[key]})
            with patch.object(h,'PINS',signatures(changed)):
                self.assertRaises(AssertionError,h.validate,changed)

    def test_coverage(self):
        used = set()
        img = SimpleNamespace(code=SimpleNamespace(used=used))
        def evaluate(root,inputs,**kwargs):
            self.assertFalse(used)
            used.update([1,2])
            return 5
        with patch.object(h.wait_zbound,'evaluate',evaluate),patch.object(h.wait_bridge,'evaluate',evaluate), \
             patch.object(h.wait_supply,'evaluate',evaluate), \
             patch.object(h.wait_replay,'evaluate',evaluate),patch.object(h.wait_reverse,'evaluate',evaluate), \
             patch.object(h.wait_inflight,'evaluate',evaluate),patch.object(h.wait_packet,'evaluate',evaluate), \
             patch.object(h.wait_prior,'evaluate',evaluate),patch.object(h.wait_ack,'evaluate',evaluate), \
             patch.object(h.wait_chain,'evaluate',evaluate),patch.object(h.wait_series,'evaluate',evaluate):
            data = h.evaluate(None,(None,img),sites=[])
            self.assertEqual(set(data),set(h.PINS)-{'forward','jobE'})
            self.assertTrue(all(v==(5,[1,2]) for v in data.values()))
            self.assertEqual(used,{1,2})
            self.assertRaises(AssertionError,h.evaluate,None,(None,img),sites=[])

    def test_source_reference(self):
        row = dict(conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)
        reports = dict(job=row,costs=dict(row,build=2995))
        with patch.object(h,'EXTRA',{k:h.wait_replay.digest(r) for k,r in reports.items()}):
            self.assertEqual(h.validate_extra(reports),h.EXTRA)
            self.assertRaises(AssertionError,h.validate_extra,dict(job=row))
            self.assertRaises(AssertionError,h.validate_extra,reports|dict(job=dict(row,edges=0)))

    def test_parameters(self):
        for jobs in (0,5):
            self.assertRaises(ValueError,h.check,'.','.',1,2,3,4,jobs=jobs)
        self.assertRaises(ValueError,h.check,'.','.',1,2)
