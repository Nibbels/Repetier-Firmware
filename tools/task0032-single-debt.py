"""Finite conditional E backlog for arbitrary chains of priced queue segments.

Inputs are *integer* E bookings after planner rounding. A logical repeat is
a real segment. Each nominal booking can add another ECMP step in the same
direction. Lead can vary at each publication. No reconfiguration, inhibits,
missed compares, timing shortcuts or direct motion within a chain. Assume
the linked COMPA admission conditions and an initially settled output.
No bound on singleton age, mechanical effects or general CPU headroom.
"""
from bisect import bisect_left
from collections import Counter
from functools import lru_cache
from itertools import product

# Visibility to complete COMPA including entry and EECR allowances.
# Recomputed separately by task0032-single-cut.py on the same pair.
RESPONSE = {'RF2000-Single': 4225, 'RF2000-X44': 4253}
HZ = 16_000_000
PAUSE_T = (HZ+1522)//1523
PAUSE = {(8, e): PAUSE_T for e in (0, 3, 4)}
# n, |E| => minimum inner X gap. Even the approach must qualify.
# The 9/10-slot floor requires an actual period check, not just vmax.
PRINT = {(1402, 4): 512, (1415, 2): 512, (1422, 1): 512}
for lengths, counts, period in (((30, 31), (3, 4), 2104),
                                 ((16, 17), (1, 2), 3702),
                                 ((9, 10), (1, 2), 6000)):
    PRINT.update(dict.fromkeys(product(lengths, counts), period))


def service(board, ticks):
    # Stable calibration. One retained target, at most one new alignment
    # per interval of fixed sign with |pending| >= 2. Include old cooldown.
    assert type(ticks) is int and 36 <= ticks <= 254
    r = RESPONSE[board]
    block = 64*(ticks+2)+r
    direction = 42*64+r
    setup = r+128+max(0, direction-block)+direction+1
    return block, setup


def slots(n, e, minimum):
    """E phase starts at zero, prefix at j is ceil(j*abs(e)/n)."""
    assert all(type(v) is int for v in (n, e, minimum))
    assert n > 0 and abs(e) <= n and minimum > 0
    phase = 0
    for j in range(1, n+1):
        phase -= abs(e)
        booked = phase < 0
        if booked:
            phase += n
        yield int(booked), minimum if j < n else 0
    assert phase == 0


def excess(group, cost, credit, previous):
    # previous is the largest suffix up to the preceding anchor. Ignore
    # gaps across lines and the last incoming gap up to each booking.
    # Keep suffix debt across joins, including E-free lines and reversals.
    total = peak = 0
    assert group
    for line in group:
        gap = 0
        for booked, following in slots(*line):
            demand = cost*booked
            peak = max(peak, previous+demand)
            previous = max(0, previous-credit*gap)+demand
            total += demand-credit*following
            gap = following
        assert gap == 0
    return total, previous, peak


def chain(board, lines, lead, ticks=36):
    result = grouped(board, [(line,) for line in lines], lead, ticks)
    if result:
        # A k-slot suffix has floor(k*d) bookings and k-1 charged gaps.
        # A prefix/interior has <= ceil(k*d) and >= k-2 charged gaps.
        assert result['carry'] <= 20*result['block']
        assert result['burst'] <= 80*result['block']
    return result


def grouped(board, groups, lead, ticks=36, *, fade=False):
    """Repeat complete groups in any order. Never exempt a dense prefix.

    fade requires uninterrupted normalized Q23 remainder with each ratio
    <= 419430. Otherwise charge two pulses for every nominal booking.
    """
    assert type(lead) is int and 0 <= lead <= 16383 and type(fade) is bool
    block, setup = service(board, ticks)
    groups = set(groups)
    assert groups
    # 20B units per pulse. Credit 90% of service in both cases.
    cost = (21 if fade else 40)*block
    credit = 18
    carry = 0
    for group in groups:
        total, suffix, _ = excess(group, cost, credit, 0)
        if total > 0:
            return None
        carry = max(carry, suffix)
    # A complete group maps x to max(x + total, suffix). All totals <= 0,
    # hence the largest suffix is invariant under arbitrary concatenation.
    burst = 0
    for group in groups:
        _, outgoing, peak = excess(group, cost, credit, carry)
        assert outgoing <= carry
        burst = max(burst, peak)
    # Q23 extras telescope with either sign, even if a window cuts a
    # base/extra pair. Count all slots it touches. Allow one extra pulse
    # for the remainder difference over the whole window. Round up
    # when converting to the original 10B units for the service bound.
    burst = (burst+1)//2+(10*block if fade else 0)
    carry = (carry+1)//2
    # Within one sign epoch, the initial signed balance is at most 1.
    # Lead changes telescope. After F+B clocks the lower service slope
    # 1/B exceeds the charged arrival slope by 1/(10 B).
    latency = setup+block
    q = 1+(burst+9*latency)//(10*block)
    if q+lead > 32765 or q > 16382:
        return None
    return dict(block=block, setup=setup, carry=carry, burst=burst, lead=lead,
                qMax=q, qMin=-lead-q, pendingAbs=lead+q,
                signEpochClocks=max(0, 10*block*(lead-1)+burst+10*latency)+1,
                drainClocks=setup+(lead+q)*block, releaseProof=False)


def pulse_limits(extrusion):
    """Observe physical edges, including any reversals. Factory I = 36."""
    pulses = extrusion['pulses']
    align = [(v['cycle'], v['direction']) for v in extrusion['alignments']]
    assert align and align == sorted(set(align))
    assert len({c for c, _ in align}) == len(align)
    index = 0
    setup = []
    end = 0
    for p in pulses:
        while index < len(align) and align[index][0] <= p['cycle']:
            assert end < align[index][0] and abs(align[index][1]) == 1
            index += 1
        assert index and align[index-1][1] == p['sign']
        setup.append(p['cycle']-align[index-1][0])
        end = p['fall']
    high = min(p['fall']-p['cycle'] for p in pulses)
    low = min(b['cycle']-a['fall'] for a, b in zip(pulses, pulses[1:]))
    gap = min(b['cycle']-a['cycle'] for a, b in zip(pulses, pulses[1:]))
    assert min(high, low) >= 31 and gap >= 2305 and min(setup) >= 2561
    return dict(high=high, low=low, gap=gap, setup=min(setup))


def profile_limit(board, groups, lead, fade):
    """Largest fixed cooldown meeting the slope test for every group."""
    cost, credit = (21 if fade else 40), 18
    ticks = 254
    for group in groups:
        e = sum(abs(v) for _, v, _ in group)
        if e:
            duration = sum((n-1)*t for n, _, t in group)
            block = credit*duration//(cost*e)
            ticks = min(ticks, (block-RESPONSE[board])//64-2)
    if ticks < 254:
        assert grouped(board, groups, lead, max(ticks+1, 36), fade=fade) is None
    if ticks < 36:
        return None
    bounds = grouped(board, groups, lead, ticks, fade=fade)
    assert bounds is not None
    return ticks


def sustained(board, row):
    """Actual linked 256-command activation sequence, with the approach.

    For the extrapolation use the rate ceiling of each activated profile,
    never the measured elapsed time or the observed peak pressure lead.
    """
    planner, e = row['actualPlanner'], row['extrusion']
    acts = [a for a in planner['activations'] if a['generation'] >= 15]
    assert [a['generation'] for a in acts] == list(range(15, 271))
    edges = [(v['cycle'], v['generation']) for v in planner['physicalXYZEdges']
             if v['value'] and v['axis'] == 'X' and v['generation'] >= 15]
    periods = [p for p in row['armedPrimaryPeriods'] if p['generation'] >= 15]
    times = [c for c, _ in edges]
    assert len(times) == len(periods) and times == sorted(set(times))
    base = Counter()
    events = []
    for v in e['publications']:
        t, kind, value = v['cycle'], v['kind'], v['delta']
        if kind == 'base':
            i = bisect_left(times, t)
            assert i < len(times) and t < times[i] and value == 1
            base[i] += 1
        else:
            assert kind == 'lead'   # These 256-command streams have no ECMP.
        events.append((t, kind, value))

    lines = []
    cap = index = 0
    for a in acts:
        x, y, z, delta = a['deltaSigned']
        rate, gain = a['maximumRate'], a['leadGain']
        assert y == z == 0 and 0 < delta <= abs(x)
        assert 0 < rate <= 31250 and max(a['startRate'], a['endRate']) <= rate
        assert 0 <= gain <= 32767
        # trackLead can round up only to a value <= the previous lead.
        # From zero the global bound therefore uses floor, also on release.
        cap = max(cap, rate*gain//65536)
        line = abs(x), delta, (HZ+rate-1)//rate
        lines.append(line)
        for j, (booked, _) in enumerate(slots(*line)):
            assert edges[index][1] == periods[index]['generation'] == a['generation']
            assert base[index] == booked
            if j:
                gap = times[index]-times[index-1]
                assert gap >= periods[index]['period'] and gap >= line[2]
            index += 1
    assert index == len(times)

    # Separate the approach. Never use its duration to subsidize a
    # repeat of the remaining 255 commands. Keep original triplet order.
    singles = [(line,) for line in lines]
    triples = singles[:1]+[tuple(lines[i:i+3]) for i in range(1, 256, 3)]
    assert len(triples) == 86 and all(len(g) == 3 for g in triples[1:])
    limits = [profile_limit(board, gs, cap, fade)
              for fade in (False, True) for gs in (singles, triples)]
    bound = grouped(board, triples, cap)
    assert bound and limits[1] >= 36
    events.extend((p['cycle'], 'pulse', -p['sign']) for p in e['pulses'])
    lead = pending = peak = max_lead = last = start = longest = 0
    for t, kind, delta in sorted(events):
        assert t > last and delta
        last = t
        old = pending
        if kind == 'pulse':
            assert old*delta < 0
        if kind == 'lead':
            lead += delta
        pending += delta
        if abs(old) >= 2 and (abs(pending) < 2 or pending*old < 0):
            longest = max(longest, t-start)
        if abs(pending) >= 2 and (abs(old) < 2 or pending*old < 0):
            start = t
        assert 0 <= lead <= cap
        assert bound['qMin'] <= pending-lead <= bound['qMax']
        peak, max_lead = max(peak, abs(pending)), max(max_lead, lead)
    assert longest < bound['signEpochClocks']
    assert peak == e['maximumObservedPending'] <= bound['pendingAbs']
    assert lead == pending == e['finalLead'] == e['finalPending'] == 0
    assert sum(base.values()) == e['signedPhysicalSteps'] == e['nominalSteps']
    return dict(limits=limits, cap=cap, pendingBound=bound['pendingAbs'],
                epochBound=bound['signEpochClocks'], drainBound=bound['drainClocks'],
                peak=peak, observedLead=max_lead, longest=longest,
                net=e['signedPhysicalSteps'], pulses=len(e['pulses']),
                minima=pulse_limits(e), releaseProof=False)



def group_controls():
    """Check all two-group windows independently using absolute anchors.

    Middle whole groups have nonpositive total, so removing them never
    decreases a crossing window. Include burst, reversal and E-free tail.
    """
    # Full reverse/forward chatter can cross the same boundary on
    # every slot. Only the signed sum satisfies the fade envelope.
    unit, limit = 1 << 23, 419430
    assert 20*limit < unit < 20*(limit+1)
    for seed, signs in product((0, 1, unit-1), ((1,), (-1,), (-1, 1), (1, 1, -1))):
        remainder, signed, absolute = seed, 0, 0
        for i in range(1, 4097):
            step = signs[(i-1) % len(signs)]
            remainder += step*limit
            extra = int(remainder >= unit)-int(remainder < 0)
            remainder -= extra*unit
            signed += extra
            absolute += abs(extra)
            assert 0 <= remainder < unit and 20*abs(signed) < i+20
        if not seed and signs == (-1, 1):
            assert absolute == 4096 and signed == 0
    checks = 0
    for board, ticks, fade in product(RESPONSE, range(36, 255), (False, True)):
        b, _ = service(board, ticks)
        price = b*(21 if fade else 40)
        threshold = (2*price+17)//18
        dense = ((1, 1, 1), (1, -1, 1))
        assert grouped(board, [dense], 0, ticks, fade=fade) is None
        short = dense+((2, 0, threshold-1),)
        assert grouped(board, [short], 0, ticks, fade=fade) is None
        groups = [dense+((2, 0, threshold),), ((3, 0, threshold),)+dense,
                  ((3, -1, threshold), (2, 1, 1)), ((2, 0, threshold),)]
        result = grouped(board, groups, 16383, ticks, fade=fade)
        peak = 0
        for a, c in product(groups, repeat=2):
            t = 0
            anchors, counts = [], [0]
            for n, e, period in a+c:
                for j in range(n):
                    anchors.append(t+j*period)
                    counts.append(counts[-1]+int(j < abs(e)))  # |e| in {0, 1}
                t += (n-1)*period
            for i, t in enumerate(anchors):
                for j in range(i, len(anchors)):
                    paid = 18*(anchors[max(i, j-1)]-t)
                    peak = max(peak, price*(counts[j+1]-counts[i])-paid)
                    checks += 1
        assert result['burst'] == (peak+1)//2+(10*b if fade else 0)
    return checks



def controls():
    """Compare with explicit windows of any one, two or three short lines."""
    count = 0
    for board in RESPONSE:
        for ticks in (36, 40, 254):
            block, _ = service(board, ticks)
            # Exact minimum integer gap for a requested 10% reserve.
            def threshold(n, e):
                return (20*block*abs(e)+9*(n-1)-1)//(9*(n-1))
            lines = [(1, 0, 1)]
            for n, e in ((2, -1), (3, 3), (4, -2), (8, 3), (8, 4), (9, -5)):
                t = threshold(n, e)
                assert chain(board, [(n, e, t-1)], 0, ticks) is None
                lines.append((n, e, t))
            assert chain(board, [(1, 1, 16000000)], 0, ticks) is None
            expected = chain(board, lines, 16383, ticks)
            brute = 0
            for seq in product(lines, repeat=3):
                # Independent integer prefixes and absolute anchor times.
                bookings, anchors, clock = [], [], 0
                for n, e, t in seq:
                    for j in range(1, n+1):
                        delta = -(-j*abs(e)//n) + (-(j-1)*abs(e)//n)
                        bookings.append(delta)
                        anchors.append(clock)
                        if j < n:
                            clock += t
                for i in range(len(anchors)):
                    for j in range(i, len(anchors)):
                        elapsed = 0 if i == j else anchors[j-1]-anchors[i]
                        brute = max(brute, 20*block*sum(bookings[i:j+1])-9*elapsed)
                        count += 1
            assert brute == expected['burst']
    return count


@lru_cache(maxsize=None)
def pause_family(board):
    # Cover all orders, repeats, either sign and any gap between lines.
    # From zero, trackLead only rounds up on a reduction, never above
    # the previous integral lead. Require speed <= 1523 at every call.
    lead = 1523*573//65536
    assert (PAUSE_T, lead) == (10506, 13)
    lines = [(n, e, t) for (n, e), t in PAUSE.items()]
    end = 61 if board == 'RF2000-Single' else 60
    for ticks in range(36, 255):
        result = chain(board, lines, lead, ticks)
        assert bool(result) == (ticks <= end)
        if result:
            assert (result['qMax'], result['qMin'], result['pendingAbs']) == (6, -19, 19)
    return chain(board, lines, lead)


@lru_cache(maxsize=None)
def mixed_family(board):
    """Include the pause family in any order. Bound lead separately."""
    lines = [(n, e, t) for (n, e), t in {**PAUSE, **PRINT}.items()]
    end = 39 if board == 'RF2000-Single' else 38
    for ticks in range(36, end+2):
        bound = chain(board, lines, 18, ticks)
        assert bool(bound) == (ticks <= end)
        if bound:
            assert (bound['qMax'], bound['qMin'], bound['pendingAbs']) == (6, -24, 24)
    return chain(board, lines, 18)


def check_print(data):
    """Match the 256-line geometry and observed lead to the mixed family."""
    full, work = data['motion'][0], data['work']
    board = data['wire']['board']
    assert board == work['board'] == full['board']
    assert not full['earlier_than_armed'] and not full['above_vmax']
    assert full['ACKs_all'] == len(data['segments']) == 256
    bound = mixed_family(board)
    for n, e, _, period, _ in data['segments']:
        assert period >= PRINT[n, abs(e)]
    balance = work['balance']
    assert balance['peakLead'] <= bound['lead']
    assert max(balance['high'], -balance['low']) <= bound['pendingAbs']
    assert balance['sameSignAtLeastTwoCycles'] < bound['signEpochClocks']
    assert balance['net'] == full['E_net_all'] == sum(s[1] for s in data['segments'])
    return bound


def trace(board, profiles, periods, edges, extrusion):
    """Match the actual activated profiles to the family, including repeats."""
    bound = pause_family(board)
    count = len(profiles)
    assert count in (34, 38)
    assert [g for g, *_ in profiles] == list(range(1, count+1))
    assert [g for g, _ in periods] == [g for _, g in edges] == [
        g for g in range(1, count+1) for _ in range(8)]
    times = [c for c, _ in edges]
    assert times == sorted(set(times))
    per_slot, extra = Counter(), Counter()
    for change in extrusion['publications']:
        if change['kind'] in ('base', 'ecmp'):
            assert change['delta'] == 1
            i = bisect_left(times, change['cycle'])
            assert i < len(times) and change['cycle'] < times[i]
            if change['kind'] == 'base':
                per_slot[i] += 1
            else:
                extra[i] += 1
                assert extra[i] == per_slot[i] == 1
    cap = 0
    for i, (_, delta, rate, gain) in enumerate(profiles):
        assert delta[:3] == [8, 0, 0] and delta[3] in (3, 4)
        assert 0 < rate <= 1523 and gain == 573
        cap = max(cap, rate*gain//65536)
        for j, (step, _) in enumerate(slots(8, delta[3], PAUSE_T), 8*i):
            assert per_slot[j] == step
            if j != 8*i:
                assert times[j]-times[j-1] >= periods[j][1] >= (HZ+rate-1)//rate >= PAUSE_T
    # Compare the signed base debt to the analytical envelope at each
    # publication and pulse. Do not equate already deposited lead with debt.
    events = [(v['cycle'], v['kind'], v['delta']) for v in extrusion['publications']]
    events += [(v['cycle'], 'pulse', -v['sign']) for v in extrusion['pulses']]
    assert len({t for t, _, _ in events}) == len(events)
    lead = pending = low = high = peak = max_lead = 0
    for _, kind, delta in sorted(events):
        if kind == 'lead':
            lead += delta
        elif kind == 'pulse':
            assert abs(delta) == 1 and pending*delta < 0
        else:
            assert kind in ('ecmp', 'base')
        pending += delta
        assert 0 <= lead <= cap <= bound['lead']
        low = min(low, pending-lead)
        high = max(high, pending-lead)
        peak = max(peak, abs(pending))
        max_lead = max(max_lead, lead)
    assert lead == pending == 0 and peak == extrusion['maximumObservedPending']
    assert peak <= bound['pendingAbs'] and bound['qMin'] <= low <= high <= bound['qMax']
    return dict(observedAbs=peak, observedLead=max_lead, observedQ=[low, high],
                minPeriod=min(v for j, (_, v) in enumerate(periods) if j%8))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    print('independent window comparisons', controls())
    for board in RESPONSE:
        print(board, pause_family(board))
        print(board, mixed_family(board))
