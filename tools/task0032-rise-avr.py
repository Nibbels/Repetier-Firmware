"""Measure rising supply estimates and E direction on a native RF1000 image.

Arguments: ROOT NATIVE_ZIP ZIP_SHA256 TESTED_COMMIT POLICY [CASE ...] [--advance 0|20] [--overlap].
Replay complete, verified Binary V2 frames at RX, with the time from the
previous publication to the next offer bounded below by the host interval.
With --overlap, measure the interval from the preceding actual frame offer
instead. The next frame is ready at that deadline or as soon as the foreground
is free thereafter. No frame backlog is carried into a later interval.
Image policies are raw, adaptive (method 3), and full (3/16 after 8 intervals at depth 32 or higher).
Projection modes overwrite the rate after dispatch at zero additional cycles.
simulate3 and simulateFull apply alternatives to a raw image. simulateRaw
removes the limit on a full image. These idealized projections retain the
executed image's instructions, memory layout and cycle costs.
Each rising record in the output lists the current line, actual depth at
recordSupply, previous rate, raw sample, ordinary updated rate, adaptive
alternative, complete-window alternative and observed rate in primary steps/s,
then the number of intervals in the sample. zeroAtX uses one-based X pulses.
maxGapRunning excludes both protected initial exits, starting between the
first two X pulses of N3. Zero rates are targets, not mechanical stops.
For intermediate zero targets, stops lists the following G1, its actual
offer and publication times, queue snapshots and the following X period.
A busy foreground can delay the offer. No catch-up, wire, RX interrupt, real
TX drain, heat, UI or DMS load. No hardware or general timing qualification.
"""
import argparse
from bisect import bisect_left
from hashlib import sha256
import json
from pathlib import Path
import runpy
import struct
import sys
from unittest.mock import patch

HZ, XY, FEED = 16_000_000, 152.38, 6000
# Indices of raw, adaptive and full rates in each observation before line tagging.
PROJECTIONS = {'simulateRaw': 3, 'simulate3': 4, 'simulateFull': 5}
CASES = {
    # Initial interval, subsequent interval, pause, earlier pause offset, us.
    'alternating': (8000, 2500, 150000, 1),
    'blocks': (4000, 2500, 150000, 31),
    'constant': (8000, 2500, 150000, 0),
    'steady': (4000, 1300, 0, 0),
    'transition': (4000, 1300, 0, 0),
    'short': (8000, 1300, 150000, 0),
    'fast': (9000, 900, 0, 17),
    'late': (9000, 2200, 120000, 28),
    'recovery': (10000, 1150, 120000, 13),
    'burst': (10000, 950, 150000, 25),
    'gap': (8000, 1400, 90000, 6),
    'restart': (10000, 1950, 120000, 21),
}


def schedule(case):
    initial, interval, pause, offset = CASES[case]
    pitch = {'short': .0625, 'fast': .08, 'late': .05, 'recovery': .08,
             'burst': .05, 'gap': .05, 'restart': .08}.get(case)
    path = 10
    for i in range(256):
        if pitch:
            path = 10 + i * pitch
        elif i and case == 'transition':
            path += .05 if i < 50 else .20
        elif i and case == 'alternating':
            path += .05 if i % 2 else .20
        elif i and case == 'blocks':
            path += .05 if ((i - 1) // 32) % 2 else .20
        else:
            path = 10 + i * .11 if i else 10
        us = initial if i <= 16 else interval
        if i > 16 and (i + offset) % 64 == 0:
            us += pause
        yield us * 16 if i else 0, 10 + path, path * 17.5 / 256


def witness(base):
    class CPU(base):
        low_fill_steps = range(2, 65)

        def finish_prepare(self):
            # The existing observer uses steps/mm * 60 mm/s in both
            # feed checks. Change only that factor for F6000. The stored
            # calibration and every AVR instruction remain unchanged.
            self.primary_scale = XY * (FEED / 3600)
            try:
                super().finish_prepare()
            finally:
                self.primary_scale = XY
            self.reads = []

        def read(self, addr):
            if (self.collecting and self.estimate is not None and
                    'pair' in self.windows and self.publication is None and
                    addr in (self.count_address, self.clock_ms)):
                if not self.reads:
                    # In this LTO image recordSupply is inline in prepareQueueMove.
                    # Its first load of count_ is after the pair planner and
                    # before reading the clock. Bind it to the actual LDS.
                    pc = self.timer.instruction
                    size, op, args, _ = self.img.code[pc]
                    assert addr == self.count_address and (size, op) == (4, 'lds')
                    assert int(args[1], 0) == addr and pc + 4 == self.pc
                    assert getattr(self, 'count_pc', pc) == pc
                    self.count_pc = pc
                self.reads.append((addr, self.get(addr)))
            return super().read(addr)
    return CPU


def state(c):
    tick, rate, steps, axis, count = struct.unpack_from('<IHHBB', c.mem, c.supply)
    assert count <= 8 and steps <= 192 and rate <= 31250 and not axis
    return tick, rate, steps, count


def observe(c, old, policy):
    tick, rate, steps, count = old
    now, actual, remainder, after = state(c)
    assert c.estimate['rate'] == rate
    if not (count and rate and after == 1 and now != tick):
        return
    # The first queue count load after pair planning precedes the
    # recordSupply clock read. No timer changes can be attributed to this
    # snapshot because the estimator is a foreground-only object.
    idx = next(i for i, (a, v) in enumerate(c.reads) if a == c.clock_ms)
    assert idx == 1 and c.reads[0][0] == c.count_address, c.reads
    depth = c.reads[0][1]
    assert c.reads[idx][1] == now % 256
    n = steps + c.estimate['steps']
    assert not remainder and (count == 8 or n > 192) and 4 <= now - tick <= 1000
    sample = min(31250, n * 1000 // (now - tick))
    if sample <= rate:
        return
    change = (sample - rate) // 8
    raw = rate + change
    capped = raw
    if depth >= 32:
        ceiling = max(1, rate // (4 if sample >= rate * 2 else 16))
        capped = rate + min(change, ceiling)
    # Compute independently of the AVR shift sequence.
    full = min(raw, rate + max(1, 3 * rate // 16)) if depth >= 32 and count == 8 else raw
    assert actual == dict(raw=raw, adaptive=capped, full=full, simulate3=raw,
                          simulateFull=raw, simulateRaw=full)[policy], (
        policy, depth, rate, sample, raw, capped, full, actual)
    return [depth, rate, sample, raw, capped, full, actual, count]


def measurements(edges, ends):
    speed = []
    for i in range(64, 185):
        a, b = ends[i - 1], ends[i + 7] - 1
        speed.append(HZ * (b - a) / (XY * (edges[b] - edges[a])))
    def jump(k):
        return max(abs(a - b) for a, b in zip(speed, speed[k:]))
    gaps = [b - a for a, b in zip(edges, edges[1:])]
    assert min(gaps) > 0
    return dict(maxGap=max(gaps), maxGapAfterLead=max(gaps[ends[0] - 1:]),
                maxGapRunning=max(gaps[ends[1]:]),
                firstGaps=[gaps[x-1] for x in ends[:2]],
                maxGapInner=max(gaps[ends[63]:ends[191] - 1]),
                maxDelta1=jump(1), maxDelta8=jump(8))


def replay(timed, img, ledger, case, policy, advance=20, overlap=False):
    ad, pl = timed['admission'], timed['pl']
    c, _ = ad['warm'](img, advance, witness(timed['AdmissionCPU']))
    # Match the 10 mm XY origin of the host controls.
    for i in range(2):
        c.symput('Printer::xyMotion', 1524, 4, i*4)
        c.symput('Printer::xyMotion', 1524, 4, i*4 + 8)
        c.symput('Printer::cartesianPlanner', 1524, 4, i*4)
        ad['fput'](c, 'Printer::moveTarget', 10., i)
    assert c.symget('Printer::extrusionOutput', 4, 5) == 40
    timer = ledger['observe'](timed['MotionTimer'])(c)
    g1 = timed['G1Input'](img)
    encoder = timed['encode_binary_v2_g1']
    frames = sha256()

    def frame(line, fields):
        assert fields['f'] == 3600
        data = encoder(line, dict(fields, f=FEED))
        frames.update(data)
        return data

    offered = []
    offer = 0
    prior = xsum = esum = foreground = waiting = 0
    moves, ends, rises, admissions = [], [], [], []
    for line, (interval, x, e) in enumerate(schedule(case), 1):
        due = (offer if overlap else prior) + interval
        if c.cy < due:
            timer.advance_to(due)
        offer = c.cy
        assert offer >= due and offer >= prior
        offered.append((offer, timer.depth))
        old = state(c)
        with patch.dict(g1.decode.__globals__, encode_binary_v2_g1=frame):
            start, parsed, _ = g1.decode(c, line, x, e, True)
        ready = c.cy
        while timer.depth == pl.QUEUE_CAPACITY:
            assert c.cy - ready < HZ
            timer.advance_to(c.cy + 512)
        waiting += c.cy - ready
        c.run(g1.execute, limit=1_000_000)
        g1.pop(c)
        c.recording = False
        phases, _ = c.costs(start, parsed, timer.foreground_cycle)
        foreground += sum(phases.values())
        assert due < c.publication < c.cy
        prior = c.publication
        dx = c.estimate['steps']
        de = c.get(c.prepared_slot + pl.PRINT_LINE[1]['delta'] + 12, 4)
        moves.append((dx, de))
        esum += de
        xsum += dx
        assert abs(esum - 256 * e) <= .501
        assert abs(xsum + 1524 - x * XY) <= .501
        ends.append(xsum)
        admissions.append((c.estimate, prior))
        update = observe(c, old, policy)
        if update:
            rises.append([line, *update])
            value = update[PROJECTIONS.get(policy, 6)]
            if value != update[6]:
                assert policy in PROJECTIONS
                # Post-dispatch, before any subsequent admission. Only the
                # foreground reads this estimator. Retain the real AVR value
                # in rising[]. No generated code, timing or layout change.
                before = state(c)
                assert before[1] == update[6] and not timer.in_irq
                c.put(c.supply + 4, value, 2)
                assert state(c) == (before[0], value, *before[2:])
    admission = c.cy
    while timer.depth > 3:
        assert timer.next_due() < admission + 9 * HZ
        timer.advance_to(max(c.cy, timer.next_due()))
    timer.finish()
    assert timer.stopped() and not c.grid.open and not c.grid.expected
    assert c.cy == foreground + timer.irq_cycles + timer.idle_cycles + timer.drain_cycles
    assert c.symget('Printer::cartesianPlanner', 4) == 1524 + xsum
    for off in (0, 8):
        assert c.symget('Printer::xyMotion', 4, off, signed=True) == 1524 + xsum
    xs, es = timer.x_edges, timer.e_edges
    assert len(xs) == xsum and sum(s for _, s in es) == esum
    longest, peak, _ = ledger['audit'](moves, timer.stores, xs, es)
    if not advance:
        assert not any(kind == 'lead' for _, kind, _ in timer.stores)
        assert peak == 1 and len(es) == esum
    reverse = [bisect_left(xs, t) for t, s in es if s < 0]
    assert len(moves) == 256 and timer.empty_at[-1] > prior
    affected = []
    for line, depth, rate, sample, raw, adaptive, full, actual, count in rises:
        if line == len(moves):
            continue
        row, published = admissions[line]
        applied = dict(simulate3=adaptive, simulateFull=full, simulateRaw=raw).get(policy, actual)
        assert row['rate'] == applied
        if raw == full == adaptive:
            continue
        # The next published profile is the earliest one that can change.
        # Only report its cap response if no low-occupancy estimate applies.
        q = row['depth']
        if not (q >= 10 and row['applied']):
            continue
        def ceiling(value):
            v = max(value, row['steps'] * 8)
            v += v // 8 if q >= 32 else -(v // 8) if q < 14 else 0
            return min(v, HZ // int(HZ / (100 * XY)))
        assert row['maximum'] == ceiling(applied)
        first_x = xs[ends[line-1]]
        assert first_x > published
        affected.append(dict(line=line+1, depth=q, published=published, firstX=first_x,
                             maximum=row['maximum'], raw=ceiling(raw),
                             adaptive=ceiling(adaptive), full=ceiling(full)))
    rates = timer.x_completed_rates
    assert len(rates) == len(xs)
    stops = []
    for j in range(ends[1], len(xs)-1):
        if rates[j]:
            continue
        i = bisect_left(ends, j+1)
        assert i >= 2 and ends[i] == j+1
        when, at_offer = offered[i+1]
        estimate, at = admissions[i+1]
        depth = next(n for t, _, n in reversed(timer.queue_events) if t <= xs[j])
        assert when < at < xs[j+1]
        stops.append(dict(x=j+1, cycle=xs[j], depth=depth, gap=xs[j+1]-xs[j],
                          nextLine=i+2, offer=when, atOffer=at_offer,
                          atPrepare=estimate['depth'], published=at))
    return dict(case=case, policy=policy, frames=256, frameSha256=frames.hexdigest(),
                geometrySha256=sha256(json.dumps(moves).encode()).hexdigest(),
                xSteps=xsum, eNet=esum, reverse=len(reverse), reverseAtX=reverse,
                peakPending=peak, longestSingle=longest,
                stops=stops, projected=policy in PROJECTIONS, zeroRates=rates.count(0),
                zeroAtX=[i+1 for i, v in enumerate(rates) if not v],
                startEnds=ends[:2], runningZeros=rates[ends[1]:-1].count(0),
                zeroInner=rates[ends[63]:ends[191]].count(0),
                emptyBeforeEnd=len(timer.empty_at)-1,
                countLoad=hex(c.count_pc), rising=rises, interiorStops=rates[ends[0]:-1].count(0), following=affected,
                adaptiveChanges=sum(row[4] != row[5] for row in rises),
                fullChanges=sum(row[4] != row[6] for row in rises),
                saturatedRises=sum(row[1] == 39 for row in rises),
                rises=len(rises), deepRises=sum(row[1] >= 32 for row in rises),
                peakDepth=max(n for _, _, n in timer.queue_events),
                endCycles=c.cy, lastX=xs[-1], foreground=foreground,
                irq=timer.irq_cycles, slotWait=waiting, releaseProof=False,
                **measurements(xs, ends))


def main():
    if not __debug__:
        raise SystemExit('Assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('root', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('sha256')
    p.add_argument('commit')
    p.add_argument('policy', choices=('raw', 'adaptive', 'full', *PROJECTIONS))
    p.add_argument('cases', nargs='*')
    p.add_argument('--advance', type=int, choices=(0, 20), default=20)
    p.add_argument('--overlap', action='store_true')
    args = p.parse_args()
    if not set(args.cases) <= CASES.keys():
        p.error('Choose from ' + ', '.join(CASES))
    tools = Path(__file__).parent
    loader = runpy.run_path(str(tools/'task0032-refill-trace.py'))
    ledger = runpy.run_path(str(tools/'task0032-e-distance.py'))
    timed, img, identity = loader['load'](args)
    assert timed['CPU_HZ'] == HZ
    identity.update(advance=args.advance, overlap=args.overlap)
    print(json.dumps(identity, sort_keys=True), flush=True)
    for case in args.cases or CASES:
        print(json.dumps(replay(timed, img, ledger, case, args.policy, args.advance, args.overlap), sort_keys=True), flush=True)


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    main()
