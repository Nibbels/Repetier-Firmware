"""Counterexamples to using a depth snapshot or a single guard as proof."""
from types import SimpleNamespace
import unittest
from . import planner as p


def checks(q, after=None):
    pcs = p.FIRST + (p.REJECT if after is None else p.SECOND+(p.CLEAR if after < 3 else p.ACCEPT))
    rows = []
    times = (1, 3, 7) if after is None else (1, 3, 101, 103, 106, 110) if after < 3 else (1, 3, 101, 103, 105)
    for i, pc in enumerate(pcs):
        level = q if i < 2 or after is None else after
        rows.append([times[i], 59, pc, level, level, 1411, 3171, 0])
    return rows


class TestPlanner(unittest.TestCase):
    def test_decisions(self):
        for before in range(3, 40):
            for after in range(before+1):
                expected = 'pair' if after >= 3 else 'second'
                self.assertEqual(p.decision(checks(before, after)), expected)
        for q in range(3):
            self.assertEqual(p.decision(checks(q)), 'first')
        self.assertEqual(p.decision(checks(4), True), 'warmup')

    def test_bad_evidence(self):
        for row, col, value in ((1, 0, 4), (0, 7, 1), (3, 4, 2), (4, 2, 0x17600),
                                (1, 1, 58), (4, 5, 0), (4, 0, 106)):
            case = checks(3, 3)
            case[row][col] = value
            with self.assertRaises(AssertionError):
                p.decision(case)
        with self.assertRaises(AssertionError):
            p.decision(checks(3))

    def test_published_after_protection(self):
        # The second guard may have succeeded before t=40. A later write
        # at t=50 is still ahead of the activation of slot 3.
        q = p.Queue(dict(commands=[1, 11, 21, 41],
                         depths=[[10, 1, 0x1707a, 8], [20, 2, 0x1707a, 9], [30, 3, 0x1707a, 10],
                                 [40, 2, 0x28484, 10], [50, 3, 0x1707a, 11],
                                 [60, 2, 0x28484, 11], [70, 1, 0x28484, 11], [80, 0, 0x28484, 11]],
                         retired=[[40, 2], [60, 2], [70, 1], [80, 0]]))
        self.assertEqual([q.protection(n) for n in range(8, 12)], [10, 20, 40, 60])
        self.assertEqual([q.depth(t) for t in (39, 40, 49, 50)], [3, 2, 2, 3])

    def test_junction_chronology(self):
        # Four numbered slots, N58 is a poll. Only move the interrupt
        # selecting N55 for retirement. Clock values here are artificial.
        for w, expected, delta in ((120, 'first', -5), (180, 'second', -45), (260, 'pair', 25)):
            calls = list(range(1, 49)) + [64, 80, 100, 128]
            depths = sorted([(56, 1, 0x1707a), (72, 2, 0x1707a), (88, 3, 0x1707a),
                             (w, 2, 0x28484), (270, 3, 0x1707a), (300, 2, 0x28484),
                             (1300, 1, 0x28484), (2300, 0, 0x28484)])
            q = p.Queue(dict(commands=calls, depths=[
                [t, depth, pc, p.bisect_right(calls, t)+7] for t, depth, pc in depths],
                retired=[[w, 2], [300, 2], [1300, 1, 5134, 194], [2300, 0, 5213, 194]]))
            trace = checks(2) if w == 120 else checks(3, 2 if w == 180 else 3)
            for row in trace:
                row[0] += 129
            rows = {str(v): [] for v in (17, 21, 22, 23, 25, 26)}
            rows['17'] = [[w-5, w-5, w+5]]
            x = [*range(310, 1110, 10), *range(1310, 2100, 10)]
            d = dict(guards=trace, packets=[None]*44 + [[59, 101, 105]],
                     reads=[[105, 106, 0]], acks=[None]*44 + [[59, 125]], rows=rows,
                     pulses=[[t, 0, True, True] for t in x])
            r = p.junction(d, q, {59: 110}, {59: 280}, 57, 59)
            self.assertEqual((r['result'], r['ownDelta']), (expected, delta))
            self.assertEqual((r['visible'], r['depthAtPublish'], r['gap']), (270, 3, 210))
            # The ACK is already complete at dispatch in all three cases.
            self.assertLess(r['ackEnd'], r['dispatch'])
            d['pulses'].pop()
            with self.assertRaises(AssertionError):
                p.junction(d, q, {59: 110}, {59: 280}, 57, 59)

    def test_layer_boundaries(self):
        # Three pending slots, one synthetic Y repeat, one retirement
        # after each ordinary publication. No Z junction may be counted.
        frames = p.profile()
        calls = [1000*n for n in range(8, 233)]
        packets = [[n, 1000*n-200, 1000*n-100] for n in frames]
        acks = [[n, 1000*n+25] for n in frames]
        gone = {n: 1000*n+250 for n in frames}
        guards, depths, retired = [], [], []
        level = 0
        for n in p.geometry(frames):
            t = 1000*n
            trace = checks(level, level if level >= 3 else None)
            for row in trace:
                row[0] += t
                row[1] = n
            guards.extend(trace)
            if n == 35:
                continue
            level += 1
            depths.append([t+200, level, 0x1707a, n])
            if level > 3:
                level -= 1
                depths.append([t+300, level, 0x28484, n])
                retired.append([t+300, level])
        for k in (2, 1, 0):
            t = 232900-100*k
            depths.append([t, k, 0x28484, 232])
            retired.append([t, k])
        timer = [[t-21, t-20, t+10] for t, _ in retired]
        q = p.Queue(dict(commands=calls, depths=depths, retired=retired))
        d = dict(guards=guards, packets=packets, acks=acks, rows={'17':timer})
        result = p.contour(d, q, gone, frames)
        self.assertEqual((result['pairs'], result['missed'], result['repeats']), (176, [], [35]))
        self.assertEqual(result['closestToTimer']['second'], (179, 19))
        d['guards'][0][3] += 1
        with self.assertRaises(AssertionError):
            p.contour(d, q, gone, frames)

    def test_observed_ring(self):
        # Start near the wrap. Exclude only the windows crossing the hold.
        frames = p.profile()
        tx = '_'*61
        events, pulses = [], []
        for n in frames:
            head = len(tx)%64
            tx += f'ok {n}\r\n'
            events.append([n, 0, 0x66a, len(tx)%64, head, head])
        for axis, count in p.geometry(frames).values():
            if axis in p.GAP:
                for _ in range(count):
                    pulses.append([1_000_000+1600*len(pulses), int(axis == 'Y'), 1, 1])
        d = dict(states=[None]*4+[dict(at=0, tx=61)], tx=tx, txevents=events, pulses=pulses,
                 commands=[500+n for n in range(225)], acks=[[n, n+1] for n in frames],
                 packets=[[n, 0, 10**9 if n in (59, 60, 61) else n] for n in frames])
        r = p.compare_anchors(d, frames)
        self.assertEqual((r['compared'], r['at55'], r['peakAck']), (173, 7, (8,232)))
        events[-1][4] += 1
        with self.assertRaises(AssertionError):
            p.head_depths(d)

    def test_two_cutoffs(self):
        q = SimpleNamespace(protection=lambda n: 2000, depth=lambda t: 3 if t < 2000 else 2,
            add={56: [(120, 3)], 57: [(130,4)]},
            releases=[[0]*7+[1], [0]*8, [2000,2,5054,194,563,0,0,0,0,563], [0]*9+[717]])
        path = [[900, 0, 1, 1]]+[[t, 1, 0, 1] for t in range(1000, 1610, 10)]+[[1950,1,0,1]]
        books = [[t,0x2d454] for t in [*range(500,653), *range(1000,1500,100)]]
        d = dict(rows={'17': [[1899,1900,2010]]}, pulses=path, book=books,
                 packets=[[57,50,100]]*43, received=[[100,42]])
        self.assertIsNone(p.thresholds(d, q, {57: 140}, 1360))
        r = p.thresholds(d, q, {57: 140}, 1361)
        self.assertEqual((r['fixedReleaseFrom'], r['sameDecisionFrom']), (1361,1261))
        books[-1][0] = 1920
        with self.assertRaises(AssertionError):
            p.thresholds(d, q, {57: 140}, 1361)

    def test_pressure(self):
        q = SimpleNamespace(stamps=[0,180], levels=[40,39], depth=lambda t: 40,
                            calls=[0]*7+[98,100])
        d = dict(storage=[(t,0x626) for t in range(3980)] +
                         [(t+300,0x627) for t in range(3980)],
                 guards=[(200,n,p.FIRST[0]) for n in p.geometry(p.profile())],
                 packets=[(n,1000,2000) for n in range(15,23)],
                 acks=[(15,90),(16,110),(17,260)])
        r = p.pressure(d, q, {17:230}, {16:220})
        self.assertEqual((r['peakArrivals'],r['peakHeld'],r['ackBeforeFree']), (80,181,1))
        d['storage'][3980] = (150,0x627)
        with self.assertRaises(AssertionError):
            p.pressure(d, q, {17:230}, {16:220})

    def test_strict_wire_boundary(self):
        at = p.no_join(100000)
        self.assertEqual(at+640, 100001)
        self.assertEqual(at-1+640, 100000)


if __name__ == '__main__':
    unittest.main()
