from unittest import TestCase

from joint import wait_rxgrant as grant


class Grant(TestCase):
    def setUp(self):
        # Minimal activation with both zero callers and a gated third caller.
        self.duty = grant.duty.DUTY
        self.pid = grant.duty.PID
        self.roots = {grant.TICK}
        self.calls = {p:self.duty for p in grant.ZERO|{self.pid}}
        self.rev = {self.duty:set(self.calls)}
        self.edges = {
            grant.TICK:{0x70dc,0x70e4},0x70dc:{self.pid},0x70e4:set(grant.ZERO),
            self.duty:{grant.TEST},grant.TEST:{0xe408,0xe40a},
            0xe408:{grant.front.HEAT},grant.front.HEAT:set(),
            0xe40a:{0xe40c},0xe40c:{0xe40e},0xe40e:{0xdc1e,0xe414},
            0xdc1e:set(),0xe414:set(),self.pid:set(),0x2b04c:set(),0x2b28c:set(),
        }

    def check(self):
        return grant.restrict(({},self.edges,self.rev,self.calls),self.roots,set())

    def test_only_zero_revoke(self):
        raw,safe = self.check()
        self.assertEqual(raw-safe,{0xe408,grant.front.HEAT})
        self.assertIn(0xe40c,safe)
        self.assertNotIn(self.pid,raw)

    def test_running_manager(self):
        self.roots.add(self.pid)
        self.assertRaises(AssertionError,self.check)

    def test_extra_caller_in_continuation(self):
        self.edges[0x2b04c].add(0x393e8)
        self.edges[0x393e8] = set()
        self.calls[0x393e8] = self.duty
        self.rev[self.duty].add(0x393e8)
        self.assertRaises(AssertionError,self.check)

    def test_direct_entry_from_revoke(self):
        self.edges[0xdc1e].add(grant.front.HEAT)
        self.assertRaises(AssertionError,self.check)

    def test_unreviewed_branch(self):
        self.edges[grant.TICK].add(grant.front.HEAT)
        self.assertRaises(AssertionError,self.check)
