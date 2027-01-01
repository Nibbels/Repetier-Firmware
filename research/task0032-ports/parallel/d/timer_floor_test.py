"""Cross-check the common direct and shortened Timer0 windows."""
from copy import deepcopy
import unittest

from parallel.d import timer_floor as f, wrap_early_test


class FloorTests(unittest.TestCase):
    def setUp(self):
        fixture = wrap_early_test.EarlyTests()
        fixture.setUp()
        self.proof = fixture.proof
        self.one = dict(bound=992,ordinary=632,bodies=[853,982,1122],releaseProof=False)

    def test_graph_prices(self):
        rows = f.compute(self.proof,self.one)
        for key,prices,prior,ack in (('once',[992,632],3378,14962),
                                     ('original',[1132,632],3518,15102),
                                     ('warmIfPriced',[850,467],3071,14160)):
            row = rows[key]
            self.assertEqual(row['prices'],prices)
            self.assertEqual([row[k]['bound'] for k in ('direct','prior','ack')],
                             [3946,prior,ack])
            for w in ('prior','ack'):
                window = row[w]
                self.assertLess(window['h']+262,window['a']*row['gap'])
                self.assertLess(window['bound']+4096*(w=='prior'),window['h'])
            self.assertEqual(row['fourth']['bare'],2813)
            self.assertEqual(row['fourth']['charged'],3017)

    def test_16_counters(self):
        row = f.windows(self.proof,16,992,632)
        self.assertEqual((row['gap'],row['after']),(1190,1041))
        self.assertEqual([row[k]['h'] for k in ('direct','prior','ack')],[4032,8067,15207])
        self.assertEqual([(v['regular'],v['switched']) for v in row['ack']['branches']],
                         [(10665,10765),(13090,13190),(14962,14755)])
        for p in (16,17):
            self.assertEqual(f.windows(self.proof,p,992,632)['ack']['bound'],14962)

    def test_direct_equality(self):
        for index,pos,value in ((0,10,2931-6-1384-404),(2,10,3080-6-1384-404)):
            data = deepcopy(self.proof)
            data[index][pos] = value-1
            f.direct(data,1126,977)
            data[index][pos] += 1
            with self.assertRaisesRegex(ValueError,'fourth A'):
                f.direct(data,1126,977)
        data = deepcopy(self.proof)
        data[3][3] = 2*977
        with self.assertRaisesRegex(ValueError,'old Timer1'):
            f.direct(data,1126,977)

    def test_initial_barrier(self):
        for p,h,l in ((16,1039,632),(15,992,632),(15,850,632),(14,850,467)):
            with self.assertRaises(ValueError):
                f.windows(self.proof,p,h,l)
        self.assertEqual(f.windows(self.proof,16,1038,632)['prior']['bound'],3424)

    def test_input_identity(self):
        for name,value in (('ordinary',631),('bound',991),('releaseProof',True)):
            with self.assertRaises(AssertionError):
                f.compute(self.proof,dict(self.one,**{name:value}))
        self.proof[-1][-1] += 1
        with self.assertRaises(AssertionError):
            f.compute(self.proof,self.one)
