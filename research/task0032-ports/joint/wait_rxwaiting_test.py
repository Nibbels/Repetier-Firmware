from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxwaiting as w


class Waiting(TestCase):
    def setUp(self):
        self.timer = dict(retirementFlags=[71150,171151,271152,371153],wall=10778)
        self.paths = dict(resume=dict(ret=[230,231,232,584,585]),
                          retire=dict(ret=[285,290,291,292,294]))
        for key,row in self.paths.items():
            row.update(minimum=17 if key=='retire' else 10,old=[352,353,374,375,376],
                       full=987,fresh=[202,203,204,218,219])
        self.fg = w.front.CURVES['zeroE']

    def test_calendar(self):
        b,o = w.calendar()
        self.assertEqual(len(b),25)
        self.assertIn((27000,459482,354),b)
        self.assertIn((7375,393882,85),o)
        self.assertEqual(len(o),6)
        self.assertRaises(ValueError,w.prior,b'WAIT_RXPERIODS {}\n')

    def test_end(self):
        data = w.bounds(self.timer,self.paths,36,self.fg)
        self.assertEqual(data['flags'],[371153,403922,436691,471154])
        self.assertEqual(data['byRun'],[1231,1605,1689])
        self.assertEqual(data['prices'],[677,682,684,976,978])
        with patch.object(w,'END',471154):
            self.assertRaises(AssertionError,w.bounds,self.timer,self.paths,36,self.fg)
        self.assertRaises(AssertionError,w.bounds,self.timer,self.paths,36,w.front.CURVES['noHeater'])

    def test_displacements(self):
        for m in (-1,5,True):
            self.assertRaises(ValueError,w.service,self.paths,self.fg,m)
        self.paths['retire']['minimum'] = 4
        self.assertRaises(AssertionError,w.service,self.paths,self.fg,4)

    def test_limit(self):
        self.paths['retire']['ret'][2] += 49
        self.assertEqual(w.bounds(self.timer,self.paths,36,self.fg)['byRun'][0],1279)
        self.paths['retire']['ret'][2] += 1
        self.assertRaises(AssertionError,w.bounds,self.timer,self.paths,36,self.fg)

    def test_suffix(self):
        timing = w.bounds(self.timer,self.paths,36,self.fg)
        tail = w.suffix(timing,self.fg)
        self.assertEqual(tail,dict(clear=468792,one=583,empty=470071,zero=499,last=470654))
        self.assertRaises(AssertionError,w.suffix,timing|dict(compb=2000),self.fg)
        self.assertRaises(AssertionError,w.suffix,timing,(392,451))
        self.assertEqual(470374+tail['zero']+49,470922)
