import unittest

from joint import wait_rxlevelspan as level


class LevelReads(unittest.TestCase):
    def test_early(self):
        owners = {'old':{'firstOpen':[615,677]},'new':{'firstOpen':[633,695]}}
        pair = [28408,6226650,7731,350]
        service = dict(compb=1212)
        self.assertEqual(level.early(6225759,pair,service,owners),543)
        pair[1] += 542
        self.assertEqual(level.early(6225759,pair,service,owners),1)
        pair[1] += 1
        self.assertRaises(ValueError,level.early,6225759,pair,service,owners)

    def test_carry(self):
        row = dict(nextA=6511706,mask=519,at=6510447,pending=0,compa=[[0,6509082,6509313]])
        b,o = level.grid.calendar(row['at'],6526225)
        service = dict(compa=1050)
        self.assertEqual(level.carry(row,service,b,o),6512901)
        b[1] = (28479,6512901+1886,339)
        self.assertRaises(ValueError,level.carry,row,service,b,o)

    def test_triple(self):
        wide = [555,557,558,734,791,793]
        inside = [240,242,244,349,406,408]
        self.assertEqual(level.costs(wide,339,350,inside,626),[1238,1485,1569])
        self.assertRaises(ValueError,level.costs,wide,339,350,inside,734)
        self.assertEqual(level.costs(wide,495,575,None,734,True),[1250,1508,1647])
