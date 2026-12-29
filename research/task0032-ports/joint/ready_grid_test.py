"""Independent Timer0 timeline and one-clock boundary controls."""
import unittest
from joint import ready_grid as g


class FirstReady(unittest.TestCase):
    def test_positions(self):
        for age in g.AGES:
            for pc in g.SITES:
                mask = g.possible(pc,age)
                step = pc==g.s.STEP
                for overflow in range(1,16385):
                    nxt = 1+(overflow+63)%4096
                    prior = nxt-4096
                    row = ((prior-overflow-64)//4096)%4
                    least = 232+(141 if step else 1)
                    most = age+(177 if step else 2)+(164 if step else 82)+(728,837,797,797)[row]
                    expected = min(nxt,overflow)>=1532 and least<=-prior<=most
                    self.assertEqual(expected,bool(mask&(1<<(overflow-1))))

    def test_crossing(self):
        third,step = g.SITES
        a,b = g.possible(third,0),g.possible(step,0)
        self.assertEqual((a.bit_count(),b.bit_count(),(a|b).bit_count()),(2567,3035,3595))
        self.assertEqual(g.bounds(step,0),[(3027,3723),(2918,3723),(2958,3723),(2958,3723)])
        cases = {(third,1):{(259,311):g.COMMON},(step,2):{(1184,1):g.COMMON}}
        self.assertEqual(g.partition(cases,{third:a,step:b}),[[1,6601],[260,560],[1185,3035]])
        cases[step,2][g.f.LIMIT,32] = b&-b
        self.assertEqual(g.partition(cases,{third:a,step:b})[-1],[None,1])

    def test_saturated(self):
        for age in g.AGES:
            for pc in g.SITES:
                window = g.possible(pc,age)
                self.assertFalse(window & ~g.COMMON)
                self.assertFalse(window & ~g.possible(pc,1523))
        self.assertRaises(AssertionError,g.possible,g.s.THIRD,1524)
        self.assertRaises(ValueError,g.compute,jobs=0)


if __name__=='__main__':
    unittest.main()
