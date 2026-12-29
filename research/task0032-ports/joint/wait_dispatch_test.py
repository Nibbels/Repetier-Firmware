from unittest import TestCase

from joint import wait_dispatch as d


class Dispatch(TestCase):
    def test_strip_nested_tx(self):
        tr = [(5,0,1),(104,7,0),(0x29f30,71,0),(6,76,1),(7,79,1)]
        def cost(a,b):
            return {(5,6):2,(6,7):3}[a,b]
        self.assertEqual(d.foreground(tr,cost),[(5,0,1),(6,2,1),(7,5,1)])
        self.assertRaises(AssertionError,d.foreground,tr[:2],cost)
        self.assertRaises(AssertionError,d.foreground,tr[:2]+tr[1:],cost)

    def test_pair_counts_do_not_double_bill_sensors_or_cli(self):
        data = {(1,d.SENSOR[0]):20,(2,d.SENSOR[0]):300,(3,0xe434):53,
                (4,d.GRANT[-1]):703,(5,d.PLANNER[0]):35,(6,1):36}
        self.assertEqual(d.count(data,d.AFTER),[4,1076])
        self.assertEqual(d.count(data,d.PLANNER+d.AFTER),[5,1111])
        self.assertEqual(d.count(data,d.HOT),[3,1023])
        self.assertEqual(d.count(data,()),[0,0])

    def test_parent(self):
        item = ['0xee','0x1f412',6,[]]
        def get(rows,opened):
            return d.pairs(dict(timerBounds=dict(byPair=rows),open=opened))
        self.assertEqual(get([item],[1,6]),{(0xee,0x1f412):6})
        self.assertRaises(AssertionError,get,[item],[1,5])
        self.assertRaises(AssertionError,get,[item,item],[1,6])
        self.assertRaises(AssertionError,get,[item[:2]+[10197,[]]],[1,10197])
        self.assertRaises(ValueError,d.accept.checked,b'{}',{})

    def test_extra_activation(self):
        wall,total,direct = d.competitors(13536,18)
        self.assertEqual((wall,total,direct),(266187,702,612))
        self.assertEqual(total-direct,2+wall//3001)
        self.assertGreater(total,647)
        self.assertEqual(647-direct,35)
        self.assertGreater(d.competitors(13536,19)[2],384)
        self.assertEqual(d.competitors(13536,18,0)[1],593)
        for arg in (-1,True,1.5):
            self.assertRaises(ValueError,d.competitors,13536,18,arg)
