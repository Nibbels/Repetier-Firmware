"""Split measured foreground and IRQ spans without changing the #2943 replay."""
from bisect import bisect_right
from collections import Counter, defaultdict
import json


def irq_split(row, start, end, expected, timer=None):
    """Count intersecting calls and exclusive cycles per vector in [start, end).
    max is the largest clipped exclusive cost of one invocation.
    """
    if start >= end:
        raise ValueError("empty IRQ window")
    stats = {}

    def width(span):
        return max(0, min(end, span['end']) - max(start, span['start']))

    def record(span, own):
        if width(span):
            item = stats.setdefault(span['vector'], dict(counts=0, own=0, max=0))
            item['counts'] += 1
            item['own'] += own
            item['max'] = max(item['max'], own)

    # The trace appends a top-level span followed by its children grouped by vector.
    groups = []
    for span in row['irqSpans']:
        if span['start'] >= span['end']:
            raise ValueError("invalid IRQ duration")
        if span['nested']:
            if not groups or groups[-1][0]['vector'] != 17 or span['vector'] == 17:
                raise ValueError("invalid IRQ nesting")
            groups[-1][1].append(span)
        else:
            if groups and groups[-1][0]['end'] > span['start']:
                raise ValueError("overlapping top-level IRQs")
            groups.append((span, []))
    for parent, children in groups:
        own = width(parent)
        cursor = parent['start']
        for child in sorted(children, key=lambda r: r['start']):
            if child['start'] < cursor or child['end'] > parent['end']:
                raise ValueError("overlapping or displaced nested IRQ")
            cursor = child['end']
            cycles = width(child)
            own -= cycles
            record(child, cycles)
        record(parent, own)
        if timer is not None and parent['vector'] == 17:
            total = parent['end']-parent['start']-sum(c['end']-c['start'] for c in children)
            assert total > 0 and 0 <= own <= total
            timer.append((parent['start'], parent['end'], total, own))
    if sum(item['own'] for item in stats.values()) != expected:
        raise ValueError("IRQ split differs from measured IRQ cycles")
    return dict(sorted(stats.items()))


def check_irq_split():
    def span(v, a, b, nested=False):
        return dict(vector=v, start=a, end=b, nested=nested)

    spans = [span(17, 0, 20), span(21, 12, 16, True), span(25, 2, 7, True),
             span(21, 21, 30)]
    result = irq_split(dict(irqSpans=spans), 4, 24, 19)
    assert result == {17: dict(counts=1, own=9, max=9),
                      21: dict(counts=2, own=7, max=4),
                      25: dict(counts=1, own=3, max=3)}
    for bad, expected in [(spans, 20), (spans[1:], 10),
                          (spans[:3] + [span(26, 6, 8, True)] + spans[3:], 19)]:
        try:
            irq_split(dict(irqSpans=bad), 4, 24, expected)
        except ValueError:
            continue
        raise AssertionError("invalid IRQ accounting accepted")


KEEP = {'MotionPlanner::prepareCheckedMove(': 'prepare',
        'MotionPlanner::updateLookahead(': 'lookahead'}


def g1_split(commands, calls):
    """Charge direct children once. Retain the two original inclusive groups.

    ownBodyCycles excludes interrupts but includes every observed child.
    A residual includes inline work and any calls not tracked by the witness.
    """
    by_line = defaultdict(list)
    for call in calls:
        by_line[call['line']].append(call)
    totals, counts = Counter(), Counter()
    for command in commands:
        stack = []
        charged = Counter()

        def close():
            key, _, remaining = stack.pop()
            assert remaining >= 0
            charged[key] += remaining

        stack.append(['dispatch', command['end'], command['ownCycles']])
        for call in sorted(by_line[command['line']], key=lambda c: (c['start'], -c['end'])):
            a, b, cycles = call['start'], call['end'], call['ownBodyCycles']
            assert command['start'] <= a < b <= command['end'] and 0 < cycles <= b-a
            while a >= stack[-1][1]:
                close()
            parent, limit, _ = stack[-1]
            assert b <= limit, 'crossing call lifetimes'
            kind = call['kind']
            key = KEEP.get(kind, kind.rstrip('('))
            counts[key] += 1
            if parent in KEEP.values():
                assert kind not in KEEP
                key = parent
            stack[-1][2] -= cycles
            stack.append([key, b, cycles])
        while stack:
            close()
        assert sum(charged.values()) == command['ownCycles']
        totals.update(charged)
    return dict(totals), dict(counts)


def check_g1_split():
    def call(k, a, b, n):
        return dict(line=79, kind=k+'(', start=a, end=b, ownBodyCycles=n)

    commands = [dict(line=79, start=0, end=50, ownCycles=45)]
    calls = [call('inner', 10, 15, 5), call('MotionPlanner::prepareCheckedMove', 10, 25, 10),
             call('item', 25, 30, 5), call('wrapper', 5, 40, 30)]
    own, counts = g1_split(commands, calls)
    assert own == dict(dispatch=15, wrapper=15, prepare=10, item=5) and counts['inner'] == 1
    for extra in (call('cross', 29, 33, 4), call('excess', 15, 25, 10)):
        try:
            g1_split(commands, calls+[extra])
        except AssertionError:
            continue
        raise AssertionError('invalid G1 accounting accepted')


def charge(timer, rises):
    """Classify by edge number within each generation, including both ends."""
    starts = [a for a, _, _, _ in timer]
    events = {}
    counts = Counter(r['generation'] for r in rises)
    seen = Counter()
    last = -1
    for rise in rises:
        gen, t = rise['generation'], rise['cycle']
        idx = bisect_right(starts, t)-1
        assert last < idx and t < timer[idx][1]
        seen[gen] += 1
        kind = 'first' if seen[gen] == 1 else 'last' if seen[gen] == counts[gen] else 'interior'
        last = idx
        events[idx] = gen, kind

    # Window spanning exactly the rising X edges of N79 through N206.
    selected = [k for k, (g, _) in events.items() if 79 <= g <= 206]
    lo, hi = selected[0], selected[-1]
    per_kind, calls, per_dispatch = Counter(), Counter(), Counter()
    for idx, (_, _, own, dispatch) in enumerate(timer):
        kind = events.get(idx, (None, 'noX'))[1]
        per_dispatch[kind] += dispatch
        if lo <= idx <= hi:
            calls[kind] += 1
            per_kind[kind] += own
    return dict(motionCalls=dict(calls), motionOwn=dict(per_kind),
                motionSpan=timer[hi][1]-timer[lo][0], dispatchOwn=dict(per_dispatch))


def controls():
    def span(a, b, nested=False):
        return dict(start=a, end=b, nested=nested, vector=25 if nested else 17)
    def x(t):
        return dict(generation=79, cycle=t)
    s = [span(0, 10), span(1, 4, True), span(12, 16), span(20, 35), span(40, 50)]
    r = [x(5), x(22), x(42)]
    timer = []
    irq_split(dict(irqSpans=s), 2, 45, 32, timer)
    result = charge(timer, r)
    assert result['motionOwn'] == dict(first=7, noX=4, interior=15, last=10)
    assert result['dispatchOwn'] == dict(first=6, noX=4, interior=15, last=5)
    for wrong in (r+[x(43)], [x(11)]+r, r[::-1]):
        try:
            charge(timer, wrong)
        except AssertionError:
            continue
        raise AssertionError('unbound X rise')


def x_intervals(periods, times):
    # The ISR consumes the period armed for the NEW edge. A joined
    # generation can change in that ISR, after emission of the old edge.
    assert len(periods)==len(times)>1 and min(periods)>=1401
    gaps=[b-a for a,b in zip(times,times[1:])]
    extra=[gap-p for gap,p in zip(gaps,periods[1:])]
    assert min(extra)>=318, (min(extra),extra.index(min(extra)))
    assert sum(periods[1:])+sum(extra)==times[-1]-times[0]
    return dict(observedX=times[-1]-times[0],requestedX=sum(periods[1:]),
                extraX=sum(extra),minimumXExtra=min(extra),maximumXExtra=max(extra),
                minimumXPeriod=min(periods),minimumXGap=min(gaps),
                fasterThanTargetIntervals=sum(g*1219<=128*19*800 for g in gaps))


def check_x_intervals():
    ok=x_intervals([2000,1401,1471],[17,1736,3525])
    assert ok['extraX']==636 and ok['requestedX']==2872
    for p,t in [([2000,1401],[17,1735]), ([1401,2000],[17,1736]),
                ([2000,1400],[17,2000]), ([2000,1401],[17,1736,3525])]:
        try:
            x_intervals(p,t)
        except AssertionError:
            continue
        raise AssertionError('changed X interval accepted')


def measure_slots(row, timer, timer1):
    controls()
    p = row['actualPlanner']
    rises = [v for v in p['physicalXYZEdges'] if v['axis']=='X' and v['value']]
    assert [r['generation'] for r in rises] == [s['generation'] for s in row['armedPrimaryPeriods']]
    active = [r for r in rises if 79 <= r['generation'] <= 206]
    assert all(r['sign'] == 1 for r in active)
    slots = Counter(r['generation'] for r in active)
    assert list(slots) == list(range(79, 207)) and set(slots.values()) == {9, 10}
    assert len(active)==1219
    check_x_intervals()
    periods=[s['period'] for s in row['armedPrimaryPeriods'] if 79<=s['generation']<=206]
    elapsed=x_intervals(periods,[r['cycle'] for r in active])
    print('XCADENCE',json.dumps(dict(board=row['board'],**elapsed,releaseProof=False),sort_keys=True),flush=True)
    result = charge(timer, rises)
    assert sum(result['dispatchOwn'].values()) == timer1
    k = result['motionCalls']
    assert k['first'] == k['last'] == 128 and k['interior'] == len(active)-256
    result.update(board=row['board'], steps=len(active), irqDispatch=timer1,
                  motionBudget=128*19*800, releaseProof=False)
    print('SLOTS', json.dumps(result, sort_keys=True), flush=True)


def measure(row, parts, residual, costs):
    check_g1_split()
    check_irq_split()
    work = row['commandExecutionCosts']
    own, counts = g1_split(work[64:192], row['actualPlanner']['completedCalls'])
    for key, cycles in parts.items():
        assert own.pop(key) == cycles
    assert sum(own.values()) == residual
    timer = []
    irq = irq_split(row, work[63]['end'], work[191]['end'], costs['irq'], timer)
    measure_slots(row, timer, irq[17]['own'])
    print('DETAIL', json.dumps(dict(board=row['board'], calls=counts, otherG1=own,
          interrupts=irq, releaseProof=False), sort_keys=True), flush=True)


if __name__ == '__main__':
    check_g1_split()
    check_irq_split()
    controls()
    check_x_intervals()
