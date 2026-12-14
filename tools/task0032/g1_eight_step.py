"""Independent finite eight-step X and XE admission model for the linked ring replay.

Inputs are declared moves, observed occupancy and actual call/IRQ chronology.
No measured profile rate, supply state, grid result or timer period enters.
The fixed workloads cover a shallow queue and full-depth backpressure.
Reject ambiguous samples and any other declared workload.
"""
from bisect import bisect_left, bisect_right
from functools import lru_cache
from math import isqrt
from pathlib import Path
import runpy
import struct

from advance_arrival import profile_slot_ledger
from g1_stream_linked import f32

NAME = 'x-eight-128'
CASE = dict(count=128, xQuantum=8., eQuantum=0., prefixSlots=144,
            start=65536, finishMs=920, scopeMs=990, thermalPasses=9)
FULL = 'x-eight-128-slow-prefix-1000'
CASES = {NAME: CASE, FULL: dict(CASE, prefixMaximumRate=1000, prefixJoinRate=1000,
                                finishMs=1320, scopeMs=1390, thermalPasses=13)}
XE = {'xe-eight-128-'+mode: dict(CASES[FULL], eQuantum=4., advanceMs=advance,
                                finishMs=1420, scopeMs=1490, thermalPasses=14)
      for mode,advance in (('on',20.),('off',0.))}
# Finite UART start phases. Use the same stream and Advance settings.
XE['xe-eight-128-64000-off'] = dict(XE['xe-eight-128-off'], start=64000)
XE['xe-eight-128-80000-on'] = dict(XE['xe-eight-128-on'], start=80000)
XE['xe-eight-128-128000-off'] = dict(XE['xe-eight-128-off'], start=128000)
FLOW = {'xe-eight-128-flow-'+mode: dict(XE['xe-eight-128-'+mode],
             finishMs=1620, scopeMs=1690, thermalPasses=16) for mode in ('on','off')}
FLOW.update({'xe-eight-128-flow5-'+mode: dict(XE['xe-eight-128-'+mode],
             feedMmPerSecond=5, finishMs=1912, scopeMs=1990, thermalPasses=19)
             for mode in ('on','off')})
# Independently enumerate the absolute wire trajectory by its cumulative
# ends. Each interval has eight positive X steps per line.
RATIO_E = [next(e for last,e in ((16,1),(32,3),(44,-2),(56,2),(72,7),
                                (80,0),(88,-5),(96,5),(112,6),(128,1)) if g<=last)
           for g in range(1,129)]
RATIOS = {'xe-eight-128-'+timing+'-'+mode: dict(XE['xe-eight-128-'+mode],
             eQuantum=1.,signedE=RATIO_E,bursts=groups,
             finishMs=1620, scopeMs=1690, thermalPasses=16)
          for mode in ('on','off')
          for timing,groups in (('ratios',[]),
              ('bursts',[890,943,969,1023,1063,1119,1151]))}
FLOW.update(RATIOS)
XE.update(FLOW)
CASES.update(XE)
N = 8


def clock_layout(image):
    """Authenticate all of millis, including the 3-byte-PC AVR return."""
    pc = image.symbols['millis']
    elapsed = image.addr('(anonymous namespace)::elapsedMs')
    assert image.sizes['millis'] == 24
    expected = [(2, 'in', ('r18', '0x3f')), (2, 'cli', ())]
    for i in range(4):
        expected.append((4, 'lds', ('r'+str(22+i), hex(elapsed+i))))
    expected += [(2, 'out', ('0x3f', 'r18')), (2, 'ret', ())]
    p = pc
    for width, op, args in expected:
        assert p in image._helperAuthenticatedCode
        w, actual, operands, _ = image.code[p]
        normalized = tuple(hex(int(a, 0)) if a.startswith('0x') else a for a in operands)
        assert (w, actual, normalized) == (width, op, args)
        p += width
    assert p == pc+24
    return dict(start=pc, elapsed=elapsed, code=bytes(image.flash[pc:p]).hex(),
                ownCycles=16, maskedStart=2, maskedEnd=11)


def atomic_reader(fg):
    """Locate the four loads in foreground time, even across a pending IRQ.

    A call spends 1+1 cycles in IN and CLI, 4*2+1 cycles in LDS and OUT
    with I clear, then 5 cycles in RET. An ISR before CLI contributes no
    foreground cycles. An ISR after OUT cannot alter the returned sample.
    """
    runs = fg['foregroundSlices']
    assert all(0 <= a <= b for a,b in runs)
    assert all(a[1] <= b[0] for a,b in zip(runs, runs[1:]))
    ends = [b for a,b in runs]
    masks = set(map(tuple, fg['observedIclearIntervals']))

    def locate(start, end):
        i = bisect_right(ends, start)
        elapsed = 0
        mask = None
        while i < len(runs) and runs[i][0] < end:
            a, b = runs[i]
            lo, hi = max(start, a), min(end, b)
            if elapsed <= 2 and elapsed+hi-lo >= 11:
                assert mask is None
                mask = (lo+2-elapsed, lo+11-elapsed)
            elapsed += hi-lo
            i += 1
        assert elapsed == 16 and mask in masks, 'incomplete atomic millis read'
        return mask
    return locate


def clock_samples(row):
    """1,024 us per serviced overflow, sampled while interrupts are masked."""
    hw = row['actualPeripherals']
    assert hw['initialState']['elapsedMs'] == hw['initialState']['remainder'] == 0
    ticks = hw['actualOverflowServices']
    spans = [(x['start'], x['end']) for x in row['irqSpans'] if x['vector'] == 23]
    assert spans and [(x['start'], x['end']) for x in ticks] == spans
    starts, ends = zip(*spans)
    for i, t in enumerate(ticks):
        assert t['vector'] == 23 and t['clockBefore'] == list(divmod(i*128, 125))
        assert starts[i] < ends[i] and (not i or ends[i-1] < starts[i])
    assert (hw['elapsedMs'], hw['fractionalRemainder']) == divmod(len(ticks)*128, 125)
    atomic = atomic_reader(row['actualForeground'])
    calls = row['actualForeground']['completedCalls']['millis']
    assert all(a['end'] <= b['start'] for a, b in zip(calls, calls[1:]))
    times = [c['start'] for c in calls]

    def read(start, end, *, required=True):
        selected = calls[bisect_right(times, start):bisect_left(times, end)]
        if not required:
            assert not selected, 'unexpected millis sample'
            return None
        call, = selected
        assert start < call['start'] < call['end'] < end
        lo, hi = atomic(call['start'], call['end'])
        count = bisect_right(ends, lo)
        assert count == bisect_left(starts, hi), 'ambiguous millis sample'
        return count*128//125
    return read


@lru_cache(maxsize=1)
def distances():
    # One input argument. The low-depth sqrt is pinned between adjacent
    # binary32 midpoints. Reuse the independent integer table oracle at depth.
    raw = lambda x: struct.unpack('<I', struct.pack('<f', x))[0]
    value = lambda x: struct.unpack('<f', struct.pack('<I', x))[0]
    axis = f32(N*f32(1/f32(152.38)))
    square = f32(axis*axis)
    assert ((axis+value(raw(axis)-1))/2)**2 < square < ((axis+value(raw(axis)+1))/2)**2
    roots = runpy.run_path(str(Path(__file__).with_name('linked-fastroot98.py')))
    upper = value(roots['oracle'](raw(square)))
    assert square <= upper**2 <= square * 1.00036622**2
    return axis, upper


def projection(count, supply, feed=10):
    # The second sensor series changes only the initial modal feed.
    assert feed in (5,10)
    assert 0 < count < 40 and 0 <= supply <= 16000
    axis, upper = distances()
    distance = axis if count < 10 else upper
    ticks = f32(f32(16000000*distance) / feed)
    if count < 10 and not (supply and count > 5):
        assert ticks < 250000
        ticks = f32(ticks + f32(f32(f32(250000 - ticks)*3)/(count+1)))
    interval = int(f32(ticks/N))
    assert interval > max(512, int(f32(f32(axis*(16000000//N))/150)))
    maximum = 16000000//interval
    if supply:
        extra = (supply//32) * ((count > 26) - (count < 14))
        if count >= 32:
            extra = supply//8
        maximum = min(maximum, supply+extra)
    full = f32(distance*(maximum/N))
    return dict(maximum=maximum, full=full, inverse=f32(1/full),
                speed=f32(axis*(maximum/N)), distance=distance)


def record_arrival(rate, window, now):
    """Advance exactly one fixed-length sample from its independent timestamp."""
    assert 0 <= len(window) <= 8 and 0 <= rate <= 16000
    if not window:
        assert rate == 0
        return 0, [now]
    assert now >= window[-1]
    if now - window[-1] > 8:
        return 0, [now]
    if len(window) < 8:
        return rate, window + [now]
    elapsed = now - window[0]
    # At eight steps per move even the shortest measurable sample
    # cannot reach the 31250 steps/s clamp.
    sample = 8*N*1000//elapsed if elapsed >= 4 else 0
    if rate and sample:
        # The signed update truncates towards zero on AVR.
        rate += (1 if sample > rate else -1)*(abs(sample-rate)//4)
    else:
        rate = sample
    return rate, [now]


def projections(row, calls, count_at):
    """Recover the eight inter-arrival intervals from actual millis call sites.

    Full-depth backpressure can retire a pending sample window. The AVR
    retains the last raw rate, so a subsequent prepare can still read millis
    without applying that estimate. Require even these unused sample calls.
    """
    assert row['case'] in CASES and row['inputs'] == CASES[row['case']]
    peak = max(x['count'] for x in row['actualPlanner']['countEvents'])
    assert peak == 40 if row['case'] != NAME else peak < 32
    xe = row['case'] in XE
    if xe:
        e_scale = 256 if row['board'] == 'RF2000v2' else 280
        max_e = 7 if row['case'] in RATIOS else 4
        e_length = f32(max_e*f32(1/e_scale))
        assert e_length < min(distances())  # X controls path length.
        interval = 40 if e_scale == 256 else 36
        limit = f32(250000/(interval*e_scale))
        assert int(f32(f32(e_length*(16000000//N))/limit)) < 10500
        assert N*6000*e_scale > max_e*228570  # E cannot cap acceleration.
        initial = row['initialPlanner']
        assert initial['extrusionIntervalTicks']==interval and initial['maxFeedrate'][3]==limit and initial['printAccelerationSteps'][3] == 6000*e_scale
    stamp = clock_samples(row)
    result = {}
    rate, window = 0, []
    for g in range(1, CASE['count']+1):
        extrusion, = calls[g,'ExtrusionPlanner::prepareSteps(']
        prepare, = calls[g,'MotionPlanner::prepareCheckedMove(']
        join, = calls[g,'MotionPlanner::updateLookahead(']
        publish = row['actualPlanner']['publications'][g-1]
        assert publish['generation'] == g and prepare['end'] < join['start'] < join['end'] < publish['cycle']
        q = count_at(extrusion['end'])
        assert 0 < q < 40 and 0 < publish['countBefore'] < 40
        sample = stamp(prepare['start'], prepare['end'], required=bool(rate))
        refill = 0
        if rate and window:
            gap = sample - window[-1]
            assert gap >= 0
            if gap <= 8:
                refill = rate
        result[g] = projection(q, refill, row['inputs'].get('feedMmPerSecond',10))
        if row['case'] in RATIOS:
            # Timer1 can retire a line between the two call boundaries.
            # Check all possible occupancy samples, even at pacing gates.
            geometry,=calls[g,'PrintLine::setSegmentGeometry(']
            after=count_at(geometry['start'])
            assert 0<after<=q and after==geometry['countAtEntry']
            for possible in range(after,q):
                assert projection(possible,refill)==result[g], ('ambiguous occupancy',g,q,after,refill)
        if xe:
            e = RATIO_E[g-1] if row['case'] in RATIOS else 4
            result[g]['signedE'] = e
            result[g]['speedE'] = f32(f32(e*f32(1/e_scale))*(result[g]['maximum']/N))

        # The producer records supply between the lookahead return and the
        # publication. Do not guess its branch across a depth transition.
        crowded = count_at(join['end']) >= 32
        assert crowded == (publish['countBefore'] >= 32)
        skip = crowded and (not window or not rate or rate >= result[g]['maximum'])
        now = stamp(join['end'], publish['cycle'], required=not skip)
        if skip:
            window = []
        else:
            rate, window = record_arrival(rate if window else 0, window, now)
    return result


def pair(previous, current):
    # For eight steps both profiles fit their entire rest envelope. The
    # shared speed is therefore restricted only by the lower full speed.
    speed = min(previous['full'], current['full'])
    def component(p):
        return f32(p['speed']*p['inverse'])
    assert abs(component(current)-component(previous))*speed < 1 < 13-6/152.38
    if 'speedE' in previous:
        e_jump = abs(f32(previous['speedE']*previous['inverse']) -
                     f32(current['speedE']*current['inverse']))
        bound = 6 if previous['signedE']!=current['signedE'] else 1
        assert e_jump*speed < bound < 12-3/256
    def rate(p):
        assert p['maximum']**2 <= 2*N*228570
        return min(p['maximum'], int(f32(p['maximum']*f32(speed*p['inverse']))))
    return dict(exitRate=rate(previous), entryRate=rate(current))


def slots(profile, entry, reserve):
    """Every successor has a full stopping horizon in this specific case."""
    maximum, acc = profile['maximumRate'], profile['acceleration']
    horizon = (maximum**2+2*acc-1)//(2*acc)
    assert acc == 228570 and 0 < horizon <= N
    assert 0 <= entry <= maximum**2 and 0 <= reserve <= maximum**2
    # With all gains above the ceiling the selected grid bound is a
    # squared maximum. Do not silently truncate a fractional boundary.
    assert isqrt(entry)**2 == entry and isqrt(reserve)**2 == reserve
    ledger = profile_slot_ledger(N, maximum, acc, isqrt(entry), isqrt(reserve))
    assert ledger[-1]['afterEnergy'] == reserve
    return tuple(dict(profile=profile, ordinal=x['slotOrdinal'], entryRate=x['startRoot'],
                      remainingBefore=x['remainingBefore'], exitEnergy=reserve,
                      period=x['period'], periodStoreExpected=x['periodStoreExpected'],
                      clock=dict(ticks=x['afterEnergy'], steps=horizon, peak=x['endRoot'], epochs=0))
                 for x in ledger)


def check_geometry(snapshot, p, gain=0):
    e = p.get('signedE',4 if 'speedE' in p else 0)
    direction = 159 if e>0 else 151 if e<0 else 31
    expected = struct.pack('<BB4I7fIHHB', 0, direction, N, 0, 0, abs(e), p['full'], p['speed'],
                           0., 0., p.get('speedE',0.), p['inverse'], p['distance'], 228570, p['maximum'], gain, 0)
    assert snapshot['immutableHex'] == expected.hex(), 'eight-step geometry or maximum'
