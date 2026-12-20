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


def fresh_chain(prefix, full, slots=9):
    """Bound fresh vectors with <= slots A/B selections since entry.

    At least one nested selection per complete vector. A final prefix
    includes the candidate next vector even for a cut in foreground.
    """
    assert full[0] is None
    entries = tuple(v + 10 if v is not None else None for v in full)
    tail = tuple(v + 10 for v in prefix)
    for count in range(slots+1):
        yield count, tail
        tail = convolve(tail, entries, slots)
    assert tail[slots] is None


def crossing(count, pwm, a_cost, other):
    """Time to the proposed final selection, without charging its body."""
    margins = []
    for b in range(6):
        a = count - b
        assert a > 0
        # A is spaced from the first fresh selection, with no restart.
        # B may have one sticky flag and one immediate new match.
        span = max((a-1)*2304, (b-2)*4096)
        services = pwm(b) + (a-1)*a_cost
        if b:
            services = max(services, pwm(b-1) + a*a_cost)
        margins.append(span - services - other)
    return min(margins)


def check(board, q, curves, budget, pwm):
    (anypart, prefix, suffix, full), arms = curves
    fixed, shared, fg = budget
    assert shared['openInstructionsUpper'] == 23
    a_cost = q['21']['ownCpuBodyCycles'] + 10
    # From the second T1 on, OVF was already visible on entry. Every
    # executed open instruction in T1 needs a nested A or B return.
    # No self-nesting, no lower carry and no in-flight credit here.
    assert arms[1][6] == 0
    seventh = crossing(7, pwm, a_cost, 10 + prefix[6] + 5*6)
    assert seventh > 0
    # Hence <=6 selections and no E start inside EACH fresh T1.
    # Across successive fresh vectors stop at a proposed tenth A/B.
    # At most nine earlier returns bought instructions inside T1.
    # In foreground, each opportunity requires either a foreground
    # A/B return or a T1 return that itself used >=1 nested service.
    # Budget up to nine of each kind of instruction, even when shared.
    chains = list(fresh_chain(prefix, full))
    work = max(row[9] for _, row in chains if row[9] is not None)
    tenth = crossing(10, pwm, a_cost, work + fg[9] + 5*18)
    print('CROSSING', board, 'seventh/tenth excluded by', seventh, tenth,
          'fresh work', work, 'releaseProof=False', flush=True)
    assert tenth > 0

    # The first T1 fragment alone can restart A. Before a twelfth A
    # even the global pool is <=11 A + 5 B + 2. At most two starts
    # leave eight long gaps, which cannot fit before the next wrap.
    assert arms[0][18] <= 2 and 8*2304 > 16383
    assert arms[2][18] <= 1
    # Remove the 12 A bodies and instruction surcharge from timer-carry.
    base = fixed - 12*a_cost - 5*23

    def charge(e, n, own, used):
        k = e + 5 + 2 + n
        return base + e*a_cost + 5*k + own + fg[k-used]

    # Zero or one T1, including a fragment ending before RETI.
    single = max(charge(11, 1, anypart[i]+10, i) for i in range(19))
    # With >=2 vectors the initial suffix must reach RETI. Tighten
    # using the already proved global cap, not an assumed future return.
    e = 2 + 7 + arms[2][18]
    limit = e + 5 + 2
    rows = []
    for count, row in chains:
        for i, body in enumerate(row[:10]):
            if body is None:
                continue
            for j in range(limit-i+1):
                rows.append((charge(e, count+2, suffix[j]+10+body, i+j), count, i, j))
    result = max(single, max(rows)[0])
    print('RESPONSE', board, 'single', single, 'multiple A<=', e,
          'upper/count/opens/suffix', max(rows), 'max', result,
          'margin', 16384-result, 'releaseProof=False', flush=True)
    assert result < 16384
    expected = {'RF1000': 14546, 'RF2000': 15362, 'RF2000v2': 15362, 'RF2000-X44': 14706}
    assert result == expected[board]
    return result
