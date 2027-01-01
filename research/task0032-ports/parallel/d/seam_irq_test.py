"""Opposite endpoints and independent phase checks of the lookahead bound."""
import unittest
from parallel.d import seam_irq as s

RAW=[994,996,998,1000,1002,1004,1006,1008,1010,1018,1019,
     1020,1022,1023,1025,1030,1032,1053,1115,1118,1119,1347,1348,1349]


class GuardWindow(unittest.TestCase):
    def test_slack(self):
        for guard in (19,21):
            p=s.required(8989+guard,RAW)
            self.assertEqual(p['wall'],9453+guard)
            early=s.compare(8989,guard,p['wall'],144101431,144114770)
            late=s.compare(8989,guard,p['wall'],144105533,144114913)
            self.assertEqual(late['relative'],-73-guard)
            self.assertEqual(late['allowance']-666,-275-guard)
            self.assertGreater(early['allowance'],597)
        self.assertEqual(s.required(8992,RAW)['wall'],9456)
        for clocks in (584+19,8991,8192):
            with self.assertRaises(ValueError):
                s.required(clocks,RAW)

    def test_all_phases(self):
        # Direct necessary conditions if a B is still pending. Give every
        # possible residual IRQ cycle to the attempted delay after its flag.
        work=8992
        for r in range(232):
            end=work+232+r
            open_budget=1+r//17
            complete=RAW[open_budget]+6+r
            for phase in range(1,4097):
                self.assertLess(phase+4096+complete,end)
        # Without a second B there are at most 463 IRQ clocks, also before
        # the first B. Deliberately pay a full 20-open fragment twice.
        self.assertLess(2*(RAW[20]+6)+463,4096)

    def test_relaxed_assumptions(self):
        with self.assertRaises(ValueError):
            s.required(9008,RAW,entry=13)
        with self.assertRaises(ValueError):
            s.required(9008,RAW,b=200)
        for price in (-1,0,1.5):
            with self.assertRaises(ValueError):
                s.blocking(100,RAW,price)
        with self.assertRaises(ValueError):
            s.blocking(100,RAW[:19])
