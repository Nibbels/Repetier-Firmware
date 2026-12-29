"""Controls for the small patch applied to the reviewed pair table."""
from hashlib import sha256
import unittest
from unittest.mock import patch

from joint import finish as f, verify


class FinalChecks(unittest.TestCase):
    def setUp(self):
        rows = [['pc','first',10196,[[1,1]]],['pc','last',2,[[2,1]]]]
        self.base = dict(open=[2,10198],timerBounds=dict(byPair=rows),
                         timingGroups=dict(common=dict(sufficientExceptUnresolved=[[2,1]])))

    def test_planar_subset(self):
        rows = self.base['timerBounds']['byPair']
        profiles = dict(flat=dict(byPair=rows,open=[2,10198],sufficient=[[2,1]]),
                        both=dict(byPair=[],open=[0,0],sufficient=[[1,1]]))
        self.assertEqual(f.planar(profiles,[['pc','first']]),dict(flat=[1,2],both=[0,0]))
        with self.assertRaises(AssertionError):
            f.planar(profiles,[['pc','last']])

    def test_exact_delta(self):
        got = f.subtract(self.base,[['pc','first']],1)
        self.assertEqual(got['open'],[1,2])
        self.assertEqual(self.base['open'],[2,10198])

    def test_missing_duplicate_partial(self):
        for pair in ([['pc','absent']],[['pc','first']]*2,[['pc','last']]):
            with self.assertRaises(AssertionError):
                f.subtract(self.base,pair,1)

    def test_changed_common_bound(self):
        self.base['timingGroups']['common']['sufficientExceptUnresolved'] = [[3,1]]
        with self.assertRaises(AssertionError):
            f.subtract(self.base,[['pc','first']],1)

    def test_heat_bound(self):
        row = dict(faults=dict(bounds=[f.STOP+[386,786,377,10196,[[1,1]]]]))
        model = dict.fromkeys(f.LABELS,row) | dict(model=['broad',74,1])
        f.heat_bound(model,786)
        with self.assertRaises(AssertionError):
            f.heat_bound(model,787)
        with self.assertRaises(AssertionError):
            f.heat_bound(model | dict(model=['broad',84,1]),783)

    def test_dispatch_requires_marker_and_both_alternatives(self):
        bounds = [f.STOP+[386,776,367,10196,[[1,1]]]]
        unresolved = dict(any=dict(nonHeatWait=[]))
        row = dict(faults=dict(bounds=bounds,unresolved=unresolved))
        model = dict.fromkeys(f.LABELS,row) | dict(model=['broad',84,1])
        duty = dict(markerExcluded=True,queuedM116TX=74)
        f.dispatch_bound(model,duty)
        for key,value in (('markerExcluded',False),('queuedM116TX',84)):
            with self.assertRaises(AssertionError):
                f.dispatch_bound(model,duty | {key:value})
        unresolved['any']['nonHeatWait'].append(f.STOP)
        with self.assertRaises(AssertionError):
            f.dispatch_bound(model,duty)

    def test_cache(self):
        base = dict(scripts={},joint=f.recheck.RESULT,baseline=f.recheck.BASE,
                    releaseProof=False,runHistory=False,physicalAcceptance=False)
        raw = f.recheck.cache.encode(base)
        with patch.object(verify,'RESULT',sha256(raw).hexdigest()):
            self.assertEqual(verify.checked(raw,{}),base)
            for record,scripts in ((raw+b' ',{}),(raw,{'new':1})):
                with self.assertRaises(ValueError):
                    verify.checked(record,scripts)


if __name__=='__main__':
    unittest.main()
