from unittest import TestCase

from joint import wait_rxjoinrx_test as prior, wait_rxrastergrid as grid


PRICES = [555,557,558,560,791,793]
WIDE = [555,557,558,734,791,793]
UNTIL = 5178074


class RasterGrid(TestCase):
    def test_only_first_read(self):
        path = prior.PATH
        self.assertEqual(grid.costs([path],prior.FRONT),PRICES)
        self.assertEqual(grid.costs({'plain':path},prior.FRONT),PRICES)
        self.assertEqual(grid.rx.costs([path],prior.FRONT,True),WIDE)
        self.assertRaises(ValueError,grid.rx.reads,WIDE,345,350)
        self.assertEqual(grid.reads(PRICES,345,350),[1258,1571,1655])
        self.assertEqual(grid.reads(PRICES,345,371)[0],1279)
        self.assertRaises(ValueError,grid.reads,PRICES,345,372)
        for k in (1,2):
            peak = max(WIDE[k+i+j]+231*i+fee
                       for i in range(2) for j,fee in enumerate((0,345,350)))
            self.assertEqual(grid.reads(PRICES,345,350)[k],84+peak+k*82+33)

    def test_price_family(self):
        path = prior.PATH
        late = path|dict(ret=[230,231,232,233,234,235])
        self.assertEqual(grid.costs([path,late],grid.FRONT)[:4],[570,571,573,575])
        self.assertRaises(ValueError,grid.costs,[],grid.FRONT)
        self.assertRaises(ValueError,grid.costs,[path],(169,171,173,175,177,179))
        self.assertRaises(ValueError,grid.costs,[path|dict(minimum=5)],grid.FRONT)
        self.assertRaises(ValueError,grid.reads,PRICES[:5],345,350)

    def test_phase(self):
        self.assertEqual(grid.interval(PRICES,grid.rx.SERVICE,1258),(-852,936))
        rows = [grid.packet(t,UNTIL,PRICES) for t in grid.FIRST]
        self.assertEqual([x['pair'][2] for x in rows],[7639,7648,7652,7659])
        self.assertEqual([[r[3]-r[1] for r in x['candidates']] for x in rows],
                         [[856,216,-424],[553,-87,-727],[380,-260],[894,254]])
        self.assertEqual([x['one'] for x in rows],[339,339,339,345])
        self.assertEqual(rows[-1]['last']+grid.p.TAIL,5048667)
        self.assertRaises(ValueError,grid.packet,grid.FIRST[-1],5048667,PRICES)

    def test_calendar(self):
        extra = grid.exceptions(4398221,PRICES,WIDE)
        self.assertEqual(extra['limits'],[[373,371],[755,698],[616,614]])
        self.assertEqual(extra['count'],47)
        self.assertEqual(extra['adc'],list(range(27968,28129,32)))
        self.assertEqual(extra['single'],[28033,28062])
        self.assertEqual(extra['third'],[28000])
        self.assertEqual(extra['heavier'],[27984,28080])

    def test_boundaries(self):
        first = grid.FIRST[0]
        for offset,expected in ((-81,False),(-80,True),(428,True),(429,False)):
            row = grid.packet(first+offset,UNTIL,PRICES)
            i = 20 if offset<0 else 22
            self.assertEqual(i in [r[0] for r in row['candidates']],expected)
        for name,pin in grid.PINS.items():
            self.assertRaises(ValueError,grid.s.load,name,b'{}\n',pin)
