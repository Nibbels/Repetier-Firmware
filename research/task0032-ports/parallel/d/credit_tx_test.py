"""Cross-check the status TX lower bound without selecting a simulated phase."""
import itertools
import unittest

from parallel.d import credit_tx as tx
from parallel.d.credit_x_test import previous_ends


class StatusWork(unittest.TestCase):
    def test_population(self):
        for r,h in itertools.product(range(64),range(3)):
            sent=tx.stock(84,r,h)
            if r<=15:
                self.assertGreaterEqual(sent,67)
                self.assertEqual(sent==67,(r,h)==(15,2))
            if sent<68:
                self.assertGreaterEqual(r,15)
        self.assertEqual(tx.stock(84,16,2),66)
        self.assertEqual(tx.stock(71,2,2),67)
        for args in ((84,64,2),(84,15,3),(84,-1,2),(-1,15,2)):
            with self.assertRaises(ValueError):
                tx.stock(*args)

    def test_timer(self):
        cut=tx.timing(3001,3001,285,1006,82)
        self.assertEqual((cut['first'],cut['second']),(4011,6403))
        # A visible end exactly on the flag may still be unprocessed.
        for match in range(1,6011):
            arrived=min(17,(match-1)//640)
            done=max(0,arrived-4)
            foreground=match-285-done*82
            self.assertLessEqual(foreground+1006,cut['second'])
        self.assertEqual(tx.timing(3001,3183,285,1006,82)['second'],6585)

    def test_persistent_demand(self):
        raw=[994,996,998,1000,1002,1004,1006,1008,1010,1018,1019,
             1020,1022,1023,1025,1030,1032,1053,1115,1118,1119,1347,1348,1349]
        bound=tx.service(221,raw,6)
        self.assertEqual(bound,dict(returns=36,openings=39,fragments=4,cap=6420))
        # Allow every distribution across 1 to 3 pending windows. Split
        # only when the entire 23-open graph no longer suffices.
        for windows in range(1,4):
            for counts in itertools.product(range(37),repeat=windows):
                if sum(counts)>36:
                    continue
                total=0
                for returned in counts:
                    opens=returned+1
                    total+=640+6
                    if opens>23:
                        total+=raw[23]
                        opens-=23
                    total+=raw[opens]
                self.assertLessEqual(total,bound['cap'])
        self.assertGreater(tx.service(221,raw,6,needed=4)['cap'],6585)
        for changes in (dict(needed=0),dict(ends=-1),dict(b_flags=0.5)):
            with self.assertRaises(ValueError):
                tx.service(221,raw,6,**changes)

    def test_wire_edges(self):
        # A reduction of one cycle leaves the relaxed wire inequality open.
        self.assertEqual(previous_ends(11252,6585+2*285+3*74),2)
        self.assertEqual(previous_ends(11252,6584+2*285+3*74),3)
        self.assertEqual(previous_ends(11252,6585+2*285+2*74),3)
        self.assertLessEqual(previous_ends(10612,6585+285),2)
        self.assertGreater(previous_ends(11892,6704+2*285+3*74),2)
