"""Reconstruct prior flag slots and exercise every T/RX position independently."""
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activegrid as grid


def sequence(pc,m,t,d3):
    ks = pc==0x1168a
    prices = (2,2,2) if ks else (1,1,5)
    worst = 0
    for priority in range(4):
        now,n = m,0
        for slot in range(4):
            if now>=1904:
                return None
            if slot==priority:
                if now<t:
                    break
                now += 227 if ks else 149
            else:
                if now+33>=d3+n*640:
                    return None
                now += 82
                n += 1
                worst = max(worst,now)
                if now<(n*640 if n==1 else d3+(n-2)*640):
                    break
            if slot<3:
                now += prices[slot]
    return worst


class Grid(TestCase):
    def test_calendar(self):
        # Build forward from the last flag time, independent of COMMON.
        slots = set()
        for age in range(2129):  # also allow the flag at selection
            b = 4096-age
            for i in range(4):
                o = (b-64+i*4096-1)%16384+1
                if b>=1532 and o>=1532:
                    slots.add(o-1)
        self.assertEqual(sum(1<<p for p in slots),grid.previous())
        self.assertEqual(min(slots)+1,1904)

    def test_orders(self):
        data = grid.check()
        for key,row in data['rows'].items():
            m = row['first']
            pc = 0x1168a if key.startswith('settings/') else 0x27812
            for floor,third in ((1179,row['earlyThird']),(row['lateTimer'],row['lateThird'])):
                end = sequence(pc,m,floor,third)
                self.assertIsNotNone(end,key)
                self.assertLessEqual(end,row['end'])
                if third>1280:
                    self.assertIsNone(sequence(pc,m,floor,third-1))
            self.assertIsNone(sequence(pc,m,m,row['lateThird']))

    def test_edges(self):
        for pc,top in ((0x1168a,1297),(0x27812,1380)):
            for m in range(1150,top+1):
                row = grid.bounds(pc,m)
                self.assertIsNotNone(sequence(pc,m,1179,row['earlyThird']))
                self.assertIsNotNone(sequence(pc,m,row['lateTimer'],row['lateThird']))
            for bad in (1149,top+1,True):
                self.assertRaises(ValueError,grid.bounds,pc,bad)
        self.assertRaises(ValueError,grid.bounds,0x27810,1200)
        with patch.object(grid,'QUIET',1782):
            self.assertRaises(AssertionError,grid.bounds,0x27812,1380)
