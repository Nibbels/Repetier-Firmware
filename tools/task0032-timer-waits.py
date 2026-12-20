"""Timer1 response during ordinary print waits on the #2943 linked images.

Conditional on the timer-arms and timer-carry premises. No fault entry,
retreat, direct owner, pause, braking, or cancellation of the queue arm.
The wait result 1000 selects the fast compare commit. This is a path
condition, never a premise about elapsed time between Timer1 entries.
"""
from foreground_open_budget import complete_path_subgraph
from irq_response_cover import convolve


def classes(z, board, src, graph, root, ins, t1, blocked, arm, paths):
    symbols = z.read(board + '/symbols.txt').decode().splitlines()
    queue, = [(int(r[0], 16), int(r[1], 16)) for r in
              (s.split(None, 3) for s in symbols)
              if len(r) == 4 and r[3] == 'StepExecutor::performQueueMove()']
    start, size = queue
    test, = [pc for pc, (_, op, arg) in ins.items()
             if start <= pc < start + size and op == 'call'
             and '<pendingNominalExtrusion()' in arg]
    assert ins[test+4][1:] == ('cpse', 'r24, r1')
    wait = test + 6
    assert ins[wait][1] == 'rjmp'
    result = src['target'](ins[wait][2])
    for i, byte in enumerate((0xe8, 3, 0, 0)):
        _, op, arg = ins[result + 2*i]
        assert op == 'ldi' and arg.split(';')[0].strip() == f'r{22+i}, 0x{byte:02X}'

    gates = t1['pendingAdvanceGate']
    gate = int(gates['gateEntry'], 16)
    idle = int(gates['idleCorrectionAdmissionGate'], 16)
    cmp_gate = int(gates['cmpPreServiceAdmissionGate'], 16)
    tags = t1['conditionalOwnCpuBudget']['pathBudget']['landmarks']
    deadline, = (int(pc, 16) for pc in tags['correctionDeadline'])
    # An empty queue may call suspendQueuedEnergy AFTER the idle gate.
    # Only the pre-gate cancellation belongs to the excluded modes.
    before = set()
    todo = [x for x in graph if x[0] == gate]
    while todo:
        node = todo.pop()
        if node not in before:
            before.add(node)
            todo.extend(graph.predecessors(node))
    assert root in before

    def excluded(x):
        _, op, arg = ins[x[0]]
        return op == 'call' and (any(k in arg for k in (
            'failHeaterLease()', '::mechanicalRetreatActive()', '::queuedMotionMoving()'))
            or (x in before and '::suspendQueuedEnergy()' in arg))

    normal = complete_path_subgraph(graph, root, {x for x in graph if excluded(x)})
    fast = complete_path_subgraph(normal, root, {x for x in normal if x[0] == deadline})
    regular = {int(pc, 16) for tag in ('queueFinish', 'queueEnergyStart',
                                       'queueEnergyPlan', 'queueExecutor') for pc in tags[tag]}
    regular.update((idle, cmp_gate))
    assert regular | {wait, gate, deadline, arm} <= {x[0] for x in normal}
    assert wait in {x[0] for x in fast}
    # Count the entire queue executor, including admission retries before
    # a pulse. A final step waiting for E inside performMove is included
    # there too. Only the subsequent active-tail wait uses the fast filter.
    def bounds(g, marks):
        return paths(g, root, ins, blocked, marks, arm, src['cost'])

    (t, a), (w, b) = bounds(normal, regular), bounds(fast, {wait})
    assert t[3][:2] == [None, None] and t[3][2] is not None
    assert w[3][0] is None and w[3][1] is not None
    assert max(b[0]) == 0
    print('WAITS', board, hex(wait), 'E tail', w[3][:3], 'queue', t[3][:4],
          'releaseProof=False', flush=True)

    def merge(first, second):
        return tuple(tuple(max((v for v in pair if v is not None), default=None)
                           for pair in zip(x, y)) for x, y in zip(first, second))

    return merge(t, w), merge(a, b)
