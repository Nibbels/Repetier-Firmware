"""X44 #2995. Prefix integrity and complete aggregate range."""
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from joint import wait_rxsample as sample


class Sample(unittest.TestCase):
    def test_exact_domain(self):
        low,high = sample.limits(bytes((0,23,157,9)))
        self.assertEqual((low,high),(23*107,23*107+9*1023))
        self.assertEqual(high-low+1,9208)
        self.assertEqual({s>>3 for s in range(low,high+1)},set(range(307,1459)))
        self.assertTrue(all(0<raw<4092 for raw in (low>>3,high>>3)))

    def test_other_prefix(self):
        for raw in ((1,23,157,9),(0,22,157,9),(0,23,156,9),(0,23,157,8),(0,23,157)):
            self.assertRaises(ValueError,sample.limits,bytes(raw))
        for n in (8703,8704,8705):
            self.assertRaises(ValueError,sample.snapshot,bytes(n))

    def test_capture_is_read_only(self):
        # Exercise the observer without another startup simulation.
        memory = bytes(8704)
        digest = sample.sha256(memory).hexdigest()
        def simulation():
            self.assertEqual(sample.z.sha256(memory).hexdigest(),digest)
            return sample.z.SEED
        with patch.object(sample.z,'replay',simulation),patch.object(
                sample,'snapshot',return_value={'cut':-12}) as read:
            self.assertEqual(sample.replay(),{'cut':-12})
            read.assert_called_once_with(memory)
        self.assertIs(sample.z.sha256,sample.sha256)

    def test_publication_requires_a_visible_guard(self):
        mem = bytearray(8704)
        mem[0x4cc:0x4d0] = sample.CUT
        digest = sample.sha256(mem).hexdigest()
        stub = SimpleNamespace(SEED=[None,{'state':digest}],CUT=sample.z.CUT,start=lambda _:40153)
        with patch.object(sample,'z',stub):
            self.assertEqual(sample.snapshot(mem)['sums'],[2461,11668])
            mem[0x4d0] ^= 1
            self.assertRaises(ValueError,sample.snapshot,mem)


if __name__=='__main__':
    unittest.main()
