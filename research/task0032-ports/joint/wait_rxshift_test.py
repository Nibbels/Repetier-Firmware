from itertools import product
import unittest

from joint import wait_rxshift as s


class Shift(unittest.TestCase):
    def test_sender(self):
        self.assertEqual(len(s.LINE),64)
        self.assertEqual(s.schedule(0)[-1],(114679215,10))
        self.assertEqual([s.schedule(i)[0][0]%640 for i in s.SHIFTS],
                         [(s.START+i)%640 for i in range(-320,320)])
        self.assertEqual(len({s.schedule(i)[0][0]%640 for i in s.SHIFTS}),640)

    def test_integer_chains(self):
        spans = [(a,b) for a in range(-2,3) for b in range(a,3)]
        for windows in product(spans,repeat=3):
            expected = sum(a<=b<=c for a,b,c in product(*(range(i,j+1) for i,j in windows)))
            self.assertEqual(s.count(windows),expected)
        self.assertRaises(ValueError,s.count,[(3,2)])

    def test_group_only_unchanged_paths(self):
        x,y = ((-1,1),(-1,0)),((0,1),(1,1))
        rows = [(-1,x),(0,x),(1,y)]
        self.assertEqual(s.partition(rows,range(-1,2)),[x,y])
        self.assertEqual(sum(map(s.count,(x,y))),5)
        self.assertRaises(AssertionError,s.partition,rows[1:],range(-1,2))
        self.assertRaises(AssertionError,s.partition,[(-1,x),(0,y),(1,y)],range(-1,2))
        z = ((0,1),(0,0))
        self.assertRaises(AssertionError,s.partition,[(-1,x),(0,z),(1,y)],range(-1,2))

    def test_delay_cannot_move_a_later_immediate_byte(self):
        reads = [(90,130,0),(730,763,0)]
        result = s.win.bounds(reads,[(90,97),(730,730)],[(85,99),(722,750)],[0,640])
        self.assertEqual(result,[(90,90),(730,730)])
