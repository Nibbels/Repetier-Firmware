"""Cross-check terminal deadlines with independent phase and service searches."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activewire as w
from joint.wait_settings_test import brute


class ActiveWire(TestCase):
    def test_all_rows(self):
        rows = w.envelopes()
        self.assertEqual(len(rows),36)
        for key,row in rows.items():
            settings = key.startswith('settings/')
            m = row['foreground']
            delta = row['earlyThird']-1280
            self.assertEqual(row['lateThird'],max(1280,m+34))
            timer = m+(85 if settings else 84) if row['gridBeforeSecond'] else m+1
            self.assertEqual(row['lateTimer'],timer)
            delay = row['lateThird']-1280
            self.assertGreaterEqual(delta,row['lateThird']-1280)
            if settings:
                bad,_ = brute(m,1179,delta)
                below,_ = brute(m,1179,delta-1)
                self.assertFalse(brute(m,timer,delay)[0])
                self.assertTrue(brute(m,timer-1,delay)[0])
            else:
                slots = tuple(m+k for k in (0,1,2,7,9,11,12,17))
                bad,_ = w.term.prefixes(slots,1179,delta)
                below,_ = w.term.prefixes(slots,1179,delta-1)
                self.assertFalse(w.term.prefixes(slots,timer,delay)[0])
                self.assertTrue(w.term.prefixes(slots,timer-1,delay)[0])
            self.assertFalse(bad,key)
            self.assertTrue(below,key)

    def test_both_sides(self):
        for m,third in ((1303,1676),(1304,1677),(1380,1753),(1287,1471)):
            data = w.direct(w.cut.CLI,m)
            raw = tuple(m+k for k in (0,1,2,7,9,11,12,17))
            self.assertEqual(data['earlyThird'],third)
            edge = 1288 if m==1287 else m+84
            for floor,start in ((1179,third),(edge-1,third),(edge,m+34)):
                mask,_ = w.term.orders(raw,floor,start-1280)
                self.assertFalse(mask)
                self.assertTrue(w.term.prefixes(raw,floor,start-1281)[0])
        self.assertEqual(w.direct(w.cut.SET,1297)['earlyThird'],1746)

    def test_tail_of_tx(self):
        for tx in (74,84):
            for price,slack in ((712,33),(718,27),(719,26),(795,-50)):
                for phase in range(tx+1):
                    self.assertEqual(tx-phase<=slack,tx+501+price+33<phase+1280)
        self.assertEqual(w.term.cut.LOSS,{1:756,2:754,3:730})
        for price,limit in zip((756,754,730),(7,9,33)):
            self.assertEqual(483+price+33+limit,1279)

    def test_controls(self):
        for pc,m in ((w.cut.IN,1300),(w.cut.CLI,1381),(w.cut.SET,1298),
                     (w.cut.SET,1149),(w.cut.CLI,1300.0)):
            self.assertRaises(ValueError,w.direct,pc,m)
        with patch.object(w.term,'TICKS',151):
            self.assertRaises(AssertionError,w.direct,w.cut.CLI,1380)
