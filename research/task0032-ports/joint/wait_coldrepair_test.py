"""Small counterchecks for the reset model. No application archive needed."""
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from joint import wait_coldmesh as mesh
from joint import wait_coldrepair as repair


class ColdRepair(TestCase):
    def test_restore_observers(self):
        img = SimpleNamespace(code={0x35aa2: (4, 'sts', ('0x00C1', 'r1'))})
        functions = (repair.serial.Serial.__init__, repair.panel.Panel.__init__,
                     repair.panel.Panel.boundary)
        old = [f.__code__ for f in functions]
        original = repair.serial.candidate_boundary
        with patch.object(repair.pair, 'observer', return_value=object()):
            for fail in (False, True):
                try:
                    with repair.observers(img):
                        self.assertTrue(all(c is not f.__code__ for f, c in zip(functions, old)))
                        if fail:
                            raise ValueError('test')
                except ValueError:
                    self.assertTrue(fail)
                self.assertTrue(all(c is f.__code__ for f, c in zip(functions, old)))
                self.assertIs(repair.serial.candidate_boundary, original)

    def test_external_write(self):
        def stage(address, data=(0, 0), started=False):
            return SimpleNamespace(
                started=started, frame=[0xa0, address >> 8, address & 255, *data],
                external=mesh.fixture(), ee=bytes(4096), frames=[], writes=[], snapshots=[])
        probe = stage(0x7600)
        self.assertEqual(mesh.Mesh.transfer(probe, 16), 4)
        self.assertEqual(probe.writes, [0x7600])
        self.assertEqual(probe.snapshots[0][1][0x7600:0x7602], bytes(2))
        old = stage(0x4000)
        old.external[0x4000] = 9
        for bad in (stage(0x7c00), stage(0x4001), stage(0x4000, (0, 1)),
                    stage(0x4000, started=True), old):
            self.assertRaises(AssertionError, mesh.Mesh.transfer, bad, 16)

    def test_revisit(self):
        # A first repair with a shared intermediate state and a cycle back
        # through two more states. One call for every distinct 4096-byte bank.
        def bank(i):
            return bytes(0x80e) + bytes([i]) + bytes(4096-0x80f)
        banks = [bank(i) for i in range(22)]
        calls = []

        def trial(b):
            self.assertNotIn(b, calls)
            calls.append(b)
            if b in banks:
                return [bank(22), banks[0]], 1
            if b == bank(22):
                return [bank(23), banks[0]], 1
            return [bank(22)], 1

        with patch.object(repair.cuts, 'expected', return_value=(1, 2, banks[0])), \
                patch.object(repair, 'recover', trial), redirect_stdout(StringIO()):
            self.assertEqual(repair.closure(banks, map), [(20, 20, 40), (1, 1, 2), (1, 1, 1)])
            calls.clear()
            with patch.object(repair, 'recover', lambda b: ([bank(22), banks[21]], 1)), \
                    patch.object(repair.cuts, 'expected', return_value=(1, 2, banks[21])):
                self.assertRaises(AssertionError, repair.closure, banks, map)
