"""X44 #2995. Productive, uncompensated N15 X steps before the second E booking."""
from functools import partial
from math import isqrt
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwakesuccess as s, wait_activepath as ax, wait_rxv2 as v

w,f = s.w,s.f
CASES = ((987,0,0,3),(0,128,0xffffff,7),(14939,0,0xffffff-3200,7))
LIMIT = 350


def checked_sample(check,meta,mem,regs):
    original = s.checked_sample(check,meta,mem,regs)
    # Position before activation, no E debt or direction, Advance active, E0 not awake yet.
    for addr,n,x in ((0x345,2,0),(0x352,4,0x3f800000),(0x356,2,0),(0x6b1,4,35047),
                     (0xa46,8,1432),(0xa4e,8,1432),(0x462,4,256),(0xa66,4,0),(0x466,4,0),
                     (0xa3a,4,36),(0xa42,4,0x04010000),(0x7da,8,0)):
        if int.from_bytes(mem[addr:addr+n],'little')!=x:
            raise ValueError(f'Unexpected preparation at {addr:#x}')
    return dict(**original,xy=[1432,0],z=256,scale=0,ratio=0,eDirection=0,advance=True)


def replay(*args):
    with patch.object(s.origin,'sample',side_effect=partial(checked_sample,s.origin.sample)):
        return s.origin.replay(*args)


def profile(files):
    s.origin.profile(files)
    w.job.anchors(files)
    order = partial(w.job.mesh.ordered,files)
    order('StepExecutor.h','value[2] = primarySteps >> 1;', 'value[3] = 0;',
          'bool advanceQueued(', 'int32_t next = value[axis] - delta;',
          'const bool pulse = next < 0;', 'if (pulse)', 'next += primarySteps;')
    order('StepExecutor.cpp','errors.advanceQueued(E_AXIS,','Printer::extrusionOutput.addSteps(dir);',
          'Printer::extrusionCompensation.addBaseStep(forward)','errors.advanceQueued(X_AXIS,',
          'Printer::startXStep(dir);','move->primaryAxis==X_AXIS) primaryAnchor=TCNT1;',
          'updateAdvanceSteps(*move,completedRate);','const bool reuse=completedRate && queuedRate==completedRate',
          'const uint32_t delay=reuse ? stepIntervalTicks : armQueuedEnergy(*move);',
          'queuedRate=completedRate;', 'return delay+directAnchor;')
    order('ExtrusionOutput.h','pendingSteps_ = pending;', 'armTimer(pending);',
          'int16_t steps=int16_t(q >> 16);', 'steps<leadSteps_', 'setLeadSteps(steps);',
          'if (difference)', 'addSteps(difference);',
          'return !advanceEnabled_ || pending >= 2 || pending <= -2 || draining_;')
    order('HAL.cpp','void ExtrusionOutput::startTimer(',
          'if (direction_ != direction && !canChangeDirection(pending))','return;',
          'TIFR0 = _BV(OCF0A);')
    order('BedCompensation.h','if (z <= geometry.fadeStartSteps)',
          'return {bedDepth + (z == 0 ? zeroZClearanceSteps : 0), 0.0f};')
    order('BedMesh.cpp','ExtrusionCompensation::prepareRatio(result.extraExtrusionPerStep)',
          'Printer::extrusionCompensation.publishRatio(ratio);')
    order('ExtrusionCompensation.h','if (!(ratio > 0.0f))','return 0;',
          'bool addBaseStep(', 'if (ratio == 0)', 'return false;')
    order('DigitCompensation.h','publishIntervalScale(feedrateFactor_ == 1.0f || !bedCompensation',
          '? 0 :', 'if (profile_.speedPercent)', 'feedrateFactor_ = 1.0f;')
    xs = w.job.moves()
    assert xs[:2]==(1432,30) and w.job.Z==256
    assert set(w.job.heights(w.job.profile(),xs[:2]))=={0}


def period(k):
    """Unclamped ticks to add to the primary anchor, indexed by the completed X step."""
    if type(k) is not int or not 1<=k<=LIMIT:
        raise ValueError('Expected N15 steps 1 through 350')
    d = isqrt(457140*k)+isqrt(457140*(k+1))
    return 31999999//d+1


def trajectory(slot=s.SLOT):
    assert s.period(slot)==47338
    n,delta,drop,maximum,lead = (int.from_bytes(slot[a:a+b],'little')
        for a,b in ((4,4),(16,4),(48,4),(52,2),(58,2)))
    drop *= 2
    assert (n,delta,drop,maximum,lead)==(1402,4,457140,14939,3)
    assert maximum*lead<65536
    e,x,bookings = 0,n//2,[]
    for k in range(1,LIMIT+2):
        x -= n
        assert x<0
        x += n
        e -= delta
        if e<0:
            e += n
            bookings.append(k)
        if k<=LIMIT:
            assert e==n-k*delta and x==701 and n-k>489
            assert (k+1)*drop<maximum**2
            assert isqrt((k-1)*drop)<isqrt(k*drop)<isqrt((k+1)*drop)
            assert isqrt(k*drop)+isqrt((k+1)*drop)>=1024
    assert bookings==[1,LIMIT+1]
    return dict(bookings=bookings,first=period(1),second=period(2),last=period(LIMIT))


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0x2d44c,'sts 0x0a36, r25','sts 0x0a35, r24','lds r22, 0x006e',
        'sbrs r22, 1','call 0x2edac')
    row(0x2edf0,'lds r20, 0x0a42','cp r20, r18','breq .+22','lds r18, 0x0a44',
        'and r18, r18','breq .+14','adiw r24, 0x01','sbiw r24, 0x03','brcc .+8',
        'lds r24, 0x0a43','and r24, r24','breq .+104')
    row(0x2ee76,'ret ')
    row(0x2d47e,*(f'lds r{24+i}, 0x{0x7da+i:04x}' for i in range(4)),
        'sbiw r24, 0x00','cpc r26, r1','cpc r27, r1','brne .+2')
    row(0x2d5bc,'sei ','sbic 0x0f, 1','rjmp .+102')
    row(0x2d6da,'sbic 0x06, 2','rjmp .+34')
    row(0x2d65e,'sbi 0x11, 0')
    row(0x2d688,'cli ','ldd r24, y+2','ldi r17, 0x00','ldi r16, 0x00',
        'cpse r24, r1','rjmp .+8','lds r16, 0x0084','lds r17, 0x0085')
    row(0x2d96a,'cli ','cp r16, r1','cpc r17, r1','brne .+8')
    row(0x2dcde,'lds r24, 0x078c','lds r25, 0x078d','cp r24, r14','cpc r25, r15','breq .+2')
    row(0x2cce2,'lds r16, 0x0356','lds r17, 0x0357','lds r24, 0x0790','lds r25, 0x0791',
        'cp r24, r16','cpc r25, r17','breq .+56')


def gates(first,long):
    rules=w.work.REGULAR|ax.RULES|ax.top.LEAD|v.ZERO|{
        0xe716:0xe780,0xe7ae:0xe7b0,0x2ee86:0x2eeae,0xe8f4:0xe8f6 if long else 0xe8f8,
        0x2d304:0x2d306 if first else 0x2d308,0x2d312:0x2d314 if first else 0x2d31c,
        0x2d34e:0x2d350 if first else 0x2d352,
        0x314a0:0x314a2,0x314a6:0x314bc,0x314c2:0x31502,0x31508:0x3150a,
        0x2d228:0x2d22a,0x2d22e:0x2d244,0x2d248:0x2d24a,0x2dc8e:0x2dc92,
        0x2dc96:0x2dc9a,0x2dc9e:0x2dca0,0x2d2c0:0x2d2c4,0x2d2c8:0x2d2cc,
        0x2d332:0x2d336,0x2d33a:0x2d33e,0x2d342:0x2d346,0x3151e:0x31520,
        0x3152a:0x3152c,0x31544:0x31546,0x2d34a:0x2d34e,0x2d436:0x2d43a,
        0x2d458:0x2d45a,0x2edb0:0x2edb4,0x2edb8:0x2edbc,0x2edd2:0x2edd6,
        0x2edda:0x2edde,0x2ede2:0x2ede6,0x2edec:0x2edf0,0x2edf6:0x2edf8,
        0x2edfe:0x2ee00,0x2ee04:0x2ee06,0x2ee0c:0x2ee76,0x2d460:0x2d464,
        0x2d494:0x2d496,0x2d354:0x2d356,0x2d59c:0x2d5a0,0x2d5b8:0x2d5bc,
        0x2d5be:0x2d5c0,0x2d5f6:0x2d5f8,0x2d6da:0x2d6dc,0x2d70a:0x2d70c,
        0x2d690:0x2d694,0x2d35e:0x2d360,0x2d802:0x2d804,0x2dbfa:0x2dbfe,
        0x310b4:0x310b8,0x310bc:0x310c0,0x310c4:0x310c8,0x2d970:0x2d97a,
        0x2d9ae:0x2d9b0,0x2dcea:0x2dcec,0x2ccb2:0x2ccd8,0x2cce0:0x2cce2,
        0x2ccf6:0x2cd30,0x30e58:0x30e5c,0x30e60:0x30e64,0x30e6a:0x30e6e,
        0x2cd3e:0x2cd44,0x2cd66:0x2cd8e,0x2cd96:0x2cd9a,0x2cdca:0x2cdce,
        0x2cdde:0x2cde2,0x2ce02:0x2ce08,0x2ce20:0x2ce84,0x2ce8c:0x2ce8e,
        0x2ce9a:0x2ce9c,0x2ce38:0x2ce3a,0x2cac4:0x2cac8,0x2caca:0x2cb1c,
        0x2ce46:0x2ce4a,0xe816:0xe822,0xe82c:0xe83a}
    if first:
        rules[0x2ca5a]=0x2ca5c
    return rules


def restrict(h,first,long):
    rules=gates(first,long)
    view=nx.subgraph_view(h,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    g=view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in g if not g[u]}=={w.END}
    assert {u for u in g if not g.pred[u]}=={w.START}
    points = {u[0] for u in g}
    assert not points&{0x2ee72,0x2ee88,0x311e8,0x3127a,0x31480,0x2d972,0xe818,0x2d236}
    assert (0x2d45a in points)==first
    for pc in (0x31490,0x2d244,0x2d2cc,0x2d32c,0x2d65e,0x2d694,0x2d960,0x2d9bc,
               0x2cc84,0x2cde2,0x2cea0,0x2ce3a,0xe8f4)+((0x2d45a,0x2ee0c,0x2d494) if first else ()):
        node, = (u for u in g if u[0]==pc)
        assert w.END not in nx.descendants(nx.restricted_view(g,[node],[]),w.START)
    return g


def unfold(g,cuts):
    """Expand each single-backedge arithmetic loop independently of the others."""
    groups = {}
    seen = []
    for part in nx.strongly_connected_components(g):
        if len(part)<2:
            continue
        edge, = ((u,v) for u in part for v in g[u] if (u[0],v[0]) in cuts)
        a,b = edge
        n = cuts[a[0],b[0]]['backedgeBudget']
        seen.append((a[0],n))
        for u in part:
            groups[u] = (edge,n)
    assert sorted(seen)==[(0xddf8,14),(0x2cb2a,2),(0x2cb58,4),(0x2cb86,5)]
    def label(u,i):
        return (u[0],u[1],i) if i else u
    h = nx.DiGraph()
    for u,v in g.edges:
        edge,n = groups.get(u,(None,0))
        for i in range(n+1):
            j = i+int(edge==(u,v)) if edge and groups.get(v)==groups[u] else 0
            if j<=n:
                h.add_edge(label(u,i),label(v,j))
    keep = (nx.descendants(h,w.START)|{w.START})&(nx.ancestors(h,w.END)|{w.END})
    out = h.subgraph(keep).copy()
    assert nx.is_directed_acyclic_graph(out)
    return out


def measure(g,op,cost,long):
    order=list(nx.topological_sort(g))
    openings=w.guaranteed(g,order,op)
    # No restoration of a set I bit within the active path.
    assert {u[0] for u in g if op(u[0])[0]=='out' and op(u[0])[1].startswith('0x3f,')}=={0xe69c}
    after={}
    for u in order:
        prior={after[t] for t in g.pred[u]} if g.pred[u] else {False}
        enabled,=prior
        assert len({op(t[0])[0]=='sei' for t in g.pred[u]})<=1
        assert (u in openings)==(enabled and all(op(t[0])[0]!='sei' for t in g.pred[u]))
        name=op(u[0])[0]
        after[u]=name=='sei' or (enabled and name!='cli' and u[0]!=0xe69c)
    curve=w.curves(g,op,cost)
    nx.set_edge_attributes(g,{(u,z):int(z in openings) for u,z in g.edges},'admissions')
    slots=nx.dag_longest_path_length(g,weight='admissions')
    def one(pc):
        q,=(u for u in g if u[0]==pc)
        assert w.END not in nx.descendants(nx.restricted_view(g,[q],[]),w.START)
        return q
    def prefix(pc):
        q=one(pc)
        return w.ADMIT+nx.dag_longest_path_length(g.subgraph(nx.ancestors(g,q)|{q}))
    def suffix(pc):
        q=one(pc)
        return w.RETI+nx.dag_longest_path_length(g.subgraph(nx.descendants(g,q)|{q}))
    def early(pc):
        return w.ADMIT+nx.shortest_path_length(g,w.START,one(pc),weight='weight')
    last=0xe802 if long else 0xe8f8
    probe=0xe83c if long else 0xe8fa
    write=0xe854 if long else 0xe912
    assert (last,()) in openings and not nx.descendants(g,(last,()))&openings
    return dict(**curve,slots=slots,head=prefix(0xe792)+2,x=[early(0x2d65e),prefix(0x2d65e)],
                anchor=[early(0x2d694),prefix(0x2d694)],last=prefix(last),probe=prefix(probe),write=prefix(write)+2,
                afterAnchor=suffix(0x2d694),afterProbe=suffix(probe),afterWrite=suffix(write)-2)


def seed(img,end,flags,age,sense):
    cpu=s.trial(img,0,end,-2147483648,flags)
    assert cpu.get(0x31)&2 and cpu.get(0x78b)==1
    assert cpu.get(0x6a7,4)==489 and cpu.get(0x688,4)==701 and cpu.get(0x694,4)==0
    assert cpu.get(0x790,2)==0 and cpu.get(0x796,2)==14939
    for pos,val,n in ((0x2f,2,1),(0x26,4,1),(0x6b1,35047,4),(0xa46,1432,4),(0xa4e,1432,4),
            (0xa42,0,1),(0xa43,0,1),(0xa44,1,1),(0x7da,0,4),(0x7de,0,4),
            (0x208,age,4),(0x439,sense,1),(0x43a,254,1),(0x20c,0,1),(0x36,0,1)):
        cpu.put(pos,val,n)
    assert cpu.get(0xa45)==0 and cpu.get(0xa3a,4)==36
    return cpu


def validate(img,groups,cost):
    hits=set()
    for case in CASES:
        cpu=seed(img,*case)
        for k in range(1,LIMIT+1):
            cpu.vector(17)
            pcs={pc:t for pc,t,_ in cpu.trace}
            stamp=pcs[0x2d694]+1
            delay=period(k)
            top=delay+stamp
            long=top>=3000
            key='first' if k==1 else 'long' if long else 'short'
            g,curve=groups[key]
            hits.add(key)
            assert (0x2d45a in pcs)==(k==1) and 0x2ee72 not in pcs
            assert cpu.cy-pcs[0x2d694]<=curve['afterAnchor']
            assert cpu.cy-pcs[0xe83c if long else 0xe8fa]<=curve['afterProbe']
            assert cpu.cy-pcs[0xe854 if long else 0xe912]-2<=curve['afterWrite']
            assert cpu.get(0x88,2)==top and not cpu.get(0x4ff,4)
            assert cpu.get(0xa35,4)==1 and cpu.get(0x6e)==5
            assert cpu.get(0x6a3,4)==(k+1)*457140 and cpu.get(0x6ab,2)==isqrt((k+1)*457140)
            assert cpu.get(0x688,4)==701 and cpu.get(0x694,4)==1402-4*k
            assert cpu.get(0xa4e,4)==cpu.get(0xa46,4)==1432-k
            assert cpu.get(s.B+60,4)==1402-k
            here=w.START
            assert cpu.trace[1][:2]==(here[0],w.ADMIT)
            for (_,t,_),(pc,end,_) in zip(cpu.trace[1:],cpu.trace[2:]):
                if pc==f.a.hand.RETURN:
                    assert here==w.END and end-t==w.RETI
                else:
                    nxt=[u for u in g[here] if u[0]==pc]
                    assert len(nxt)==1,(k,case,hex(here[0]),hex(pc))
                    nxt=nxt[0]
                    assert end-t==cost(here,nxt)
                    here=nxt
            assert cpu.cy<=curve['full']
        cpu.vector(17)
        assert cpu.get(0xa35,4)==2 and cpu.get(0x6e)==7
        assert any(p==0x2ee72 for p,_,_ in cpu.trace)
    assert hits==set(groups)


def linked(root,archive,sources):
    if not __debug__:
        raise ValueError('Assertions required')
    profile(w.job.sense.sources(sources))
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    def cost(u,z):
        return edge_cycles(ins,irq['cost'],irq['target'],u[:2],z[:2])
    w.anchors(ins)
    s.z.anchors(ins)
    s.anchors(ins)
    ax.anchors(ins,irq)
    anchors(ins)
    w.fault.reject_changes(anchors,ins,{0x2ee04:'.+10',0x2d6da:'0x06, 3',0x2d694:'r16, 0x0085'})
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = w.batch.a.tx.w.cold_boot.linked.Image(archive,w.batch.a.tx.w.image.BOARD)
    graph,_ = w.work.phase.irq_graph(code,17)
    assert w.batch.timer(code,ins,irq)['prefix']==1943
    cuts = w.work.witnesses(archive)
    groups = {}
    for key in ('first','long','short'):
        long = key!='short'
        g = unfold(restrict(graph,key=='first',long),cuts)
        groups[key] = g,measure(g,op,cost,long)
    validate(img,groups,cost)
    return {key:curve for key,(_,curve) in groups.items()}


def run(root,archive,sources):
    return dict(build=2995,motion=trajectory(),paths=linked(root,archive,sources),cases=len(CASES)*LIMIT,
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    capture = sys.argv[1:2]==['replay']
    action = replay if capture else run
    args = sys.argv[2:] if capture else sys.argv[1:]
    print('WAIT_RXFIRSTX',json.dumps(action(*(Path(s).resolve() for s in args)),sort_keys=True))

