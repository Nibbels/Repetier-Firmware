"""Timer1 response during ordinary print waits on the reviewed links.

Use the clock, competing vector and ownership assumptions of timer-carry
and timer-arms, without either T1 count or triple condition. Classify
every intersecting vector by its complete path, even at window boundaries.
No fault entry, retreat, direct owner, pause, braking or arm cancellation.
Both reviewed polls select the fast compare commit. This is a path
condition, never a premise about elapsed time between Timer1 entries.
"""
from hashlib import sha256

from foreground_open_budget import complete_path_subgraph
from irq_response_cover import convolve


def queue_dispatch(normal, root, ins, target, idle, start, marks):
    """Check the two active-pointer reads and the paths after a non-null read.

    The queue owner keeps active_ stable across dispatch. With no pause,
    braking or direct owner, a non-null active slot implies hasLines().
    """
    branch, = {x[0] for x in normal if ins[x[0]][1] == 'breq'
               and target(ins[x[0]][2]) == idle}
    assert ins[branch-2][1:] == ('or', 'r24, r25')
    assert ins[start+12][1] == 'sbiw' and ins[start+12][2].startswith('r28, 0x00')
    assert ins[start+14][1] == 'breq' and target(ins[start+14][2]) == start+18
    assert ins[start+16][1] == 'rjmp'

    def load(pc, reg):
        _, op, arg = ins[pc]
        assert op == 'lds' and arg.startswith(f'r{reg}, ') and 'PrintLine::queue+' in arg
        return int(arg.split(';')[0].split(', ')[1], 16)

    active = load(branch-10, 24)
    assert load(start+4, 28) == active
    assert load(branch-6, 25) == load(start+8, 29) == active+1

    # FLAG_BLOCKED skips the jump and drops the active pointer. The
    # warmup compare takes the very same release path when count <= need.
    # The common epilogue moved on the open-poll link. Resolve release
    # from the checked flag test and keep warmup tied to that same site.
    release, = [pc+4 for pc in (start+84,start+88)
                if pc in ins and ins[pc][1:] == ('sbrs', 'r24, 7')]
    warmup = release+62
    assert ins[warmup-14][1:] == ('sbrs', 'r24, 0')
    assert ins[warmup-4][1:] == ('cp', 'r25, r24')
    assert ins[warmup-2][1] == 'brcc' and target(ins[warmup-2][2]) == release
    for pc, addr in ((release, active+1), (release+4, active)):
        assert ins[pc][1] == 'sts' and ins[pc][2].startswith(f'0x{addr:04X}, r1\t')
    assert 'MoveQueue::retireFront()' in ins[warmup][2]
    # The fulfilled warmup returns 100000 even though TOP is 16-bit.
    for i, byte in enumerate((100000).to_bytes(4, 'little')):
        _, op, arg = ins[warmup+4+2*i]
        assert op == 'ldi' and arg.split(';')[0].strip() == f'r{22+i}, 0x{byte:02X}'

    def stop_at(seeds, stops):
        todo = list(seeds)
        seen = set()
        reached = set()
        while todo:
            node = todo.pop()
            if node in seen:
                continue
            seen.add(node)
            if node[0] in stops or not normal.out_degree(node):
                reached.add(node[0])
            else:
                todo.extend(normal.successors(node))
        return reached

    # A queue entry may not bypass the dispatch test. After the active
    # jump, every real return must cross a classified step/plan/finish
    # or the positive E-tail test. Do not treat cut edges as returns.
    first = stop_at([root], {branch, start})
    assert branch in first and start not in first
    active_paths = stop_at((x for x in normal if x[0] == start+16), marks)
    assert active_paths and active_paths <= marks
    return active, release, warmup


def retry_exclusion(z, board, ins, target, deadline, active):
    """First infeasible PC in correctionDeadline for a queue admission retry.

    The E capacity rejection returns 512 and never enters this function.
    A longer retry comes from Z admission with the same active Z slot.
    This is a path condition for a rejected slot only, not a cut for
    every early return in performMove.
    """
    prefix = board + '/build/sketch/'
    steps = z.read(prefix + 'StepExecutor.cpp').decode()
    assert 'minimumStepIntervalTicks = 512;' in z.read(prefix + 'StepExecutor.h').decode()
    assert 'if (!serviceContinuation && delay < 3000U)' in z.read(prefix + 'HAL.cpp').decode()
    assert 'return (dir & 64);' in z.read(prefix + 'Motion.h').decode()
    for marker in ('if (move->isZMove() && errors.value[Z_AXIS] < move->delta[Z_AXIS])',
                   'ZMotion::physicalRetryAt(minimumStepIntervalTicks)',
                   'return minimumStepIntervalTicks;',
                   'move->isXOrYMove() && !move->isZMove()',
                   'if (!cmpBetweenSlotsAllowed(PrintLine::queue.active())'):
        assert marker in steps

    call, = [pc for pc in ins if deadline <= pc < deadline+200
             and ins[pc][1] == 'call' and '<cmpBetweenSlotsAllowed(' in ins[pc][2]]
    for pc, register, addr in ((call-8, 24, active), (call-4, 25, active+1)):
        assert ins[pc][1] == 'lds' and ins[pc][2].startswith(f'r{register}, 0x{addr:04X}')
    predicate = target(ins[call][2])
    assert ins[predicate+38][1:] == ('ldd', 'r24, Z+3\t; 0x03')
    assert ins[predicate+46][1:] == ('bst', 'r24, 6')
    assert ins[predicate+50][1:] == ('bld', 'r25, 0')
    assert ins[predicate+52][1] == 'ldi' and ins[predicate+52][2].startswith('r24, 0x01')
    assert ins[predicate+54][1:] == ('eor', 'r25, r24')
    assert ins[predicate+56][1:] == ('mov', 'r24, r25')
    assert ins[call+4][1:] == ('and', 'r24, r24') and ins[call+6][1] == 'breq'
    assert target(ins[call+6][2]) < call
    assert ins[call+8][1] == 'lds' and 'motorWake' in ins[call+8][2]
    return call+8


def linked_poll(z, board, start, size, target, ins, graph, blocked):
    """Match the actual exhausted-queue branch and the saved-I helper.

    Neither the first wait inside performMove nor a different 1000 return
    is this poll. The positive branch must itself be a unique landmark.
    """
    raw = z.read(board+'/build/sketch/StepExecutor.cpp').split(b'\n', 1)
    assert raw[0].startswith(b'#line 1 "') and raw[0].endswith(b'/Repetier/StepExecutor.cpp"')
    poll = {
        '88c196a853b4dac337231c91ee71fae91aeaeb330751ed627477b83dbc989e0d': 1000,
        'cca05985c4baa87340793813a384e02ac5b1e6d030e9bcb4480792c108675516': 1280,
    }[sha256(raw[1]).hexdigest()]
    opened = poll == 1280
    test, = [pc for pc, (_, op, arg) in ins.items()
             if start <= pc < start + size and op == 'call'
             and '<pendingNominalExtrusion()' in arg]
    helper = target(ins[test][2])
    def at(pc):
        return ins[pc][1], ins[pc][2].split(';')[0].strip()
    assert [at(helper+d) for d in (0, 2, 4, 10, 12, 14)] == [
        ('push','r28'), ('in','r28, 0x3f'), ('cli',''), ('out','0x3f, r28'),
        ('pop','r28'), ('ret','')]
    assert ins[helper+6][1] == 'call' and '<pendingNominalExtrusionLocked()' in ins[helper+6][2]
    if opened:
        assert at(test-2)[0] == 'sei' and at(test+4) == ('and','r24, r24')
        assert ins[test+6][1] == 'breq'
        wait = result = test+8  # positive debt falls through, no shared LDI
        finish = target(ins[test+6][2])
        assert at(finish)[0] == 'cli'
        finish += 2
    else:
        assert at(test+4) == ('cpse','r24, r1') and ins[test+6][1] == 'rjmp'
        wait, finish = test+6, test+8
        result = target(ins[wait][2])
    assert {p[0] for x in graph if x[0]==wait for p in graph.predecessors(x)} == {wait-2}
    for i, byte in enumerate(poll.to_bytes(4, 'little')):
        assert at(result+2*i) == ('ldi', f'r{22+i}, 0x{byte:02X}')
    assert ins[result+8][1] == 'rjmp'
    epilogue = target(ins[result+8][2])
    assert [at(epilogue+i) for i in (0,2,4)] == [('pop','r29'),('pop','r28'),('ret','')]
    assert [at(finish+i) for i in (0,4,8)] == [
        ('lds','r22, 0x0084'), ('lds','r23, 0x0085'), ('sei','')]
    # RETI resumes one instruction. A SEI with a following CALL does not
    # pay for admission at the CALL. Check the actual I state on each side.
    def states(pc):
        return {(bool(x[-1]), x in blocked) for x in graph if x[0] == pc}
    assert states(test) == {(opened, True)}
    assert states(wait) == {(opened, not opened)}
    assert states(finish) == states(finish+4) == {(False, True)}
    return wait, poll


def classes(z, board, src, graph, root, ins, t1, blocked, arm, paths, tail):
    symbols = z.read(board + '/symbols.txt').decode().splitlines()
    queue, = [(int(r[0], 16), int(r[1], 16)) for r in
              (s.split(None, 3) for s in symbols)
              if len(r) == 4 and r[3] == 'StepExecutor::performQueueMove()']
    start, size = queue
    wait, poll = linked_poll(z, board, start, size, src['target'], ins, graph, blocked)
    opened = poll == 1280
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
    active, release, warmup = queue_dispatch(normal, root, ins, src['target'], idle, start, regular | {wait})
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
    if opened:
        # Even the broader graph cannot finish within the 22-open budget.
        # The complete path calculation below checks the actual minimum.
        assert w[3][:23] == [None]*23
    else:
        assert w[3][0] is None and w[3][1] is not None
    assert max(b[0]) == 0
    print('WAITS', board, 'active', hex(active), 'E tail', hex(wait), w[3][:3], 'queue', t[3][:4],
          'releaseProof=False', flush=True)

    def merge(first, second):
        return tuple(tuple(max((v for v in pair if v is not None), default=None)
                           for pair in zip(x, y)) for x, y in zip(first, second))

    # Partition by the complete invocation, even for an interrupted
    # suffix. A queue activation retained across RETI must run the
    # energy start. A rejected or retired front leaves no active slot.
    # A CMP service can retain an active slot, so keep it with busy.
    busy_marks = regular - {idle}
    busy, starts = bounds(normal, busy_marks)
    inactive = complete_path_subgraph(normal, root, {
        x for x in normal if x[0] in busy_marks or x[0] == wait})
    empty, restarts = bounds(inactive, {idle})
    continuation, cmp_arms = bounds(normal, {cmp_gate})
    assert max(cmp_arms[1][:8]) == 0
    assert continuation[3][:8] == [None]*8
    front, _ = bounds(normal, {idle, cmp_gate})
    assert front[3][:8] == [None]*8 and front[3][8] is not None
    assert empty[3][:8] == [None]*8 and empty[3][8] is not None
    assert starts[2][12] == b[2][12] == 0 and restarts[2][12] <= 1
    if not opened:
        assert t[1][1] < w[1][1]
    result = merge(t, w), merge(a, b)
    parts = dict(active=merge(busy, w), empty=empty, regular=t, wait=w, front=front, continuation=continuation)
    # Short invocation fragments at arbitrary RX phases. Only Timer1
    # can activate a queued move. An already active tail or retry cannot
    # pass through the inactive-queue gate on its way to dispatch.
    executor, = (int(pc, 16) for pc in tags['queueExecutor'])
    length, = [int(r[1], 16) for r in (s.split(None, 3) for s in symbols)
               if len(r) == 4 and int(r[0], 16) == executor]
    pre, post = sorted(pc for pc in ins if executor <= pc < executor+length
                       and ins[pc][1] == 'sei' and ins[pc+2][1] == 'nop'
                       and ins[pc+4][1] == 'cli')

    def without(g, sites):
        return complete_path_subgraph(g, root, {x for x in g if x[0] in sites})

    retry = without(normal, {idle, post})
    denied = retry_exclusion(z, board, ins, src['target'], deadline, active)
    for key, g, site in (
        ('admission_retry', without(retry, {denied}), pre),
        ('release', fast, release), ('warmup', normal, warmup),
        ('etail', without(fast, {idle}), wait),
        ('retry', retry, pre), ('fast_retry', without(retry, {deadline}), pre)):
        v, calls = bounds(g, {site})
        assert calls[0][2] == 0
        assert all(0 < v[0][k] and 0 < v[2][k] for k in range(3))
        parts[key] = v

    parts['etail_poll'] = poll
    parts['etail_body'] = tail(z, board, without(fast, {idle}), root, ins,
                               src['cost'], src['target'], before, wait, poll, blocked)
    for i in range(4):
        for k in range(13):
            values = [parts[key][i][k] for key in ('active', 'empty')]
            assert max((v for v in values if v is not None), default=None) == result[0][i][k]
    print('DISPATCH', board, 'active/empty suffix', parts['active'][2][:4],
          empty[2][:4], 'non-tail prefix', t[1][:2], 'releaseProof=False', flush=True)
    return result, parts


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
    # Independent control: each subset of 1..k marks the cumulative
    # budgets at successive RETIs. All other credit goes to the prefix.
    for k in range(10):
        best = [None] * 10
        for mask in range(1 << k):
            stops = [0] + [j+1 for j in range(k) if mask & (1 << j)]
            count = len(stops)-1
            segments = [full[j-i] for i, j in zip(stops, stops[1:])]
            if None in segments:
                continue  # no complete invocation for this allocation
            clocks = sum(v+10 for v in segments)
            clocks += prefix[k-stops[-1]]+10
            best[count] = max(best[count] or 0, clocks)
        assert best == [row[k] for _, row in chains]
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
    if full[1] is None:
        assert full[2] is not None and result < expected[board]
        assert result == {'RF1000': 14165, 'RF2000': 14978, 'RF2000v2': 14978,
                          'RF2000-X44': 14370}[board]
    else:
        assert result == expected[board]
    return result
