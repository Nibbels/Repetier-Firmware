"""Count E timer restart attempts on unrestricted linked T1 paths.

No queue landmark filter. Assume continuously pending enabled overflow,
no outside E writers, bounded T1 count or the triple condition, normal
clock/ABI/control flow and the timer-carry check's five B allowance.
The diagnostic counts even unsuccessful startTimer calls.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

from irq_response_cover import endpoint_path_budget


def transitions(z,board,src,graph,root,ins,t1,blocked,arm,limit):
    # Classify complete T1 calls on the full graph, not by whether the
    # marker happens to lie inside the part visible to the target IRQ.
    old=runpy.run_path(str(Path(__file__).with_name('task0032-arrival-cover.py')))
    moving,_=old['curves'](z,board,graph,root,ins,src,t1)
    gate=t1['pendingAdvanceGate']
    enter=int(gate['idleCorrectionAdmissionGate'],16)
    leave=int(gate['idleCorrectionReturnGate'],16)
    assert enter<leave and ins[enter][1]==ins[leave][1]=='sei'
    def minimum(t):
        return next(i for i,v in enumerate(t[3]) if v is not None)
    idle,_=old['paths'](graph,root,ins,blocked,{enter},arm,src['cost'])
    moving_min,idle_min=minimum(moving),minimum(idle)
    # First crossing: before either a 5th T1 or 13th A, <=12 A and
    # <=5 B allow <=19 T1 opens. A 5th T1 would require three COMPLETE
    # interior invocations by self-exclusion. The first and last may
    # have any owner, as may a single invocation spanning the window.
    # It suffices that every three consecutive complete interior paths
    # spend >=20 opens in total. This is a sufficient condition only.
    print('TRANSITION',board,'queue/idle minimum opens',moving_min,idle_min,
          'triple required',limit+1,'releaseProof=False',flush=True)
    assert 3*min(moving_min,idle_min)>limit
    assert t1['cumulativeAdmission']['endpointPathClocks']['completeInvocation'][0] is not None


def count(z,board,src,graph,root,ins,t1,tail):
    from foreground_open_budget import path_bounds
    assert all(ins[x[0]][1]=='reti' for x in graph if not graph.out_degree(x))
    blocked=src['admission_blocked_states'](graph,ins)
    stored=t1['cumulativeAdmission']
    assert len(graph)==stored['states'] and len(blocked)==stored['blockedStates']
    symbols=z.read(board+'/symbols.txt').decode().splitlines()
    arm,=[int(line.split()[0],16) for line in symbols if ' ExtrusionOutput::startTimer(' in line]
    index={x:i for i,x in enumerate(graph)}
    edges=[[index[y] for y in graph.successors(x)] for x in index]
    closed=[x in blocked for x in index]
    charges=[int(x[0]==arm) for x in index]
    assert sum(charges)>0
    # Immediately before a hypothetical 13th intersecting A, only the
    # earlier twelve can have purchased open T1 instructions. Add five B,
    # an initial interrupted instruction and a lower carry as in the
    # existing joint admission bound. No T1 can return into another T1.
    limit=12+5+2
    anypart,prefix=path_bounds(edges,closed,charges,limit,root=index[root])
    suffix,full=path_bounds(edges,closed,charges,limit,root=index[root],return_only=True)
    by_count=[endpoint_path_budget(*map(tuple,(anypart,prefix,suffix,full)),n,limit,0)[-1]
              for n in range(1,5)]
    print('ARMS',board,hex(arm),'at',limit,'opens',by_count,
          'any,prefix,suffix,whole',[x[-1] for x in (anypart,prefix,suffix,full)],
          'releaseProof=False',flush=True)
    # A short gap between fresh A selections needs a new Timer1 start.
    # Require fixed 36..254 tick E period and no inherited short chunk.
    # After STEP/DIR or a long cooldown the +1 offset and next-edge
    # compare leave at least 36*64 clocks. Otherwise COMPA disarms.
    # Count one carry and the first fresh A separately. Between fresh
    # selections even a disarm costs at least a complete A body.
    advance=json.loads(z.read('task0032/advance-service.json'))['boards'][board]
    assert advance['elapsedArrivalSourceReview']['reviewed']
    assert advance['flagToRearmOrDisarmUpperCycles']<advance['flagToNextUnchangedEqualityCycles']
    assert max(r['readThroughClearUpperCycles'] for r in advance['linkedComparePaths'])<64
    short=advance['minimumOwnBodyCycles']
    assert short==97 and 7*2304+3*short>16383
    def required(e):
        gaps=e-2
        return min(r for r in range(gaps+1) if r*short+(gaps-r)*2304<=16383)
    assert (required(12),required(13))==(4,5)
    assert by_count[-1]<=4  # excludes the first 13th selection

    # For 12 A, every feasible T1 history must include >=4 starts. Add
    # a bonus B per attempted start in the graph and subtract 4*B AFTER
    # maximizing over paths and shared open-instruction allocations.
    # This upper-bounds every eligible path even if some starts fail.
    ref=runpy.run_path(str(Path(__file__).with_name('task0032-timer-carry.py')))
    peak,(fixed,shared,fg),periodic=ref['check'](z,board)
    assert shared['timer1OpenInstructionsUpper']==limit and shared['openInstructionsUpper']==limit+4
    bonus=20000
    weights=[src['cost'](ins[x[0]][1])+bonus*int(x[0]==arm) for x in index]
    anypart,prefix=path_bounds(edges,closed,weights,limit,root=index[root])
    suffix,full=path_bounds(edges,closed,weights,limit,root=index[root],return_only=True)
    t1work=endpoint_path_budget(*map(tuple,(anypart,prefix,suffix,full)),4,limit,10)
    combined=max(t1work[i]+fg[limit+4-i] for i in range(limit+1))-4*bonus
    twelve=fixed+min(combined,shared['combinedOwnUpperCycles'])
    print('DERIVED',board,'A<=12','12th charge',twelve,'max',max(peak,twelve),
          'releaseProof=False',flush=True)
    assert max(peak,twelve)<16384
    transitions(z,board,src,graph,root,ins,t1,blocked,arm,limit)
    waits=runpy.run_path(str(Path(__file__).with_name('task0032-timer-waits.py')))
    paths=runpy.run_path(str(Path(__file__).with_name('task0032-arrival-cover.py')))['paths']
    curves,parts=waits['classes'](z,board,src,graph,root,ins,t1,blocked,arm,paths,tail)
    q=json.loads(z.read('task0032/irq-cpu.json'))['boards'][board]
    waits['check'](board,q,curves,(fixed,shared,fg),periodic)
    rearm=runpy.run_path(str(Path(__file__).with_name('task0032-wait-pwm.py')))
    rearm['check'](board,q,curves,parts,fg,periodic,waits)
    return parts


def run(archive,accepted,board):
    sys.path.insert(0,str(accepted/'tools/task0034'))
    src=runpy.run_path(str(accepted/'tools/task0034/irq-mask-cfg.py'))
    assert sha256(archive.read_bytes()).hexdigest()==os.environ['ZIP_SHA']
    with ZipFile(archive) as z:
        irq=json.loads(z.read('task0032/irq-cpu.json'))
        assert irq['testedMerge']==os.environ['TARGET_SHA']
        t1=irq['boards'][board]['17']
        assert sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()==t1['conditionalOwnCpuBudget']['elfSha256']
        namespace=src['inventory'].__globals__
        original=namespace['timer1_exclusion']
        old_pwm=namespace['event_costs']
        edges=runpy.run_path(str(Path(__file__).with_name('task0032-wait-edges.py')))
        q=irq['boards'][board]
        events=runpy.run_path(str(Path(__file__).with_name('task0032-wait-events.py')))
        stream=runpy.run_path(str(Path(__file__).with_name('task0032-wait-stream.py')))
        profile,services={},{}
        heads={int(r[0],16):int(r[3].split('_')[-1])
               for r in (line.split() for line in z.read(board+'/symbols.txt').decode().splitlines())
               if len(r)==4 and r[3] in ('__vector_21','__vector_26')}
        old_blocked=namespace['admission_blocked_states']
        def capture(graph,ins):
            root=next(iter(graph))
            if root[0] in heads:
                v=heads[root[0]]
                services[v]=stream['service'](graph,root,ins,src['cost'],src['target'],q[str(v)],v)
            return old_blocked(graph,ins)
        result=[]
        pwms=[]
        tables=[]
        carries=[]
        def inspect_tail(z,b,g,root,ins,cost,target,before,wait,poll,blocked):
            body=edges['tail'](z,b,g,root,ins,cost,target,before,wait,poll,blocked)
            if poll==1280:
                carry=runpy.run_path(str(Path(__file__).with_name('task0032-wait-carry.py')))
                carries.append((carry['check'],carry['resume'](g,ins,cost,target,wait,blocked)))
            return body
        def inspect_pwm(z,p,g,root,ins,labels,cost,target):
            event=old_pwm(z,p,g,root,ins,labels,cost,target)
            assert len(g)==q['22']['states']
            assert json.loads(json.dumps(event))==q['22']['eventCostDiagnostic']
            pwms.append(edges['pwm'](z,board,g,root,ins,cost,target,event))
            tables.append(events['costs'](z,board,g,root,ins,cost,target,q['22'],
                                          stream=stream,profile=profile))
            return event
        def inspect(graph,root,ins):
            verified=original(graph,root,ins)
            assert verified==t1['selfMask']
            result.append(count(z,board,src,graph,root,ins,t1,inspect_tail))
            return verified
        namespace['timer1_exclusion']=inspect
        namespace['event_costs']=inspect_pwm
        namespace['admission_blocked_states']=capture
        try:
            src['inventory'](z,board,constant_pwm=True)
        finally:
            namespace['timer1_exclusion']=original
            namespace['event_costs']=old_pwm
            namespace['admission_blocked_states']=old_blocked
        assert len(result)==len(pwms)==len(tables)==1
        rx=runpy.run_path(str(Path(__file__).with_name('task0032-wait-rx.py')))
        assert max(tables[0][2][m] for m in (0,8))==pwms[0]
        rx['check'](z,board,q,result[0],pwms[0],tables[0],events['fifo'])
        stream['check'](z,board,q,tables[0],profile,services,result[0])
        if result[0]['etail_poll']==1280:
            (check,resume),=carries
            check(z,board,q,result[0],tables[0],events['sample_limits'],rx['open_tail'],resume)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    archive,accepted,board=sys.argv[1:]
    run(Path(archive),Path(accepted),board)
