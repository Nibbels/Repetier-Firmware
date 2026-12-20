"""RX event classes on #2943. No change to the unrestricted P0 graph."""
from graphlib import TopologicalSorter

from pwm_sample_state import edge_cycles, timer3_prerequisite


def costs(z, board, g, root, ins, cost, target, q):
    """Keep exact event sets and count observed Timer3 wrap handlings.

    The caller has already checked the event graph and the healthy
    DIRECT_IDLE exclusion. Initial TOV3 may be set. Each handling clears
    it. With normal free-running Timer3 at /256 and no outside writes,
    even one new wrap plus that initial bit cannot pay for three calls.
    """
    timer3_prerequisite(q)
    event = q['eventCostDiagnostic']
    phase = event['phaseAndRearmDiagnostic']
    assert phase['excludedEventCombination'] == ['heaterFrame', 'keyScan']
    bits = {'heaterFrame': 1, 'compensation': 2, 'adcPublication': 4, 'keyScan': 8}
    marks = {int(pc, 16): bits[k] for k, pc in event['eventSites'].items()}
    assert len(marks) == 4
    hal = z.read(board + '/build/sketch/HAL.cpp').decode()
    for marker in ('TCCR3A=0;', 'TCCR3B=_BV(CS32);', 'TIFR3=_BV(TOV3);',
                   'if (!(TIFR3 & _BV(TOV3))) return;'):
        assert marker in hal
    def calls(name):
        found = {x[0] for x in g if ins[x[0]][1] == 'call' and name in ins[x[0]][2]}
        assert found
        return found
    skipped = calls('failHeaterLease()') | calls('PrintLine::stopDirectMove()')
    sync = calls('synchronizeHeaterSamples()')
    assert len(sync) == 3 and len({target(ins[i][2]) for i in sync}) == 1
    for i in sync:
        assert ins[i-2][1:] == ('sbic', '0x18, 0\t; 24')
        assert {p[0] for x in g if x[0] == i for p in g.predecessors(x)} == {i-2}
    # Verify W1C on every return from every reachable sync call.
    returns = {pc + ins[pc][0] for pc in sync}
    clears = {x[0] for x in g if ins[x[0]][1] == 'out'
              and ins[x[0]][2].startswith('0x18, ') and returns.intersection(x[1])}
    clear, = clears
    assert ins[clear][2].startswith('0x18, r24')
    assert ins[clear-2][1] == 'ldi' and ins[clear-2][2].startswith('r24, 0x01')
    assert {p[0] for x in g if x[0] == clear for p in g.predecessors(x)} == {clear-2}
    todo = [y for x in g if x[0] in sync for y in g.successors(x)]
    visited = set()
    while todo:
        x = todo.pop()
        if x in visited or x[0] == clear:
            continue
        visited.add(x)
        assert returns.intersection(x[1]) and g.out_degree(x)
        todo.extend(g.successors(x))

    # Entry paid once. Never turn a cut edge into a completed vector.
    paths = {root: {(0, 0): 10}}
    ends = {}
    for x in TopologicalSorter({x: list(g.predecessors(x)) for x in g}).static_order():
        incoming = paths.pop(x, {})
        pc = x[0]
        if pc in skipped:
            continue
        edges = [(y, edge_cycles(ins, cost, target, x, y)) for y in g.successors(x)]
        for (mask, wraps), clocks in incoming.items():
            state = (mask | marks.get(pc, 0), wraps + (pc in sync))
            if not edges:
                assert ins[pc][1] == 'reti'
                ends[state] = max(ends.get(state, 0), clocks + cost('reti'))
            for y, charge in edges:
                d = paths.setdefault(y, {})
                d[state] = max(d.get(state, 0), clocks + charge)
    assert {m for m, n in ends} == set(range(16))
    assert {n for m, n in ends} == set(range(4))
    # No key scan at the heater boundary under the pinned phase proof.
    masks = [m for m in range(16) if m & 9 != 9]
    tables = [{m: max(v for (k, n), v in ends.items() if k == m and n <= limit)
               for m in masks} for limit in range(4)]
    print('PWM_EVENTS', board, 'masks', masks, 'rows by wraps',
          [list(row.values()) for row in tables], 'releaseProof=False', flush=True)
    assert max(tables[2].values()) == {
        'RF1000': 1056, 'RF2000': 1199, 'RF2000v2': 1199, 'RF2000-X44': 1125}[board]
    assert max(tables[3].values()) > max(tables[2].values())
    return tables
