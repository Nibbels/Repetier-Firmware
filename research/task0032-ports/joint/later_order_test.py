"""Check both sides of the backward bound for repeated TX."""
import unittest
from joint import later_order as order


def example(top=2217,own=693,tail=626,slots=7):
    site = dict(earliestA={'offeredWithA':424,order.PROFILE:1641})
    if own:
        site['own'] = own
    return site,dict(maxElapsed=top,iterations=[[top,slots,tail]])


class Order(unittest.TestCase):
    def test_bounds(self):
        self.assertEqual(order.gap(84,*example()),1184)
        self.assertEqual(order.gap(84,*example(own=None,tail=4)),1620)
        self.assertEqual(order.gap(84,*example(own=None,tail=4000)),424)
        self.assertEqual(order.gap(84,*example(own=1)),1641)
        with self.assertRaises(AssertionError):
            order.gap(84,*example(top=4032))
        with self.assertRaises(AssertionError):
            order.gap(84,*example(slots=4))

    def test_rx_boundary(self):
        self.assertEqual(order.gap(84,*example(top=1836)),1266)
        self.assertEqual(order.gap(84,*example(top=1837)),1184)
        self.assertEqual(order.gap(74,*example(top=1846)),1266)
        self.assertEqual(order.gap(74,*example(top=1847)),1184)

    def test_last_service(self):
        # Last A either finishes before the lookback at 681 or later.
        # Enumerate both possibilities including equality and shorter B.
        for b in (232,233,400,850):
            for start in range(75+b,970):
                end = start+121
                for tail in (1,4,50,601):
                    last = max(end,681)+tail+87+3*82+111
                    bound = order.gap(84,*example(own=None,tail=tail))
                    self.assertLessEqual(bound,2321-(last-end))
        self.assertEqual(order.gap(84,*example(own=None,tail=4)),
                         2321-(681+4+87+3*82+111-(75+232+121)))


if __name__=='__main__':
    unittest.main()
