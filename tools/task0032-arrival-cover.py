"""Task0032, #2935. Derive admissions in a moving queue, no Timer1 period premise.

Pass firmware.zip and the exact accepted source checkout. All bounds below
require the immutable linked analyses' original ownership, ABI, SREG, clock
and valid control-flow premises. Additional scope is given in check().
"""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

SHA = '6c5ca6c2ed42ebc1ce3c8b2361e6947076a3a880'
DIGEST = 'a7d6488d5dd2bdac00bffd73adefd21d5c228613525b31022f20a1b4dd65d400'
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
ENTRY, LIMIT = 10, 22


def paths(graph, root, ins, blocked, want, arm, cost):
    """Restrict to complete invocations touching a positive landmark.

    Preserve the context and a seen bit. Prune dead ends by reverse
    reachability from actual RETI, never by assuming a dead end returns.
    Compute both timing and possible timer restarts on the same graph.
    """
    from foreground_open_budget import path_bounds
    start = (root, False)
    successors = {}
    back = {}
    good = set()
    todo = [start]
    while todo:
        node = todo.pop()
        if node in successors:
            continue
        x, seen = node
        seen |= x[0] in want
        children = [(y,seen) for y in graph.successors(x)]
        if not children:
            assert ins[x[0]][1] == "reti"
            if seen:
                good.add(node)
        successors[node] = children
        for y in children:
            back.setdefault(y,[]).append(node)
            if y not in successors:
                todo.append(y)
    alive = set(good)
    todo = list(good)
    while todo:
        for parent in back.get(todo.pop(), ()):
            if parent not in alive:
                alive.add(parent)
                todo.append(parent)
    assert start in alive
    index = {x:k for k,x in enumerate(alive)}
    edges = [[index[y] for y in successors[x] if y in alive] for x in index]
    assert all(bool(edges[j]) == (x not in good) for x,j in index.items())
    closed = [x in blocked for x,_ in index]
    def bound(charge):
        args = (edges,closed,charge,LIMIT)
        anypart,prefix = path_bounds(*args,root=index[start])
        suffix,full = path_bounds(*args,root=index[start],return_only=True)
        return anypart,prefix,suffix,full
    return (bound([cost(ins[x[0]][1]) for x,_ in index]),
            bound([int(x[0]==arm) for x,_ in index]))


def compose(curve, k, entry):
    """One incomplete piece, or a suffix, zero or more wholes and prefix.

    The returned count bounds only invocations with positive intersection.
    All opens belong to a single shared pool. Empty boundary pieces allowed.
    """
    arbitrary, prefix, suffix, full = curve
    first = next((i for i,v in enumerate(full) if v is not None), k+1)
    assert first > 0
    chain = [v+entry for v in suffix[:k+1]]
    best = arbitrary[k] + entry
    for _ in range(k//first+1):
        best = max(best,max(chain[k-j]+prefix[j]+entry for j in range(k+1)))
        chain = [max([chain[n]]+[chain[n-j]+full[j]+entry for j in range(first,n+1)])
                 for n in range(k+1)]
    return best, 2+k//first


def curves(z,board,graph,root,ins,src,q):
    syms = {row[3]:(int(row[0],16),int(row[1],16))
            for row in (l.split(None,3) for l in z.read(board+'/symbols.txt').decode().splitlines()) if len(row)==4}
    start, size = syms['long StepExecutor::performMove<(unsigned char)1>(PrintLine*)']
    arm, = [v[0] for s,v in syms.items() if s.startswith('ExtrusionOutput::startTimer(')]
    # Before admission and after completed pulse/position commit.
    pair = sorted(pc for pc in ins if start<=pc<start+size and ins[pc][1]=='sei'
                  and ins[pc+2][1]=='nop')
    assert len(pair)==2 and ins[pair[0]+4][1]=='cli' and ins[pair[1]+4][1]=='cli'
    tags = q['conditionalOwnCpuBudget']['pathBudget']['landmarks']
    assert tags['queueExecutor'] == [hex(start)]
    want = {int(pc,16) for tag in ('queueFinish','queueEnergyStart','queueEnergyPlan') for pc in tags[tag]}
    want.add(pair[1])
    gate = src['pending_advance_gate'](z,board+'/',graph,root,ins)
    assert gate==q['pendingAdvanceGate']
    want.add(int(gate['cmpPreServiceAdmissionGate'],16))
    assert want | {arm} <= {x[0] for x in graph}
    blocked = src['admission_blocked_states'](graph,ins)
    assert len(graph)==q['states'] and len(blocked)==q['cumulativeAdmission']['blockedStates']
    t,a = paths(graph,root,ins,blocked,want,arm,src['cost'])
    print(board, 'post slot',hex(pair[1]),'arm',hex(arm),'prefix',t[1][:4],
          'suffix',t[2][:8],'complete',t[3][:10],'restart counts',[c[:12] for c in a],flush=True)
    return t,a


def check(board, q, foreground, advance, t, a):
    """Healthy print epoch. Every intersecting Timer1 invocation includes
    a completed queue slot, a queue plan/start/finish landmark, or the
    CMP continuation gate. No external E publisher, restart, inhibit,
    reset, reconfiguration, lease failure or direct owner. At entry,
    no remaining partial long cooldown. Fixed E interval 36..254.
    OCIE0A may switch off and on. No prior pending OVF at first wrap.
    Existing cooldown is zero or at least 36 ticks. OVF and COMPB
    remain enabled and visible through selection. COMPB is on its
    normal +64 grid, starting with no older service or with already
    proved preceding services in the same regime. Startup is separate.
    Every fragment includes its complete invocation for classification,
    even if that invocation began before or ends after the wait.
    """
    assert foreground['maskedCalleesAllClosed'] and not foreground['unresolvedContexts']
    assert not foreground['changedReturnIContexts'] and foreground['maxInFlightInstructionCycles']==5
    fg=foreground['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount']
    assert advance['elapsedArrivalSourceReview']['reviewed']
    assert max(r['readThroughClearUpperCycles'] for r in advance['linkedComparePaths'])<64
    assert advance['flagToRearmOrDisarmUpperCycles'] < advance['flagToNextUnchangedEqualityCycles']
    own = {}
    for key,v in q.items():
        if key!='17':
            assert not v['interruptOpenSites'] and not v['unresolvedOwnCpuCycles']
            own[int(key)] = ENTRY+v['ownCpuBodyCycles']
    assert own[21]==advance['ownInvocationUpperCycles']
    p=q['22']['eventCostDiagnostic']
    phase=p['phaseAndRearmDiagnostic']
    assert (phase['compareSpacingCycles'],phase['visibleFlagToNextEqualityCycles'])==(4096,4032)
    assert p['candidateMinAverageSpacingInvocations']==dict(heaterFrame=128,compensation=62,adcPublication=32,keyScan=2)
    def pwm(n):
        if not n:
            return 0
        # The key pattern is 1100 up to rotation, not simple alternation.
        assert 1<=n<=6
        extra=p['eventSurchargeCycles']
        keys=2*(n//4)+min(2,n%4)
        return min(n*own[22], n*(ENTRY+p['baseBodyCycles'])+sum(extra.values())+(keys-1)*extra['keyScan'])
    def cap(window,other):
        # Every pair of successive freshly selected A services has
        # separation >=36*64 after a pulse or DIR, OR must cross
        # startTimer after an empty/disarming visit. Count the first
        # fresh selection and a possible A in flight separately.
        # Stop just before a hypothetical (e+1)-st selection. Only
        # the previous e services could have bought resumed opcodes.
        for e in range(2,LIMIT-other-1):
            k = e+other+2
            arms,n=compose(a,k,0)
            if 2+window//2304+arms<=e:
                return e,k,arms,n
        raise AssertionError('no bounded E count')
    low=max(own[j] for j in (23,25,26,32))
    def cover(window,other,base,first=False):
        e,k,arms,n=cap(window,other)
        # One invocation possibly spanning the entire window. If A is a
        # carry-in there cannot also be a lower carry under that T1.
        internal = t[0][k]+ENTRY+base+own[21]*e+5*k
        if first:
            # At j=0 cap() reserves one A carry. If that did not
            # occur, A has at most e-1 invocations. Otherwise there
            # is no slot left for the initially reserved lower carry.
            assert 2+window//2304+arms==e
            internal-=min(own[21],low)
        # If any foreground executes (or a second T1 intersects), no
        # arbitrary interior: only a suffix, complete paths and prefix.
        # A single returning/incoming piece is covered as well. Tighten
        # the count only AFTER the first crossing argument above.
        if window<16383:
            assert a[1][k]==a[2][k]==0 and a[3][k] in (None,0)
            e=2+window//2304
        # One initially interrupted instruction or a nonnesting
        # carry returning into Timer1, then only fresh A and prior B.
        kt=1+(e-1)+(other-1)
        n=2+kt//8
        f=e+other+2+n
        # endpoint convolution, excluding the internal case
        work,nt=compose(([0]*(LIMIT+1),*t[1:]),kt,ENTRY)
        assert n==nt and kt<=k
        if first:
            assert t[3][1] is None and a[1][1]==0
            assert ENTRY+t[1][1]+own[21] < 2304
            # At the first open in a fresh T1, only A can displace B.
            # Even charging all that A's work it cannot be due again
            # before the next open, and no restart occurs here.
            # Likewise in a T1 suffix there is at most one fresh A:
            # even its whole suffix with a carry and one A fits in
            # the separation before a second selection.
            assert t[2][kt]+ENTRY+max(low,own[21])+own[21]+5*kt < 2304
            work=t[2][2]+t[1][1]+2*ENTRY
        external=work+fg[f]+base+e*own[21]+5*f
        print(board,window,'k,arms,kt,N1',k,arms,kt,n,'base,T1,fg',base,work,fg[f],'internal',internal,'external',external,flush=True)
        return max(internal,external)
    assert t[3][7] is None and t[3][8] is not None
    results=[]
    # Induct on the first missed rearm. Count backwards over preceding
    # PWM handlers whose RETI overlaps the next visible B. For j=0/1
    # there is no older B carry at the selected origin. For j=2 allow
    # another B already executing. Through all j+1 flags B is either
    # pending or executing nonnested, so no new lower vector can win.
    # A mandatory instruction after RETI is charged to its caller.
    for j in range(3):
        span=4031+4096*j
        prev=low+pwm(j)
        if j==2:
            prev=max(prev,pwm(3))
        upper=cover(span,j+1,prev+ENTRY+phase['bodyThroughOcr0bWriteUpperCycles'],not j)
        results.append(upper-4096*j)
    # With this chronology, at most four new B flags in <16384 clocks,
    # one old flag and one old B still running. Include a lower OR
    # an already acknowledged previous OVF still completing. Allow
    # 64 cycles for visibility and the whole entry up to acknowledgement.
    upper=cover(16383,7,64+ENTRY+low+pwm(6))
    print(board,'PWM',results,'OVF',upper, 'releaseProof=False',flush=True)
    assert max(results)<4032 and upper<16384


def controls():
    """Compare max-plus assembly against explicit short path products."""
    from itertools import product
    for arbitrary in ([10,14,17,18,19,21,30],[2]*7):
        start, end = [2,3,7,8,8,10,12], [5,6,6,9,10,10,11]
        whole = [None,None,6,7,8,10,11]
        for k in range(7):
            for entry in (0,10):
                best = arbitrary[k]+entry
                for m in range(1+k//2):
                    for budgets in product(range(k+1),repeat=m+2):
                        if sum(budgets)>k or any(v<2 for v in budgets[1:-1]):
                            continue
                        value = start[budgets[-1]]+end[budgets[0]]+(m+2)*entry
                        best=max(best,value+sum(whole[v] for v in budgets[1:-1]))
                assert compose((arbitrary,start,end,whole),k,entry)==(best,2+k//2)
    try:
        compose((arbitrary,start,end,[0]*7),5,0)
    except AssertionError:
        pass
    else:
        raise AssertionError('unbounded complete path accepted')


def main(path,root,chosen):
    controls()
    sys.path.insert(0,str(root/'tools/task0034'))
    src=runpy.run_path(str(root/'tools/task0034/irq-mask-cfg.py'))
    assert sha256(path.read_bytes()).hexdigest()==DIGEST
    with ZipFile(path) as z:
        a,irq,e=[json.loads(z.read(x+'.json')) for x in ('a73-linked','task0032/irq-cpu','task0032/advance-service')]
        assert a['merge']==irq['testedMerge']==e['testedMerge']==SHA
        assert not a['archiveFailures']
        for board in chosen:
            assert board in BOARDS
            q=irq['boards'][board]
            row=a['boards'][board]
            advance=e['boards'][board]
            assert sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()==row['hashes']['build/Repetier.ino.elf']==advance['elfSha256']==q['17']['conditionalOwnCpuBudget']['elfSha256']
            # Observe the existing exact vector graph at the self-mask check.
            # Retain that check and require the archived graph and gate data.
            globals_=src['inventory'].__globals__
            original=globals_['timer1_exclusion']
            result=[]
            def inspect(graph,entry,ins):
                verified=original(graph,entry,ins)
                assert verified==q['17']['selfMask']
                result.append(curves(z,board,graph,entry,ins,src,q['17']))
                return verified
            try:
                globals_['timer1_exclusion']=inspect
                src['inventory'](z,board)
            finally:
                globals_['timer1_exclusion']=original
            (t,arms),=result
            check(board,q,row['foregroundMask'],advance,t,arms)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:] or BOARDS)
