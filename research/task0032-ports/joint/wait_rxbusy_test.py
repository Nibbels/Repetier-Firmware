import unittest
from unittest.mock import patch

from joint import wait_rxbusy as b


class Backlog(unittest.TestCase):
    def test_entire_calendar(self):
        data = b.check()
        for name in ('broad','regular','noPriorTimer','noHeaterNoPriorTimer'):
            rows = data[name]
            self.assertEqual(len(rows),5)
            self.assertTrue(all(not r['open'] for r in rows[2:]))
            self.assertLess(rows[-1]['cost'],640)
        self.assertEqual(len(data['regular'][0]['open']),30)

    def test_one_slot_one_charge(self):
        for m in range(7):
            prices = [b.OLD[m]]
            for h in range(m+1):
                for j in range(m-h+1):
                    for k in range(m-h-j+1):
                        prices.append(b.RET[h]+b.BED[j]+b.FRESH[k])
            self.assertEqual(b.response(m,b.BED,True,74,True),74+max(prices))
        with self.assertRaises(ValueError):
            b.response(7,b.BED,True,74,True)

    def test_two_clock_margin_is_conditional(self):
        self.assertEqual(b.solve(56,1,b.BED,False,74,True,True),(1278,1279))
        self.assertEqual(b.solve(56,1,b.BED,False,84,True,True),(1288,1279))
        self.assertEqual(b.solve(56,1,b.BED,False,74,True,False),(1314,1279))
        self.assertEqual(b.solve(57,1,b.BED,False,74,True,True),(1210,1279))
        self.assertEqual(b.solve(0,1,b.BED,True,74,True,True),(1278,1279))

    def test_fifth_byte_uses_stricter_target(self):
        self.assertEqual(b.solve(59,5)[1],639)
        self.assertEqual(b.solve(60,4)[1],1279)
        for k,n in ((0,6),(60,5),(-1,1),(3,0)):
            self.assertRaises(ValueError,b.solve,k,n)

    def test_prior_rx_lookback_covers_its_whole_duration(self):
        # Flag 80 clocks before the new byte can have arrived after RX
        # selection even if the remaining instruction tail costs only 49.
        with patch.object(b.poll,'calendar',return_value={'b':[dict(flag=560,cycles=286)],'o':[]}):
            self.assertEqual(b.solve(1,1,b.BED,False,49)[0],
                             286+33+b.response(1,b.BED,False,49,True))

    def test_selection_tie_charged(self):
        cost = b.response(0,b.BED,False,0,True)
        for d in (0,1):
            with patch.object(b.poll,'calendar',return_value={'b':[],'o':[dict(flag=cost+d,cycles=80)]}):
                self.assertEqual(b.solve(0,1,b.BED,False,0)[0],
                                 33+(cost if d else 80+b.response(1,b.BED,False,0,True)))
