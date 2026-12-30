from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxnext as n


class Next(TestCase):
    def setUp(self):
        self.paths = dict(idle=dict(ret=[313,314,315,316,317]),
                          resume=dict(ret=[230,231,232,584,585]),
                          retry=dict(ret=[273,274,275,276,277]),
                          retire=dict(ret=[285,290,291,292,294]))
        for key,row in self.paths.items():
            row.update(minimum=17 if key=='retire' else 10,old=[352,353,374,375,376],
                       fresh=[202,203,204,218,219] if key=='resume' else [170,171,172,233,234])

    def test_packets(self):
        row = n.block(self.paths)
        self.assertEqual(row['prices'],[799,800,803,1070,1072])
        self.assertEqual(row['byRun'],[1276,1625,1709])
        self.assertEqual(row['packetMax'],[1276]*4+[1262])
        self.assertEqual(row['cases'],110+109+108)
        self.assertFalse(any(row['open']))

    def test_transition(self):
        bad = n.block(self.paths,forced=False)
        self.assertEqual(bad['byRun'],[1304,1625,1709])
        self.assertEqual(bad['open'],[[10,11,12,35,36,37,61,62,63,86,87,88],[],[]])
        self.assertEqual(n.block(self.paths,77)['byRun'][0],1279)
        self.assertEqual(n.block(self.paths,78)['open'],bad['open'])
        with patch.object(n.null,'CURVE',n.v.FG):
            self.assertTrue(any(n.block(self.paths)['open']))

    def test_guards(self):
        for m in (-1,5,True):
            self.assertRaises(ValueError,n.latency,self.paths,m)
        for t in (73,85,74.0):
            self.assertRaises(ValueError,n.block,self.paths,t)
        self.paths['retire']['minimum'] = 4
        self.assertRaises(AssertionError,n.latency,self.paths,4)

    def test_queue(self):
        self.assertEqual((n.FIRST_MOVE,n.END),(24080,81679))
        with patch.object(n,'FIRST_MOVE',n.END-2*34465):
            self.assertRaises(AssertionError,n.block,self.paths)
