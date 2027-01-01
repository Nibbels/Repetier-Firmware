"""Cross-check the V1 suffix bound with absolute deadlines."""
import unittest

from . import windows as w


def backwards(data, n, edges, gap, width, depth):
    # Last physical edge at zero. Walk the ring back from LF n at the head.
    lower = [-(edges - i) * gap + w.SPAN for i in range(1, edges)]
    initial = -(edges - 1) * gap
    releases = {}
    for a in range(n, max(n - width, 14), -1):
        if depth >= len(lower):
            continue_at = None
        else:
            store = initial if depth <= 0 else lower[depth]
            continue_at = store + 3 * w.FRAME
        releases[a + width] = continue_at
        depth -= len(f'ok {a}\r\n')
    result = {}
    for j in range(n + 1, min(n + width, max(data)) + 1):
        if releases.get(j, initial) is None:
            break
        # Expand all competing causes of delay at j separately.
        late = max(releases.get(i, initial) + sum(map(len, (data[k] for k in range(i, j + 1)))) * w.FRAME
                   for i in range(n + 1, j + 1))
        result[j] = -late
    return result


class Windows(unittest.TestCase):
    def setUp(self):
        self.data = w.profile()
        self.moves = w.geometry(self.data)

    def test_all_credits(self):
        for width in (5, 6):
            for n, (axis, edges) in self.moves.items():
                if axis == 'Z':
                    continue
                gap = w.GAP[axis]
                for depth in range(len(b'ok %d\r\n' % n), 64):
                    args = self.data, n, edges, gap, width, depth
                    self.assertEqual(w.bound(*args), backwards(*args))

    def test_running(self):
        a = w.check()['buffer']
        self.assertEqual((a['fullWindows'], a['peak']), (214, 95))
        self.assertEqual(a['X']['margin'], (984, 19, 24))
        self.assertEqual(a['Y']['margin'], (188, 21, 24))
        self.assertEqual(a['Y']['nextXY'], (6688, 108, 111))
        self.assertEqual((a['X']['lines'], a['Y']['lines']), (97, 97))
        self.assertEqual(a['X']['guaranteed'], 5)
        self.assertEqual(a['Y']['guaranteed'], 3)
        self.assertEqual(w.check()['sixSensitivity']['peak'], 114)

    def test_reaction_tie(self):
        for n, dest, allowance in ((57, 59, 40732), (108, 111, 6688), (21, 24, 188)):
            axis, edges = self.moves[n]
            for delta in (-1, 0, 1):
                row = w.bound(self.data, n, edges, w.GAP[axis], 5,
                              reaction=w.FRAME + allowance + delta)
                self.assertEqual(row[dest], -delta)

    def test_two_missing_premises(self):
        self.data[58] += bytes(60)
        with self.assertRaises(ValueError):
            w.credit_edges(self.data, 5)
        with self.assertRaises(ValueError):
            w.bound(self.data, 58, 79, 1482, 5, 64)

    def test_no_full_y_window_assumed(self):
        # The fourth later package can no longer be proved on this ledger.
        self.assertLess(w.bound(self.data, 21, self.moves[21][1], w.GAP['Y'], 5)[25], 0)
