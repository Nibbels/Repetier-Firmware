"""X44 #2995, guard bypasses and interval arithmetic."""
from itertools import product
from unittest import TestCase

from joint import wait_activepoll as p


class ActivePoll(TestCase):
    def test_multiple_entries(self):
        r = {0:{1,2},1:{3,4},2:{4},3:{5},4:{5},5:set()}
        self.assertEqual(p.before(r,0,{3,4}),{0,1,2,3,4})
        for guard in (3,4):
            self.assertRaises(AssertionError,p.before,r,0,{guard})
        self.assertRaises(AssertionError,p.before,r|{1:{3,4,5}},0,{3,4})

    def test_empty_shortcut(self):
        # The healthy path must either sample or explicitly reset.
        g = {p.POLL:{0xf25c},0xf25c:{0xf260,0xf280},0xf260:{0xf268},
             0xf268:{0xf26a,0xf280},0xf26a:{p.SAMPLE,p.RESET},0xf280:set(),
             p.SAMPLE:{0xf280},p.RESET:{0xf280},p.direct.HEAD:{p.POLL},
             p.CHECK:{0x70ec},0x70ec:set()}
        r = {p.POLL:{0x70ec,0x103e0,0x10494,0x104fc},0xd3c2:{0xf270}}
        def service(edges):
            p.service((None,edges,r,{0x70ec:p.POLL}))
        service(g)
        for bypass in ({p.SAMPLE},{p.RESET},{p.SAMPLE,p.RESET,0xf280}):
            self.assertRaises(AssertionError,service,g|{0xf26a:bypass})
        self.assertRaises(AssertionError,service,g|{p.direct.HEAD:{p.SAMPLE}})
        self.assertRaises(AssertionError,service,g|{p.RESET:{p.RENEW},p.RENEW:set()})

    def test_intervals(self):
        for k in range(5):
            # Prefix and suffix may each be as long as a full period.
            times = [sum(parts) for parts in product(range(4),repeat=k+2)]
            self.assertEqual(max(times),p.intervals(k)*3)
            self.assertGreater(max(times),(p.intervals(k)-1)*3)
        for value in (False,-1,1.0,None):
            self.assertRaises(ValueError,p.intervals,value)
