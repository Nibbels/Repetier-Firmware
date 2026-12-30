"""X44 #2995. N15 acceleration limit, reuse and third E booking, X488 through X912."""
from functools import partial
from math import isqrt
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxsecondx as p

s,w,x,e = p.s,p.w,p.x,p.e
FIRST,BOOK,LAST = 488,702,912
MAX,D = 14939,p.D
KINDS = ('limit','steady','plain','old','new')


def period(k):
    if type(k) is not int or not FIRST<=k<=LAST:
        raise ValueError('Expected N15 steps 488 through 912')
    return 31999999//(min(MAX,isqrt(D*k))+MAX)+1


def trajectory(slot=s.SLOT):
    prior = p.trajectory(slot)
    assert prior['through']==FIRST-1 and prior['last']==1072
    assert (isqrt(487*D),isqrt(488*D))==(14920,14936)
    assert FIRST*D<MAX**2<(FIRST+1)*D and 1402-LAST==490
    phase = prior['phase']
    for k in range(FIRST,LAST+1):
        assert period(k)==1072 and 1402-k>489
        phase -= 4
        assert (phase<0)==(k==BOOK)
        if phase<0:
            phase += 1402
        assert phase==(-4*k)%1402 and 1432-k>0
    return dict(first=FIRST,reuse=490,through=LAST,booking=BOOK,period=period(FIRST),phase=phase)


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0x2cdfa,'cp r4, r12','cpc r5, r13','cpc r6, r14','cpc r7, r15','brcc .+4',
        'movw r14, r6','movw r12, r4')
    row(0x2ce18,'cp r24, r12','cpc r25, r13','cpc r26, r14','cpc r27, r15','brne .+98',
        'lds r10, 0x06ab','lds r11, 0x06ac')
    row(0x2ce84,'cp r4, r12','cpc r5, r13','cpc r6, r14','cpc r7, r15','breq .-100')
    row(0x2dcee,'lds r24, 0x0796','lds r25, 0x0797','cp r24, r14','cpc r25, r15','breq .+2')
    row(0x2dd16,'cp r24, r20','cpc r25, r21','cpc r26, r22','cpc r27, r23','brcs .+44')
    row(0x2dd4c,'ldd r24, y+2','cpi r24, 0x02','brcs .+2')
    row(0x2dd54,'lds r24, 0x0356','lds r25, 0x0357','lds r18, 0x0790','lds r19, 0x0791',
        'cp r24, r18','cpc r25, r19','breq .+2')
    row(0x2dd6c,'call 0x30e54','cpse r24, r1','rjmp .-954','movw r18, r14','movw r26, r14',
        'call 0x3bc44',*(f'lds r{8+i}, 0x{0x6a3+i:04x}' for i in range(4)),
        'cp r8, r22','cpc r9, r23','cpc r10, r24','cpc r11, r25','breq .+2')
    row(0x2dd98,*(f'lds r{22+i}, 0x{0x221+i:04x}' for i in range(4)))


def restrict(graph,kind,long):
    if kind not in KINDS or type(long) is not bool:
        raise ValueError('Unknown cruise path')
    booking = kind in ('old','new')
    rules = x.gates(booking,long)
    if booking:
        rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind=='old' else 0x2ee1c,
                      0x2ee36:0x2ee68})
    else:
        del rules[0xe7ae]
    if kind in ('limit','steady'):
        rules.update({0x2ce02:0x2ce04,0x2ce20:0x2ce84 if kind=='limit' else 0x2ce22,
                      0x2ce8c:0x2ce2a,0x2ca5a:0x2ca5e})
    else:
        rules.update({0x2dcea:0x2dcee,0x2dcfa:0x2dcfe,0x2dd1e:0x2dd4c,0x2dd50:0x2dd54,
                      0x2dd68:0x2dd6c,0x2dd70:0x2dd74,0x2dd94:0x2dd98})
    view = nx.subgraph_view(graph,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    g = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in g if not g[u]}=={w.END} and nx.is_directed_acyclic_graph(g)
    points = {u[0] for u in g}
    assert not points&{0x2ee0c,0x2ee88,0x311e8,0x3127a,0x31480,0x2d972,0xe818,0x2d236,
                       0x2aad0,0x2ce8e,0x2ca5c,0x2dd20}
    assert (0x2ee6a in points)==(kind=='new')
    if booking:
        assert not {0xe7b2,0x2edf8,0x2ee38}&points
        for pc in (0x2d450,0x2d45a,0x2edf6,0x2ee10,0x2ee12,e.START,0x2d494):
            p.one(g,pc)
    else:
        assert {0xe7b0,0xe7b4,0xe7ba}<=points and not {0x2d450,e.START}&points
    if kind in ('limit','steady'):
        assert 0x2dd98 not in points
        path = (0x2d9bc,0x2cc84,0x2cde2,0x2ce04,0x2ce84 if kind=='limit' else 0x2ce22,0x2ca5e,0x2ce62)
    else:
        assert not points&{0x2cc84,0x2ce62}
        path = (0x2dcee,0x2dd4c,0x2dd6c,0x2dd78,0x2dd98)
    for pc in (0x31490,0x2d244,0x2d2cc,0x2d32c,0x2d65e,0x2d694,0x2d960,
               0x2dcde,0x2d9c0,0xe8f4)+path:
        p.one(g,pc)
    return g


def measure(g,op,cost,long,kind):
    if kind not in ('old','new'):
        return p.measure(g,op,cost,long,'plain')
    curve = x.measure(g,op,cost,long)
    opens = w.guaranteed(g,list(nx.topological_sort(g)),op)
    sample,arm,opening = (p.one(g,pc) for pc in (0x2ee12,e.START,0x2d5c0))
    assert opening in opens
    assert not opens&nx.descendants(g,p.one(g,0x2d32c))&nx.ancestors(g,opening)
    def span(u,v):
        area = (nx.descendants(g,u)|{u})&(nx.ancestors(g,v)|{v})
        return (nx.shortest_path_length(g,u,v,weight='weight'),
                nx.dag_longest_path_length(g.subgraph(area)))
    def prefix(v,extra=0):
        return [w.ADMIT+n+extra for n in span(w.START,v)]
    d = 9 if kind=='old' else 27
    assert span(sample,arm)==(d-2,d-2)
    return dict(**curve,sample=prefix(sample),read=prefix(sample,1),arm=prefix(arm,2),firstOpen=prefix(opening),
                afterSample=span(sample,w.END)[1]+w.RETI,afterArm=span(arm,w.END)[1]+w.RETI-2,
                toOpen=[n-2 for n in span(arm,opening)])


def linked(root,archive,sources):
    if not __debug__:
        raise ValueError('Assertions required')
    files = w.job.sense.sources(sources)
    x.profile(files)
    e.profile(files)
    w.job.mesh.ordered(files,'StepExecutor.cpp','const bool reuse=completedRate && queuedRate==completedRate',
        '&& completedRate==queuedCadencePeriod','uint32_t(move->stepsRemaining)>clock.steps',
        '&& queuedCadenceScale==','&& !queuedBrakeRequested()','&& clock.ticks==uint32_t(completedRate)*completedRate;',
        'reuse ? stepIntervalTicks : armQueuedEnergy(*move);','queuedRate=completedRate;')
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    def cost(u,z):
        return edge_cycles(ins,irq['cost'],irq['target'],u[:2],z[:2])
    w.anchors(ins)
    s.z.anchors(ins)
    s.anchors(ins)
    x.ax.anchors(ins,irq)
    x.anchors(ins)
    p.anchors(ins)
    anchors(ins)
    w.fault.reject_changes(anchors,ins,{0x2ce02:'.+2',0x2dd1e:'.+42',0x2dd98:'r22, 0x0222'})
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = w.batch.a.tx.w.cold_boot.linked.Image(archive,w.batch.a.tx.w.image.BOARD)
    graph,_ = w.work.phase.irq_graph(code,17)
    assert w.batch.timer(code,ins,irq)['prefix']==1943
    groups = {}
    for kind in KINDS:
        for long in (True,False):
            g = restrict(graph,kind,long)
            groups[p.key(kind,long)] = g,measure(g,op,cost,long,kind)
    validate(img,groups,cost)
    return {k:curve for k,(_,curve) in groups.items()},braking(files,img)


def first_drop(exit_rate):
    """First completed step preparing strictly less than MAX squared, if any."""
    if type(exit_rate) is not int or not 0<=exit_rate<=MAX:
        raise ValueError('Expected effective exit rate in [0,14939]')
    difference = MAX**2-exit_rate**2
    return 1402-(difference+D-1)//D if difference else None


def tail_period(k,exit_rate):
    """Kinematics only. No extension of the CPU graph beyond X912."""
    if type(k) is not int or not LAST<k<1402:
        raise ValueError('Expected X913 through X1401')
    first_drop(exit_rate)
    def rate(step):
        return isqrt(min(MAX**2,exit_rate**2+(1402-step)*D))
    return 31999999//(rate(k)+rate(k+1))+1


def braking(files,img):
    w.job.mesh.ordered(files,'StepExecutor.cpp','if (!grid) return uint32_t(exit)*exit;',
        'queuedOnRamp=false;', 'queuedExitEnergy=reserveQueuedExit(move);',
        'const uint32_t left=uint32_t(move.stepsRemaining-1);',
        'left>=clock.steps ? UINT32_MAX : queuedExitEnergy+drop*left;',
        'PreparedQueuedProfile::boundedReducedEnergy(clock.ticks,drop,cap,',
        'if (end==cap && clock.steps && clock.steps!=UINT32_MAX && cap!=UINT32_MAX)',
        'queuedOnRamp=true;', 'if (queuedOnRamp) {',
        'end=clock.ticks-(move.lookahead.accelerationPrim<<1);')
    assert (31999999//1072+1,31999999//1071)==(29851,29878)
    for r in range(MAX+1):
        k = first_drop(r)
        if k is None:
            assert r==MAX
        else:
            assert LAST<k<1402 and r*r+D*(1401-k)<MAX**2<=r*r+D*(1402-k)
        assert tail_period(913,r)==tail_period(914,r)==1072
        assert tail_period(915,r)==1072+(r<614)
    for r in (0,298,299,300,613,614,987,14938,14939):
        cpu = seed(img,x.CASES[0],0,0,LAST+1)
        cpu.put(0x792,r*r,4)
        cpu.put(s.B+56,r,2)
        for k in range(LAST+1,917):
            cpu.vector(17)
            cap = r*r+(1401-k)*D
            assert cpu.get(0x6a3,4)==min(MAX**2,cap)
            assert cpu.get(0x6ab,2)==isqrt(min(MAX**2,cap))
            assert cpu.get(0x78f)==(cap<=MAX**2)
            assert cpu.get(0x221,4)==tail_period(k,r)
    return dict(earliest=first_drop(0),lastFixed=914,minimumExitFor915=614)


def seed(img,case,distance,offset,k=FIRST):
    cpu = p.seed(img,case,distance,offset)
    assert k in (FIRST,LAST+1)
    for a,v,n in ((0x88,1693,2),(0x221,1072,4),(0x694,(-4*(k-1))%1402,4),
            (0x6a3,min(k*D,MAX**2),4),(0x6ab,min(isqrt(k*D),MAX),2),
            (0x78c,min(isqrt((k-1)*D),MAX),2),(0xa35,0,2),(0xa3e,0,4),(0xa42,1,1),
            (0xa46,1433-k,4),(0xa4e,1433-k,4),(s.B+60,1403-k,4)):
        cpu.put(a,v,n)
    assert not cpu.get(0x78f) and cpu.get(0x6a7,4)==489
    assert cpu.state()==(0,0,0,0,1,0,5)
    return cpu


def validate(img,groups,cost):
    hits,gate = set(),set()
    for case,distance in zip(x.CASES,(0,1,255),strict=True):
        for offset in (0,1600):
            cpu = seed(img,case,distance,offset)
            assert cpu.get(0x792,4)==case[0]**2
            # Deliberately allow an outstanding A sequence on entry.
            jobs = []
            if distance:
                cpu.put(0x6e,7)
                cpu.put(0xa35,2,2)
                cpu.put(0xa42,0)
                cpu.put(0xa3e,36*(distance==1),4)
                jobs = e.chain(True,distance)[1]
            for k in range(FIRST,LAST+1):
                if k==BOOK:
                    assert not jobs and cpu.state()==(0,0,0,0,1,0,5)
                    cpu.put(0x46,255)
                    cpu.put(0x47,(255+distance)%256)
                cpu.put(0x35,2*int(k%2==0))
                before = cpu.state()
                cpu.vector(17)
                pcs = {pc:t for pc,t,_ in cpu.trace}
                target = offset+pcs[0x2d694]+1+period(k)
                long = target>=3000
                kind = 'limit' if k==488 else 'steady' if k==489 else 'plain'
                if k==BOOK:
                    kind = 'old' if distance<2 else 'new'
                name = p.key(kind,long)
                hits.add(name)
                g,curve = groups[name]
                p.verify(cpu,g,curve,cost)
                probe = pcs[0xe83c if long else 0xe8fa]
                limit = offset+probe+1+(128 if long else 160)
                assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
                assert cpu.get(0x6a3,4)==MAX**2 and cpu.get(0x6ab,2)==MAX and not cpu.get(0x78f)
                assert cpu.get(0x78c,2)==(14936 if k==FIRST else MAX) and cpu.get(0x221,4)==1072
                assert (0x2dd98 in pcs)==(k>=490) and (0x2ce62 in pcs)==(k<490)
                assert cpu.get(0x688,4)==701 and cpu.get(0x694,4)==(-4*k)%1402
                assert cpu.get(0xa4e,4)==cpu.get(0xa46,4)==1432-k and cpu.get(s.B+60,4)==1402-k
                if k==BOOK:
                    d,jobs = e.chain(False,distance)
                    t = pcs[0x2ee12]
                    assert cpu.samples==[t+1] and pcs[e.START]+2-t==(9 if d<2 else 27)
                    assert 79<=pcs[0x2d5c0]-pcs[e.START]-2<=87
                    assert cpu.state()==(1,0,0,0,1,0,7) and cpu.get(0x47)==(255+d)%256
                else:
                    gate.update(set(pcs)&{0xe7b0,0xe7b4,0xe7ba})
                    assert before==cpu.state() and e.START not in pcs
                    if jobs:
                        cpu.vector(21)
                        assert cpu.cy-2==e.A[jobs.pop(0)][2]
            assert not jobs and cpu.state()==(0,0,0,0,1,0,5)
    assert gate=={0xe7b0,0xe7b4,0xe7ba} and hits==set(groups)


def run(root,archive,sources):
    paths,brake = linked(root,archive,sources)
    return dict(build=2995,motion=trajectory(),paths=paths,braking=brake,
                cases=len(x.CASES)*2*(LAST-FIRST+1),conditional=True,releaseProof=False,
                physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXCRUISEX',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
