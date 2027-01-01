"""Timer0 counter, transfer and strict deadline boundaries."""
from itertools import product
from unittest import TestCase

from parallel.d import first_e_arm as arm


class Start(TestCase):
    def test_flag_grid(self):
        for old, rest in product(range(256), (0, 36, 40)):
            # Start at a counter value near wrap. Count forward until
            # the first tick *after* equality for every divider phase.
            c = 255
            ocr = (c+old) % 256
            if (ocr-c) % 256 > 1:
                ocr = (c+(rest+1 if rest else 2)) % 256
            ticks = 0
            while c != ocr:
                c = (c+1) % 256
                ticks += 1
            phases = [1+i+ticks*64 for i in range(1, 65)]
            self.assertEqual((min(phases), max(phases)), arm.flag_bounds(old, rest))
        for args in ((256, 0), (-1, 0), (1, 2)):
            with self.assertRaises(ValueError):
                arm.flag_bounds(*args)

    def test_early_trigger(self):
        for clocks in (352, 363, 235):
            self.assertGreater(clocks-3, arm.flag_bounds(2)[1])
            self.assertLess(clocks, arm.flag_bounds(2, 36)[0])
        self.assertEqual(arm.fresh(458, 537)['nextA']['pulse'], 1195)
        self.assertEqual(arm.fresh(456, 537)['nextA']['pulse'], 1193)
        with self.assertRaises(ValueError):
            arm.fresh(455, 537)

    def test_clock_witness(self):
        for grant in (392, 516, 537):
            row = arm.fresh(458, grant)
            for c in range(row['tcnt1']+1):
                # Before TX every nested instruction counts against C.
                age = c+4-458
                for spacing in (2544, 2744):
                    self.assertGreater(spacing-age, row['lastSelection'])
                self.assertGreater(3000-c-4, row['lastSelection'])
            self.assertGreater(6002-row['basePlusCount']-4, row['lastSelection'])
        full = arm.fresh(458, 537)
        self.assertEqual(3000-(full['tcnt1']+1)-4, full['lastSelection'])
        self.assertEqual(6002-(full['basePlusCount']+1)-4, full['lastSelection'])

    def test_prefix_order(self):
        for grant, tx, a in product((392, 516, 537), (61, 74, 78, 84), (0, 145, 231)):
            row = arm.active(a, grant, tx)
            n = 2 if row['lastReturn'] < 1280 else 3
            results = []
            for slot in range(n+1):
                t = tx+487+grant
                reads = []
                for i in range(n):
                    if i == slot and a:
                        t += a+2
                    reads.append(t+33)
                    t += 82
                    if i+1 < n:
                        t += 2
                results.append((reads[0], t-82, t))
            self.assertEqual(max(results), (row['firstRead'], row['lastSelection'], row['lastReturn']))
            self.assertGreater(row['timer1'], row['lastSelection'])
            self.assertLess(row['lastSelection'], 1532)
            self.assertLess(row['lastReturn'], n*640)
        self.assertEqual(arm.active(231, 516)['strictFrom'], 74)
        self.assertEqual(arm.active(231, 392)['strictFrom'], 1)

    def test_remaining(self):
        links = {'earliestA': {'base': 458, 'extra': 527, 'lead': 529},
                 'earliestProbe': {'base': 449, 'extra': 518, 'lead': 520}}
        for g in (392, 516, 537):
            last = arm.active(0, g)['lastSelection']
            limits = arm.cold(links, g)
            for rest in (36, 40):
                c = limits[str(rest)]['tcnt1']
                for old in range(256):
                    if old < 2:
                        self.assertLess(arm.flag_bounds(old, rest)[1], 235)
                        earliest = 458+2470
                    else:
                        earliest = 449+arm.flag_bounds(old, rest)[0]
                    self.assertGreater(earliest-c-4, last)
        self.assertEqual(arm.cold(links, 537)['36']['tcnt1'], 1622)
        self.assertEqual(arm.cold(links, 537)['40']['tcnt1'], 1731)
        self.assertEqual(449+arm.flag_bounds(2, 36)[0]-1623-4, 1192)

    def test_idle_to_first_booking(self):
        from math import isqrt
        for a, end in ((228570, 30949), (914280, 7280), (1580641, 1619), (1907104, 5)):
            denom = min(31250, isqrt(2*a))
            period = (32000000+denom-1)//denom
            self.assertEqual(period-4-end-1, 16384)
            for delta in range(256):
                for divider in range(1, 65):
                    self.assertLess(end + delta*64 + divider, period-4)
            self.assertEqual(end+1 + 255*64 + 64, period-4)
        self.assertLessEqual((32000000+1952)//1953, 16384+4)

    def test_early_z_timer(self):
        # After the old RETI, allow one regular Timer1 before any RX.
        for timing in ((204, 205, 206),):
            starts = []
            for when in (0, 1, 2, 3):
                starts.append([84+501+392+82*k +
                               (2*k if k < when else 2*when+timing[k-when])
                               for k in range(3)])
            limits = [max(col) for col in zip(*starts)]
            self.assertEqual(limits, [1181, 1265, 1349])
            self.assertLess(limits[0]+33, 1280)
            self.assertLess(limits[-1], 1532)
            self.assertLess(limits[-1]+82, 1920)
            self.assertEqual(458+2544-1648-4, limits[-1]+1)
            self.assertEqual(458+2470-1574-4, limits[-1]+1)
            self.assertEqual(449+arm.flag_bounds(2, 36)[0]-1465-4, limits[-1]+1)
