"""Cross-check rounded E envelopes and periodic windows on the real profiles."""
from fractions import Fraction
from math import ceil
from pathlib import Path
import tempfile
import unittest

from joint import step_capacity_profiles as p


def exhaustive(lines):
    # Enumerate every integer count in the relaxed interval, then all
    # circular windows. Use total cost without partial-line estimates here.
    values = [max(2604*(8388608+419431)*e-8388608*(1045*n+46*e-54)
                  if e else 0 for e in range(lo,hi+1)) for n,lo,hi in lines]
    if sum(values)>0:
        raise ValueError('Unbounded repetition')
    peak = 0
    for start in range(len(values)):
        total = 0
        for d in values[start:]+values[:start]:
            total += d
            peak = max(peak,total)
    bound = 1+ceil(1+Fraction(419431,8388608)+
                   (19585+2190+Fraction(peak,8388608))/2604)
    return peak,bound


class Profiles(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jobs = list(p.inputs.inputs())

    def test_all_fixed_flows(self):
        report = p.check()
        self.assertTrue(report['conditional'])
        self.assertFalse(report['releaseProof'] or report['physicalAcceptance'])
        self.assertIsNone(report['hostRows'])
        self.assertFalse(report['serviceRechecked'] or report['clippedGraphRechecked'])
        mixed = report['fixed']['mixed']
        for result,expected in [(mixed['33-228'],(11,79579,86245)),
                                (mixed['229-300'],(15,106243,112909)),
                                (report['variable']['mixed'],(26,179569,186235))]:
            self.assertEqual((result['upper'],result['withinOne'],
                              result['fullIfAlignedOrTwoMissing']),expected)
        for key in ('short','long'):
            self.assertEqual(report['variable'][key],mixed['33-228'])

    def test_rounded_limits(self):
        short,mixed,long = self.jobs
        lengths = [list(p.ranges(j,33,300)) for j in self.jobs]
        self.assertEqual([sum(n for n,_,_ in lines) for lines in lengths],[9174,6392,12191])
        self.assertEqual(set(lengths[0]),{(1402,0,11),(30,0,11),(31,0,11)})
        self.assertEqual(lengths[1][0],(1524,17,525))
        self.assertEqual(lengths[2],[(12191,88,2688)])
        for k in range(4):
            chunk = lengths[1][1+64*k:65+64*k]
            self.assertTrue(all(n in (30,31) for n,_,_ in chunk[:32]))
            self.assertTrue(all(n in (7,8) for n,_,_ in chunk[32:]))
            self.assertEqual(chunk.count((7,0,3)),12)
        for m,e in ((228,2),(229,3)):
            low = list(p.ranges(mixed,m,m))
            self.assertEqual({hi for n,_,hi in low if n==7},{e})
            self.assertTrue(all(lo>=2 for n,lo,_ in low if n>=30))

    def test_independent_windows(self):
        for job in self.jobs:
            for a,b in ((33,33),(100,100),(228,228),(229,229),(300,300),(33,300)):
                lines = list(p.ranges(job,a,b))
                result = p.envelope(lines)
                self.assertEqual((result['peakUnits'],result['upper']),exhaustive(lines))

    def test_no_credit_for_optional_e(self):
        # Even unlimited X work on an E-free line cannot fund a later booking.
        self.assertEqual(p.worst(10000,0,2),(0,0))
        self.assertLess(p.worst(10000,1,2)[0],0)
        self.assertEqual(p.envelope([(10000,0,2)])['upper'],11)
        bad = [(7,0,3),(10000,0,2)]
        for check in (exhaustive,p.envelope):
            self.assertRaises(ValueError,check,bad)
        self.assertGreater(p.envelope([(7,0,3),(10000,1,2)])['peakUnits'],0)

    def test_invalid_or_excessive(self):
        for pair in ((32,100),(33,301),(300,33),(33.,33),(True,100)):
            with self.assertRaises(ValueError):
                list(p.ranges(self.jobs[0],*pair))
        for line in ((1,1,1),(3,-1,1),(3,2,1),(0,0,0),(7,0,True)):
            self.assertRaises(ValueError,p.worst,*line)
        self.assertRaises(ValueError,p.envelope,[])
        self.assertRaisesRegex(ValueError,'headroom',p.envelope,
                               [(7,3,3)]*54000+[(50000,1,1)])
        with tempfile.TemporaryDirectory() as work:
            path = Path(work)/'changed.zip'
            path.write_bytes(b'wrong input')
            self.assertRaisesRegex(ValueError,'2995',p.host,self.jobs,path)


if __name__=='__main__':
    unittest.main()
