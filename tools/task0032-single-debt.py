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


def excess(line, block, previous):
    # Units of 1/(10 B) pulses. This assigns all nominal events two
    # pulses even on a reversal. Debit 9/(10 B) pulses per elapsed clock.
    # previous is the largest suffix up to the preceding anchor. A base
    # booking precedes its X anchor. Never credit the last incoming gap
    # in the bound at a booking, nor any gap crossing a segment boundary.
    gap = total = peak = 0
    for booked, following in slots(*line):
        demand = 20*block*booked
        peak = max(peak, previous+demand)
        previous = max(0, previous-9*gap)+demand
        total += demand-9*following
        gap = following
    assert gap == 0
    return total, previous, peak


def chain(board, lines, lead, ticks=36):
    """Return no bound when arbitrary repetition could consume the reserve."""
    assert type(lead) is int and 0 <= lead <= 16383
    block, setup = service(board, ticks)
    lines = set(lines)
    assert lines
    carry = 0
    for line in lines:
        total, suffix, _ = excess(line, block, 0)
        if total > 0:
            return None
        carry = max(carry, suffix)
    # A line maps incoming x to max(x + total, suffix). All totals <= 0,
    # hence the largest suffix is invariant under arbitrary concatenation.
    burst = 0
    for line in lines:
        _, outgoing, peak = excess(line, block, carry)
        assert outgoing <= carry
        burst = max(burst, peak)
    # A k-slot suffix has floor(k*d) bookings and k-1 charged gaps,
    # hence at most one booking in excess of the line budget. Any
    # k-slot interior/prefix has <= ceil(k*d) bookings and at least
    # k-2 charged gaps. With d <= 1 this adds at most three more.
    assert carry <= 20*block and burst <= 80*block
    # Within one sign epoch, the initial signed balance is at most 1.
    # Lead changes telescope. After F+B clocks the lower service slope
    # 1/B exceeds the charged arrival slope by 1/(10 B).
    latency = setup+block
    q = 1+(burst+9*latency)//(10*block)
    assert q+lead <= 32765 and q <= 16382
    return dict(block=block, setup=setup, carry=carry, burst=burst, lead=lead,
                qMax=q, qMin=-lead-q, pendingAbs=lead+q,
                signEpochClocks=max(0, 10*block*(lead-1)+burst+10*latency)+1,
                drainClocks=setup+(lead+q)*block, releaseProof=False)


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
    lead = (1523*573+65535)//65536
    assert (PAUSE_T, lead) == (10506, 14)
    lines = [(n, e, t) for (n, e), t in PAUSE.items()]
    end = 61 if board == 'RF2000-Single' else 60
    for ticks in range(36, 255):
        result = chain(board, lines, lead, ticks)
        assert bool(result) == (ticks <= end)
        if result:
            assert (result['qMax'], result['qMin'], result['pendingAbs']) == (6, -20, 20)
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
    for i, (_, delta, rate, gain) in enumerate(profiles):
        assert delta[:3] == [8, 0, 0] and delta[3] in (3, 4)
        assert 0 < rate <= 1523 and gain == 573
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
        assert 0 <= lead <= bound['lead']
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
