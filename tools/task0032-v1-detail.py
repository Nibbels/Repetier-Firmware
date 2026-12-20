"""Split measured foreground and IRQ spans without changing the #2943 replay."""
from collections import Counter, defaultdict
import json


def irq_split(row, start, end, expected):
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


def measure(row, parts, residual, costs):
    check_g1_split()
    check_irq_split()
    work = row['commandExecutionCosts']
    own, counts = g1_split(work[64:192], row['actualPlanner']['completedCalls'])
    for key, cycles in parts.items():
        assert own.pop(key) == cycles
    assert sum(own.values()) == residual
    irq = irq_split(row, work[63]['end'], work[191]['end'], costs['irq'])
    print('DETAIL', json.dumps(dict(board=row['board'], calls=counts, otherG1=own,
          interrupts=irq, releaseProof=False), sort_keys=True), flush=True)


if __name__ == '__main__':
    check_g1_split()
    check_irq_split()
