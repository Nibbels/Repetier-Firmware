"""Whole linked vector costs for an active E-tail wait on the reviewed links.

Use only the branch timing helper from the sample-state diagnostic.
No heater sample, Timer3 wrap or private-memory assumption is needed.
"""
from graphlib import TopologicalSorter

from pwm_sample_state import edge_cycles


def whole(g, root, ins, cost, target, via=None, banned=(), blocked=None):
    """Maximise from entry to a real RETI, optionally through a required PC."""
    def closure(neighbors):
        todo = [x for x in g if x[0] == via]
        assert todo
        seen = set(todo)
        while todo:
            for y in neighbors(todo.pop()):
                if y not in seen:
                    seen.add(y)
                    todo.append(y)
        return seen

    # Drop unrelated cycles. Keep the path bit at joins, since this
    # union of ancestors and descendants can also contain bypasses.
    nodes = set(g) if via is None else closure(g.predecessors) | closure(g.successors)
    order = TopologicalSorter({x: [p for p in g.predecessors(x) if p in nodes]
                               for x in nodes})
    # Both extrema are independent. The longest path need not have the
    # fewest opportunities to admit another interrupt.
    best, fewest = 0, len(nodes)+1
    dist = {root: {via is None: (0,0)}}
    for x in order.static_order():
        incoming = dist.pop(x, {})
        if x[0] in banned:
            continue
        for seen, (elapsed, opens) in incoming.items():
            opens += int(blocked is not None and x not in blocked)
            hit = seen or x[0] == via
            if not g.out_degree(x):
                assert ins[x[0]][1] == 'reti'
                if hit:
                    best = max(best, elapsed + cost('reti'))
                    fewest = min(fewest, opens)
            for y in g.successors(x):
                if y in nodes:
                    value = elapsed + edge_cycles(ins, cost, target, x, y)
                    dest = dist.setdefault(y, {})
                    prior, count = dest.get(hit, (0, opens))
                    dest[hit] = max(prior, value), min(count, opens)
    assert best > 0 and fewest <= len(nodes)
    return best if blocked is None else (best, fewest)


def tail(z, board, g, root, ins, cost, target, before, wait, poll, blocked):
    # With no arm cancellation a nonzero stepperWait must dispatch
    # a CMP continuation. The active E tail therefore skips exactly
    # the pre-gate stopBraking test. Keep the later dispatch checks.
    hal = z.read(board + '/build/sketch/HAL.cpp').decode()
    for marker in ('uint32_t remaining = stepperWait;',
                   'if (remaining && (Printer::printJob.stopBraking()',
                   'if (remaining) {', 'delay = remaining - 1U;'):
        assert marker in hal
    call, = {x[0] for x in before if ins[x[0]][1] == 'call'
             and 'PrintJob::stopBraking()' in ins[x[0]][2]}
    assert ins[call-2][1] == 'breq' and target(ins[call-2][2]) > call
    for i in range(4):
        _, op, arg = ins[call-26+4*i]
        assert op == 'lds' and arg.startswith(f'r{12+i}, ') and '<stepperWait' in arg
        assert ins[call-10+2*i][1:] == ('cpc' if i else 'cp', f'r{12+i}, r1')
    body, opens = whole(g, root, ins, cost, target, via=wait, banned={call}, blocked=blocked)
    print('EDGE_TAIL', board, 'own body', body, 'releaseProof=False', flush=True)
    assert body == 473 and opens == {1000: 1, 1280: 26}[poll]
    if poll == 1280:
        print('OPEN_E', board, 'poll', poll, 'minimum opens', opens, 'releaseProof=False', flush=True)
    return body


def pwm(z, board, g, root, ins, cost, target, event):
    # Keep every fastAction path through the brake QUERY. A direct
    # stop requires a non-idle direct task. A heater lease failure
    # leaves the healthy print envelope independently of key state.
    prefix = board + '/build/sketch/'
    assert ('if (jogKeys_.braking() && PrintLine::hasStoppableDirectMove())\n'
            '        PrintLine::stopDirectMove();') in z.read(prefix + 'Ui.cpp').decode()
    motion = z.read(prefix + 'Motion.h').decode()
    for marker in ('static bool directMoveActive() { return direct.task != DIRECT_IDLE; }',
                   'return task == DIRECT_PREPARING_STOPPABLE || task == DIRECT_PREPARED_STOPPABLE || directRunningStoppable(task);',
                   'return phase==DIRECT_RUNNING_STOPPABLE || phase==DIRECT_RUNNING_STOPPABLE_STOPPING;'):
        assert marker in motion
    sites = event['eventSites']
    assert set(sites) == {'keyScan', 'heaterFrame', 'compensation', 'adcPublication'}
    banned = {int(pc, 16) for tag, pc in sites.items() if tag != 'keyScan'}
    for name in ('failHeaterLease()', 'PrintLine::stopDirectMove()'):
        calls = {x[0] for x in g if ins[x[0]][1] == 'call' and name in ins[x[0]][2]}
        assert calls
        banned.update(calls)
    upper = 10 + whole(g, root, ins, cost, target, banned=banned)
    print('EDGE_PWM', board, 'with entry', upper, 'releaseProof=False', flush=True)
    assert upper == {'RF1000': 509, 'RF2000': 523, 'RF2000v2': 523, 'RF2000-X44': 531}[board]
    return upper
