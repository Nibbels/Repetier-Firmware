"""Contracts at the join of the clock, dispatch and shutdown checks."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_run as run


class Run(TestCase):
    def test_scripts(self):
        names = run.sources()
        self.assertTrue(all('wait_'+key+'.py' in names for key in run.PROBES))
        self.assertIn('zqueue_check.py',names)
        self.assertNotIn('wait_check.py',names)
        self.assertTrue(all(len(value)==64 for value in names.values()))

    def test_invalid_parallelism(self):
        for jobs in (0,-1,13):
            self.assertRaises(ValueError,run.compute,jobs=jobs)

    def test_linked_tails(self):
        with patch.object(run.wait_level.zpath_retry,'nominal'), \
             patch.object(run.wait_deadline.solo_tx_phase,'run'):
            self.assertRaises(ValueError,run.linked,None,None)

    def test_same_foregrounds(self):
        key = ('broad',84,1)
        progress = dict(models=[dict(model=list(key),regular=dict(timerBounds=dict(byPair=[])))])
        data = {key:('case',None)},None,None
        row = dict(model=list(key),remaining=[['0xec26',q] for q in
                   ('0x1168a','0x246d0','0x27810','0x27812','0x33072')])
        pcs = {q:None for _,q in row['remaining']}
        valid = dict(bounds=[],residual=dict(byForeground=pcs),wire=pcs,
                     spacing=dict(one=dict(phases=10196)),cut=dict(maxCLI=544),
                     stop=dict(limits=dict(due=544),both=dict(due=['bedZeroValid'])))
        with patch.object(run.wait_window,'combine',return_value=[row]), \
             patch.object(run.wait_scope,'rows'),patch.object(run,'broad') as evaluate:
            for changed in [dict(wire={}),dict(spacing=dict(one=dict(phases=10195))),
                            dict(cut=dict(maxCLI=545)),dict(residual=dict(byForeground={})),
                            dict(stop=dict(limits=dict(due=544),both=dict(due=[])))]:
                evaluate.return_value = valid|changed
                self.assertRaises(AssertionError,run.collect,data,progress,None,None,None)
