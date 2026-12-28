"""Small independent checks. No ZIP or generated checkpoint needed."""
from unittest import TestCase, main
from unittest.mock import patch

import solo_auto_uart as uart


class Entry(TestCase):
    def test_ring(self):
        # Independent actual indices, including all wrap boundaries.
        for head in range(64):
            for tail in range(64):
                reached = set()
                pos = tail
                while pos != head:
                    pos = (pos+1) % 64
                    reached.add(pos)
                for marker in (None,*range(64)):
                    cap = 84 if marker in reached else 74 if marker is None else 78
                    self.assertEqual(uart.tx_bound(True,head,tail,marker), cap if reached else 61)
                    self.assertEqual(uart.tx_bound(False,head,tail,marker), 0)

    def test_bad_index(self):
        for state in ((-1,0,None),(0,64,None),(1,3,64)):
            with self.assertRaises(AssertionError):
                uart.tx_bound(True,*state)

    def test_terminal(self):
        active,pending = tuple(range(172,179)),tuple(range(204,211))
        row = (1,110,110,110,110,110,110)
        profiles = lambda r:list(uart.terminal_profiles(r,active,{},pending,13))
        self.assertEqual(profiles((109,)*7),[(109,)*7])
        self.assertEqual(profiles(row),[row,tuple(range(173,180)),tuple(range(205,212))])
        with self.assertRaises(AssertionError):
            list(uart.terminal_profiles(row,active,{4:742},pending,13))

    def test_union(self):
        a,b = (0xec26,0x70a2),(0xec26,0x33534)
        c = (0xe7f6,0x33534)
        original = {a:7,b:1,c:9}
        case = ('test',84,1,original,{a[1]:(109,)*7,b[1]:(152,)*7},
                {},(),(),{},(),{},{},13,())
        with patch.object(uart.chain,'check',side_effect=[{a:9},{a:2,b:2}]):
            self.assertEqual(uart.settle({},case),{a:3,c:9})
        self.assertEqual(original,{a:7,b:1,c:9})

    def test_reset_regression(self):
        # Retain the old costs for the reset endpoints. Only a genuinely
        # returning branch can admit another regular timer after the CLI.
        tables = {0x70a0:(1,)+(110,)*6,0x70a2:(109,)*7,
                  0x33532:(1,153,158,163,165,170,175),0x33534:(152,157,162,164,169,174,176)}
        normal = {0x70a0:(1,14,19,21,22,31,32),0x70a2:(13,18,20,21,30,31,33),
                  0x33532:(1,63,68,73,75,80,85),0x33534:(62,67,72,74,79,84,86)}
        rows = {0xec24:(1,828,834,840,1005,1088,1515),0xec26:(827,833,839,1004,1087,1514,1520)}
        pairs = {(i,p):uart.chain.COMMON for i in rows for p in tables
                 if i==0xec26 or tables[p][0]!=1}
        case = ('broad',84,1,pairs,tables,{},(172,173,174,239,240,861,862),(),
                rows,(739,850,808,808),{0xec26:{0:625},0xec24:{1:626}},
                {0xec24:(1,)},13,(204,205,206,224,225,226,227))
        self.assertEqual(uart.counts(pairs),[6,61176])
        self.assertEqual(uart.settle(tables,case),pairs)
        self.assertEqual(uart.settle(normal,case),{})
        # Joining both alternatives again must fail the same check.
        with patch.object(uart,'terminal_profiles',uart.chain.walks):
            self.assertEqual(uart.settle(normal,case),pairs)
        self.assertEqual(uart.conditional_tx(case,0),{})
        self.assertEqual(uart.conditional_tx(case,84),pairs)
        for t in (61,74,78):
            self.assertLessEqual(uart.conditional_tx(case,t).keys(),pairs.keys())


if __name__=='__main__':
    main()
