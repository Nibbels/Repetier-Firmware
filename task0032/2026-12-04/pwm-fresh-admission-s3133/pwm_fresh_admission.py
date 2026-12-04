#!/usr/bin/env python3
"""One-dispatch PWM admission bound, with independent E clock exclusion.

Off-device preparation only. A complete PWM response proof additionally
needs the foreground/carry-in and return-to-next-Timer1 chronology.
"""
import networkx as nx

EXCLUDED = ('directExecutor', 'directEnergyPlan', 'queueNominalY',
            'queueNominalZ', 'cmpPendingWork')


def io_write(ins, pc):
    _, op, arg = ins[pc]
    if op not in ('out', 'sts', 'sbi', 'cbi'):
        return None
    operands = arg.split(';')[0].strip().lower().split(',')
    return int(operands[0], 0) + (0 if op == 'sts' else 0x20), operands[1].strip()


def complete_scope(graph, root, excluded):
    """Keep every complete path avoiding the explicit excluded landmarks."""
    h = graph.subgraph(x for x in graph if x[0] not in excluded)
    h = h.subgraph(nx.descendants(h, root) | {root})
    exits = [x for x in h if graph.out_degree(x) == 0]
    assert exits
    live = set(exits)
    for x in exits:
        live.update(nx.ancestors(h, x))
    assert root in live
    return h.subgraph(live).copy()


def evaluate(graph, root, ins, blocked, arm, own_cost, e_cost, fresh_gap):
    """Bound first PWM selection opportunity OR the current T1 RETI.

    At two consecutive conservative open boundaries, an E winner at the
    first boundary cannot also win at the second, after the one resumed
    instruction, if that instruction cannot change the timer ownership.
    Between E winners, either a successful arm write must occur, or the
    elapsed own time since E return must reach the independently derived
    fresh flag gap. The latter is excluded here by an independent own-only
    bound until the first pair or return. All other IRQs are lower priority
    than the pending PWM, and Timer1 is self-masked while I=1.
    """
    assert e_cost > 0 and fresh_gap > 0
    opened = set(graph) - set(blocked)
    def safe(x):
        if ins[x[0]][1] in ('ret','reti'):
            return False
        w = io_write(ins, x[0])
        return w is None or w[0] not in (0x35,0x44,0x45,0x46,0x47,0x48,0x6e,0x6f,0x5f,0x43,0x61,0x64)
    pairs = {x for x in opened if graph.out_degree(x) and safe(x)
             and all(y in opened for y in graph.successors(x))}
    assert pairs
    # Do NOT silently cut loops: this particular diagnostic is allowed
    # only if the graph truncated at proved pairs is acyclic.
    cut = graph.copy()
    cut.remove_edges_from((x,y) for x in pairs for y in list(graph.successors(x)))
    assert nx.is_directed_acyclic_graph(cut)
    order = list(reversed(list(nx.topological_sort(cut))))
    own = {}
    for x in order:
        succ = list(cut.successors(x))
        if not succ and x not in pairs:
            assert ins[x[0]][1]=='reti'
        own[x] = own_cost(ins[x[0]][1]) + max((own[y] for y in succ), default=0)
    own_max = max(own.values())
    assert own_max < fresh_gap, ('natural E reassertion not excluded',own_max,fresh_gap)
    # Available=True overapproximates any initial phase or successful
    # new arm. Once E wins, unavailable until another arm (natural
    # reassertion excluded by the just-computed own-only bound).
    # Track the bound to either endpoint, separately the escape to RETI
    # WITHOUT guaranteed admission; never use escape as service proof.
    d, escape, naive = {}, {}, {}
    for x in order:
        c=own_cost(ins[x[0]][1]);succ=list(cut.successors(x));is_open=x in opened
        naive[x]=c+e_cost*int(is_open)+max((naive[y] for y in succ),default=0)
        for available in (False,True):
            key=x,available
            if is_open and not available:
                d[key]=0
                continue  # PWM wins now; no escape
            charge=c+e_cost*int(is_open)
            next_available = x[0] in arm or (available and not is_open)
            d[key]=charge+max((d[y,next_available] for y in succ),default=0)
            if x not in pairs:
                paths=[escape[y,next_available] for y in succ if (y,next_available) in escape]
                if paths or not succ:
                    escape[key]=charge+max(paths,default=0)
    assert max(d.values()) <= max(naive.values())
    return dict(states=len(graph),pairs=len(pairs),ownUntilPairOrReturnUpper=own_max,
                naiveEachOpenUpper=max(naive.values()),
                freshAwareEntryUpper=d[root,True],freshAwareAnyStateUpper=max(d.values()),
                entryEscapeUpper=escape.get((root,True)),
                anyEscapeUpper=max(escape.values(),default=0),
                escapeStates=sum(k[1] for k in escape),
                freshAwareAfterEAtEntryUpper=d[root,False],
                freshAwareAfterEAnyStateUpper=max(d[x,False] for x in graph),
                freshGapCycles=fresh_gap,releaseProof=False)


def verify_timer_writers(graph, ins, paths):
    """Only startTimer may enable E; all other reachable mask stores clear bit 1."""
    restart, = [p for p in paths if 'retainedTarget' in p]
    arm = int(restart['retainedTarget']['maskEnable'],16)
    allowed_flags={int(restart['flagClear'],16),int(restart['retainedTarget']['preclear'],16)}
    allowed_ocr={int(restart['compareWrite'],16)}
    seen=set()
    for pc in {x[0] for x in graph}:
        w=io_write(ins,pc)
        if w is None:continue
        addr,reg=w
        if addr in (0x43,0x44,0x45,0x46,0x48,0x61,0x64):
            raise AssertionError(('unexpected Timer0 clock/PWM writer',hex(pc),w))
        if addr==0x35:
            assert pc in allowed_flags
        if addr==0x47:
            assert pc in allowed_ocr
        if addr==0x6e:
            seen.add(pc)
            assert ins[pc][1]=='sts'
            if pc==arm:
                assert ins[pc-2][1]=='ori' and ins[pc-2][2].split(';')[0].strip().lower()==reg+', 0x02'
            else:
                assert ins[pc-6][1]=='lds' and ins[pc-6][2].split(';')[0].strip().lower()==reg+', 0x006e'
                assert ins[pc-2][1]=='andi' and ins[pc-2][2].split(';')[0].strip().lower()==reg+', 0xfd'
    assert arm in seen
    return {arm},sorted(hex(pc) for pc in seen)


def analyze(graph, root, ins, blocked, own_cost, irq, advance, tail):
    assert len(graph)==irq['17']['states']
    assert irq['17']['selfMask']['statePairs']>=len(graph)
    assert not irq['21']['interruptOpenSites'] and not irq['21']['unresolvedOwnCpuCycles']
    assert advance['ownInvocationUpperCycles']==irq['21']['ownCpuBodyCycles']+10
    assert advance['flagToRearmOrDisarmUpperCycles'] < advance['flagToNextUnchangedEqualityCycles']==16320
    paths=advance['linkedComparePaths']
    arm,writers=verify_timer_writers(graph,ins,paths)
    # Stable I=40: remaining is always 0 or 40 at entry to service;
    # every armed reprogram is offset=41, including near-reset wake.
    # Fresh OCF at least 2625 clocks after TCNT sample. The actual
    # vector tail finishes within the independently reviewed upper bound.
    minimum_flag=(40+1)*64+1
    gap=minimum_flag-tail['sampleThroughReturnUpper']
    assert tail['sampleThroughReturnUpper']+5<tail['minimumNewFlagAfterSample']==129
    landmarks=irq['17']['conditionalOwnCpuBudget']['pathBudget']['landmarks']
    bad={int(p,16) for name in EXCLUDED for p in landmarks[name]}
    assert bad and all(any(x[0]==pc for x in graph) for pc in bad)
    h=complete_scope(graph,root,bad)
    out=dict(intervalTicks=40,minimumFreshFlagAfterSample=minimum_flag,
             eTail=tail,timerMaskWriteSites=writers,armSite=hex(next(iter(arm))),
             excludedLandmarks=list(EXCLUDED),scopes={},releaseProof=False)
    for name,g in [('general',graph),('ordinaryXYonlyXzeroCMP',h)]:
        out['scopes'][name]=evaluate(g,root,ins,blocked,arm,own_cost,
                                    advance['ownInvocationUpperCycles'],gap)
    # Negative controls at the exact graph: shorter period destroys the
    # fresh-gap argument; changing reset mask to clear TOIE0 is rejected.
    try:
        evaluate(h,root,ins,blocked,arm,own_cost,advance['ownInvocationUpperCycles'],129-tail['sampleThroughReturnUpper'])
    except AssertionError:pass
    else:raise AssertionError('shorter-gap mutation accepted')
    wrong=dict(ins);reset,=[int(p,16) for p in writers if int(p,16) not in arm]
    old=wrong[reset-2];wrong[reset-2]=(old[0],old[1],old[2].replace('0xFD','0xFC').replace('0xfd','0xfc'))
    assert wrong[reset-2]!=old
    try:verify_timer_writers(graph,wrong,paths)
    except AssertionError:pass
    else:raise AssertionError('wrong mask accepted')
    out['negativeControls']=2
    return out
