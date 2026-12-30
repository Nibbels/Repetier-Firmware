"""X44 #2995. All five initial V2 credits, including TX during warmup."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxv2 as v, wait_rxarm as arm, wait_rxnull as null

w,batch,h = v.w,v.w.batch,v.h
N = 5*v.COUNT
FIRST_MOVE = v.FIRST+(v.COUNT-1)*v.FRAME
END = v.FIRST+(N-1)*v.FRAME+v.poll.LIMIT


def anchors(ins):
    arm.anchors(ins)
    op = partial(w.fault.dms.axes.op,ins)
    assert [op(p) for p in (0xe93e,0xe942,0xe944,0xe618,0xe61c)]==[
        ('lds','r24, 0x006f'),('ori','r24, 0x02'),('rjmp','.-814'),
        ('sts','0x006f, r24'),('rjmp','.+72')]
    assert [op(p) for p in range(0xe824,0xe82e,2)]==[
        ('cp','r22, r1'),('cpc','r23, r1'),('cpc','r24, r1'),
        ('cpc','r25, r1'),('breq','.+12')]
    assert batch.marker.writes(op,ins,0x6f)=={0xe618,0xe786,0x359f2,0x3615c,0x36178,0x36e7e}
    assert not batch.marker.writes(op,ins,0x36)
    assert {p for p in ins if op(p)[0] in ('sbi','cbi','out')
            and op(p)[1].startswith('0x16,')}=={0x35a0c}
    for j in range(4):
        assert batch.marker.writes(op,ins,batch.WAIT+j)=={
            p+4*j for p in (0xe646,0xe76a,0xe92e,0x2741c)}


def idle(img):
    # Execute through OCIE1A re-enable. Full-width carry at all clamp edges.
    cases = 0
    for phase in (0,1,2871,2872,2873,65407,65408,65535):
        for pending in (False,True):
            cpu = batch.Piece(img)
            cpu.put(0x84,phase,2)
            cpu.put(0x36,2*pending)
            cpu.put(0x46a,0,4)
            cpu.put(0x46e,0,4)
            cpu.put(batch.WAIT,0x12345678,4)
            cpu.part(0xecda,0xe61c)
            assert {0xe802,0x30f90,0xe82c,0xe862,0xe92e,0xe618}<=set(cpu.steps)
            assert cpu.get(0x88,2)==max(3000,(phase+128)%65536)
            assert cpu.get(batch.WAIT,4)==3001*pending and cpu.get(0x6f)&2
            cases += 1
    return cases


def linked(root,archive,sources):
    files = w.job.sense.sources(sources)
    batch.profile(files)
    w.job.sense.writes(files)
    w.job.sense.anchors(files)
    p = w.job.profile()
    assert w.job.local.targets(p,(1432,1432),(0,0),(256,256),live=(0,0))==(0,0)
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    batch.idle((None,g,r,c),img,ins)
    w.anchors(ins)
    batch.anchors(ins)
    v.settled.anchors(ins)
    v.entry.anchors(ins,irq)
    anchors(ins)
    w.fault.reject_changes(anchors,ins,{0xe942:'r24, 0x04',0xe618:'0x006e, r24',0xe828:'r23, r1'})
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    assert batch.timer(code,ins,irq)['prefix']==1943
    timer,_ = w.work.phase.irq_graph(code,17)
    paths = {}
    for key in w.CASES:
        base = w.restrict(timer,w.BASE,key)
        view = nx.subgraph_view(base,filter_edge=lambda u,z:v.ZERO.get(u[0],z[0])==z[0])
        graph = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
        assert {u for u in graph if not graph[u]}=={w.END}
        assert not {0x311e8,0x3127a,0x30fb0,w.work.ARM}&{u[0] for u in graph}
        paths[key] = w.curves(graph,op,cost)
    assert [p['nodes'] for p in paths.values()]==[562,599,568,672]
    return paths,idle(img)


def latency(paths,m,forced=True):
    """Own cycles until selection. An actual foreground displacement excludes
    the immediate return to a positive wait after a settled idle decision."""
    if type(m) is not int or not 0<=m<=4:
        raise ValueError('At most two earlier RX, one B and one overflow')
    best = 0
    for key,prior in paths.items():
        assert prior['minimum']>m
        best = max(best,prior['old'][m])
        for i in range(m+1):
            for j in range(m-i+1):
                for nxt,row in paths.items():
                    if forced and j and key=='idle' and nxt=='resume':
                        continue
                    best = max(best,prior['ret'][i]+null.CURVE[j]+row['fresh'][m-i-j])
    return best


def block(paths,tx=h.TX,forced=True):
    if type(tx) is not int or not h.TX<=tx<=84:
        raise ValueError('Expected the entire previous TX service')
    # One uninterrupted host block. Retain groups crossing packet boundaries.
    # Charge a whole UART service even where no such tail is possible.
    span = END-FIRST_MOVE
    assert batch.retirements(span)==2<batch.slots.WARM
    prices = [latency(paths,m,forced) for m in range(5)]
    def charge(timer,m,tail):
        return tx+prices[m]
    with patch.multiple(v,END=END,COUNT=N,latency=charge):
        flags = v.flags()
        assert len(flags)==25 and max(row[2] for row in flags)==355
        rows = [[v.window(paths,k,n,0,True) for k in range(N-n+1)] for n in range(1,4)]
    ages = [max(row[j-i][0]-i*v.FRAME for i,row in enumerate(rows) if i<=j) for j in range(N)]
    return dict(prices=prices,span=span,byRun=[max(t for t,_ in row) for row in rows],
                open=[[i+n for i,(t,bound) in enumerate(row) if t>bound] for n,row in enumerate(rows,1)],
                packetMax=[max(ages[k:k+22]) for k in range(0,N,22)],cases=sum(map(len,rows)))


def run(root,archive,sources,traces,extra):
    if not __debug__:
        raise ValueError('Assertions required')
    h.host.methods()
    grant = h.host.exercise()
    assert grant['granted']==5 and [len(p) for p in h.host.credit.host().packets[:5]]==[22]*5
    with patch.object(v,'END',END):
        cuts = [v.seed(h.host.actual.load(traces/f'pause-{ms}.json',pin),
                       h.host.actual.load(extra/f't5-{ms}.json',v.tick.lease.PINS[ms]))
                for ms,(pin,_) in h.host.actual.PINS.items()]
    assert len(cuts)==4 and all(c==cuts[0] for c in cuts)
    assert null.CURVE==(284,286,316,317,321,323,325)
    paths,probes = linked(root,archive,sources)
    pre = v.prior(v.merge([paths[k] for k in ('idle','resume')]))
    assert pre['tail']==0
    direct = block(paths)
    assert not any(direct['open'])
    return dict(build=2995,seed=cuts[0],firstMove=FIRST_MOVE,end=END,probes=probes,paths=paths,
                direct=direct,independent=block(paths,forced=False),conditional=True,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXNEXT',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
