"""X44 #2995. Regression checks for the idle deadline and its alternatives."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from joint import wait_rxphase as phase


class Phase(unittest.TestCase):
    def test_seed(self):
        self.assertEqual(phase.start(phase.SEED),40153)
        for key in ('age','skip','level','pc','wait','cut','last'):
            seed = deepcopy(phase.SEED)
            seed[1][key] += 1
            with self.assertRaises(ValueError):
                phase.start(seed)
        for key in ('pin','z'):
            seed = deepcopy(phase.SEED)
            seed[1][key][0] ^= 2
            with self.assertRaises(ValueError):
                phase.start(seed)

    def test_credit(self):
        seed = deepcopy(phase.SEED)
        seed[0] = (114631740,114631196,545)
        with self.assertRaises(ValueError):
            phase.start(seed)
        for old in (40152,40153,40154):
            self.assertEqual(phase.F11+(42014-old)+1,phase.F12+(40153-old))

    def test_split(self):
        p = dict(slots=[(437,440)],probe=(775,914))
        result = phase.split(p)
        self.assertEqual(result['flags'],[34861,36000])
        self.assertEqual(result['flags'][0]-result['raisedBy'],11)
        self.assertEqual(result['done51'],32953)
        self.assertEqual(result['write4'],[34182,34205])
        for bad in (dict(slots=[(437,441)]),dict(probe=(775,915))):
            with self.assertRaises(AssertionError):
                phase.split(p|bad)

    def test_alternate_cost(self):
        with patch.object(phase.pair,'FG',(208,210,213)):
            with self.assertRaises(AssertionError):
                phase.carry()
        profiles = {'resume-pulse':dict(probe=(859,1006))}
        row = phase.later(profiles)
        self.assertEqual(row['afterResume'],[36000,37527])
        self.assertEqual(row['nextIdle'],[39001,40528])
        self.assertEqual(row['noSplitBefore'],[43863,73874])
        with self.assertRaises(AssertionError):
            phase.later({'resume-pulse':dict(probe=(859,1007))})


if __name__=='__main__':
    unittest.main()
