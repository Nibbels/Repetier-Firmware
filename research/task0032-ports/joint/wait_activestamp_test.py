"""Recompute the aggregate interrupt bound and check its input limits."""
from unittest import TestCase

from joint import wait_activestamp as s


class ParserClock(TestCase):
    def test_capacity(self):
        # Even if the last TX goes empty after each publication, an
        # empty service needs its own enable from the initial state or a writer.
        for n in range(64):
            for k in range(7):
                self.assertLessEqual(n+k+1+k,76)
        # 5 cycles per word includes all paths in the final iteration.
        self.assertEqual(s.own_wait(),13030)
        self.assertGreaterEqual(s.own_wait(),101+6*(14+165*11+5+35))

    def test_prefix(self):
        for prices,clocks in ((s.block.MIXED,[125907,134263,335252]),
                              (s.block.WIDE,[302690,302863,774080])):
            for reader,clock in zip((18,109,131),clocks,strict=True):
                result = s.elapsed(reader,reader==131,prices)
                base = result['own']+result['tx']*84
                # Independently search for a sufficient interval at
                # each release boundary, instead of fixed point iteration.
                costs = [1570,*prices,82]
                periods = [3001,2470,4096,16384,640]
                due = 146+base+sum(k*c for k,c in zip([2,2,2,2,4],costs))
                for t,c in sorted((t,c) for p,c in zip(periods,costs)
                                  for t in range(p,clock+max(periods),p)):
                    if t>due:
                        break
                    due += c
                self.assertEqual(result['toHead'],clock)
                self.assertEqual(due,clock)

    def test_span(self):
        for prices,ms,span in ((s.block.MIXED,24,2841882),(s.block.WIDE,52,2403054)):
            row = s.elapsed(131,True,prices)
            self.assertEqual((row['ms'],row['span']),(ms,span))
            for gap in (span,span+1):
                ticks = row['toHead']+gap+1279+82
                k = 1+len(range(0,ticks+1,16384))
                self.assertEqual(k+(124+3*k)//125,200+(gap>span))
        self.assertRaises(ValueError,s.elapsed,109,True,s.block.MIXED)

    def test_operands(self):
        flash = bytearray(0x30000)
        for pc,hexdata in s.SPANS.items():
            flash[pc:pc+len(hexdata)//2] = bytes.fromhex(hexdata)
        s.match(flash)
        for pc in (0x1824,0xf6ea,0x8162,0x6dce,0x7a3e,0x2a088,0x2a0c8,0x29f16):
            flash[pc] ^= 1
            self.assertRaises(AssertionError,s.match,flash)
            flash[pc] ^= 1
