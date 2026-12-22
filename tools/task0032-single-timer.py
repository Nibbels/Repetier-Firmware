"""Conditional Timer0 deadlines for the linked single-tool pair.

Same normal-queue and healthy-clock premises as the pinned timer-waits
and wait-pwm proofs, including fixed E cooldown 36..254, no short old
chunk, no ownership change, no previous miss and no direct/stop path.
Use the pair's measured foreground curve and its own decoded IRQ graph.
"""
import runpy
from unittest.mock import patch


def reviewed(tools, name, pins):
    """Add only the Solo regression numbers in the pinned result tables."""
    path = tools/('task0032-'+name+'.py')
    source = path.read_text()
    assert source.count("'RF2000-X44':") == len(pins)
    for old, new in pins:
        marker = "'RF2000-X44': "+repr(old)
        assert source.count(marker) == 1
        source = source.replace(marker, marker+", 'RF2000-Single': "+repr(new))
    # Before crediting any exclusion allow one extra clock for
    # every instruction allowance used by the original lemma.
    guards = (('seventh','6'), ('tenth','18')) if name == 'timer-waits' else (('gap','2*(cap+j)'),)
    for var, margin in guards:
        test = 'assert '+var+' > 0'
        assert source.count(test) == 1
        source = source.replace(test, 'assert '+var+' > '+margin)
    env = dict(__file__=str(path), __name__=name)
    exec(compile(source, str(path), 'exec'), env)
    return env


def verify(z, tools, board, src, q, foreground):
    assert foreground['maskedCalleesAllClosed'] and not foreground['unresolvedContexts']
    assert not foreground['changedReturnIContexts'] and foreground['maxInFlightInstructionCycles'] == 6
    fg = foreground['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount']
    assert len(fg) == 64
    # No historical Solo image. For the comparison against the obsolete
    # poll=1000 use the strict deadline. Require poll=1280 and pin each
    # new result below. All pre-existing board checks are preserved.
    waits = reviewed(tools, 'timer-waits', [(14706, 16384), (14370, 14238)])
    pwm = reviewed(tools, 'wait-pwm', [([3706,3458,1936], [4031]*3),
                                       ([3476,3458,1936], [3476,3430,1856])])
    tail = runpy.run_path(str(tools/'task0032-wait-edges.py'))['tail']
    paths = runpy.run_path(str(tools/'task0032-arrival-cover.py'))['paths']
    carry = runpy.run_path(str(tools/'task0032-timer-carry.py'))
    identity = runpy.run_path(str(carry['ANALYSIS']/'slow-e-overflow.py'))
    identity['source_identity'](z,board)

    def cpu(v):
        r = q[str(v)]
        assert not r['interruptOpenSites'] and not r['unresolvedOwnCpuCycles']
        return 10+r['ownCpuBodyCycles']

    # Overlapping COMPB at wrap or one interrupted lower vector. At most
    # four new B flags before the next wrap. Both supported seed phases.
    lower = max(map(cpu, (23,25,26,32)))
    event = q['22']['eventCostDiagnostic']
    phase = event['phaseAndRearmDiagnostic']
    assert phase['compareSpacingCycles'] == 4096 and phase['compareFlagDelayCycles'] == 64
    for seed, pair in ((64,(4032,64)), (95,(2048,2048))):
        before, after = carry['geometry'](seed)
        assert (before,after) == pair and lower < before
        assert carry['carry'](before,cpu(22)) == 1 and len(range(after,16384,4096)) == 4
    assert event['candidateMinAverageSpacingInvocations'] == dict(
        heaterFrame=128, compensation=62, adcPublication=32, keyScan=2)
    extra = event['eventSurchargeCycles']
    base = 10+event['baseBodyCycles']
    for path in event['pathClasses']:
        assert 10+path['bodyCycles'] <= base+sum(extra[k] for k in path['events'])

    def periodic(p):
        if not p:
            return 0
        assert 1 <= p <= 6
        keys = max(sum(bool((start+2*i)&4) for i in range(1,p+1)) for start in range(256))
        assert keys == 2*(p//4)+min(2,p%4)
        return min(p*cpu(22), p*base+sum(extra.values())+(keys-1)*extra['keyScan'])

    assert all(periodic(p) <= periodic(p+1) for p in range(5))
    # timer-waits removes the 12 A bodies and original five-clock
    # instruction allowance before pricing each actual case anew.
    opens = 12+5+2+4
    fixed = 64+10+max(periodic(5),periodic(4)+lower)+12*cpu(21)+5*opens
    budget = fixed, dict(openInstructionsUpper=opens), fg
    arm, = [int(s.split()[0],16) for s in z.read(board+'/symbols.txt').decode().splitlines()
            if ' ExtrusionOutput::startTimer(' in s]
    original = src['timer1_exclusion']
    results = []

    def inspect(graph, root, ins):
        result = original(graph,root,ins)
        t1 = q['17']
        assert result == t1['selfMask']
        blocked = src['admission_blocked_states'](graph,ins)
        stored = t1['cumulativeAdmission']
        assert len(graph) == stored['states'] and len(blocked) == stored['blockedStates']
        curves, parts = waits['classes'](z,board,src,graph,root,ins,t1,blocked,arm,paths,tail)
        assert parts['etail_poll'] == 1280
        ovf = waits['check'](board,q,curves,budget,periodic)
        writes = pwm['check'](board,q,curves,parts,fg,periodic,waits)
        results.append((ovf,writes))
        return result

    with patch.dict(src['inventory'].__globals__, timer1_exclusion=inspect):
        src['inventory'](z,board,constant_pwm=True)
    (ovf,writes), = results
    # Charge the six-cycle in-flight foreground allowance instead of
    # five. Same per-visit EECR sensitivity as task0032-eecr.timer_cover.
    # Require the exclusion tests themselves to survive repricing.
    assert len(writes) == 3
    wrap = ovf+max(11+5+2+1, 10+5+2+9+2)
    rearm = []
    for j, write in enumerate(writes):
        free = 1+(4031+4096*j)//2304
        rearm.append(write+max(12, free+1+j+1+6+2+1))
    assert wrap < 16384 and max(rearm) < 4032
    print('JOINT_TIMER', board, 'wrapToAck', wrap, 'pwmRearm', rearm,
          'releaseProof=False', flush=True)
    return wrap, rearm
