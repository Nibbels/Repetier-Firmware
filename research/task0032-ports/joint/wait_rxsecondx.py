"""X44 #2995. Second E booking of N15 and the remaining unsaturated Timer1 steps."""
from functools import partial
from math import isqrt
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfirstx as x, wait_rxfirste as e

s,w,f = x.s,x.w,x.f
FIRST,LAST = 351,487
D = 457140
KINDS = ('old','new','plain')


def period(k):
    if type(k) is not int or not FIRST<=k<=LAST:
        raise ValueError('Expected N15 steps 351 through 487')
    return 31999999//(isqrt(D*k)+isqrt(D*(k+1)))+1


def trajectory(slot=s.SLOT):
    assert x.trajectory(slot)['bookings']==[1,FIRST] and x.LIMIT==FIRST-1
    assert (LAST+1)*D<14939**2<(LAST+2)*D
    phase = 1402-4*x.LIMIT
    for k in range(FIRST,LAST+1):
        phase -= 4
        assert (phase<0)==(k==FIRST)
        if phase<0:
            phase += 1402
        assert phase==2804-4*k and 1402-k>489
        assert isqrt((k-1)*D)<isqrt(k*D)<isqrt((k+1)*D)
        assert 8192<=isqrt(k*D)+isqrt((k+1)*D)<=2*14939
    return dict(first=period(FIRST),last=period(LAST),through=LAST,phase=phase)


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xe7aa,'lds r0, 0x006e','sbrs r0, 1','rjmp .+10','sbis 0x15, 1',
        'rjmp .+6','sei ','nop ','cli ')
    row(0x2ee0e,'ldi r24, 0x02','out 0x15, r24','in r18, 0x26','in r24, 0x27',
        'sub r24, r18','cpi r24, 0x02','brcs .+84',
        *(f'lds r{20+i}, 0x{0xa3e+i:04x}' for i in range(4)))
    row(0x2ee36,'breq .+48','movw r26, r22','movw r24, r20','cpi r20, 0xff',
        'cpc r21, r1','cpc r22, r1','cpc r23, r1','brcs .+8')
    row(0x2ee66,'subi r24, 0xff','add r24, r18','out 0x27, r24','ldi r24, 0x02',
        'out 0x15, r24','ori r19, 0x02','sts 0x006e, r19','ret ')


def restrict(graph,kind,long):
    if kind not in KINDS or type(long) is not bool:
        raise ValueError('Unknown Timer1 path')
    rules = x.gates(kind!='plain',long)
    if kind=='plain':
        del rules[0xe7ae]
    else:
        # Keep all reciprocal branches until the shared loop-expansion check.
        del rules[0x2ca5a]
        rules.update({0x2ee04:0x2ee0e,0x2ee1a:0x2ee70 if kind=='old' else 0x2ee1c,
                      0x2ee36:0x2ee38,0x2ee44:0x2ee4e})
    view = nx.subgraph_view(graph,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    g = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in g if not g[u]}=={w.END}
    if kind=='plain':
        points = {u[0] for u in g}
        assert {0xe7b0,0xe7b4,0xe7ba}<=points and not {0x2d450,0x2ee72}&points
        return g
    assert (0x2ee6a in {u[0] for u in g})==(kind=='new')
    for pc in (0x2d450,0x2d45a,0x2ee04,0x2ee10,0x2ee12,0x2ee72,0x2d494):
        one(g,pc)
    return g


def one(g,pc):
    node, = (u for u in g if u[0]==pc)
    assert w.END not in nx.descendants(nx.restricted_view(g,[node],[]),w.START)
    return node


def unfold(g,cuts):
    h = x.unfold(g,cuts)
    view = nx.subgraph_view(h,filter_node=lambda u:u[0]!=0x2ca5c)
    active = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in active if not active[u]}=={w.END}
    assert not {0x2ee0c,0x2ee88,0x311e8,0x3127a,0x31480,0x2d972,0xe818,0x2d236}&{u[0] for u in active}
    for pc in (0x31490,0x2d244,0x2d2cc,0x2d32c,0x2d65e,0x2d694,0x2d960,0x2d9bc,
               0x2cc84,0x2cde2,0x2cea0,0x2ce3a,0x2ca5e,0xe8f4):
        one(active,pc)
    return active


def measure(g,op,cost,long,kind):
    curve = x.measure(g,op,cost,long)
    opens = w.guaranteed(g,list(nx.topological_sort(g)),op)
    if kind=='plain':
        # A-only gate. Count it toward the maximum, never rely on it for RX.
        gate, = (u for u in opens if u[0]==0xe7ba)
        with patch.object(w,'guaranteed',return_value=opens-{gate}):
            return curve|w.curves(g,op,cost)
    def span(u,v):
        area = (nx.descendants(g,u)|{u})&(nx.ancestors(g,v)|{v})
        return (nx.shortest_path_length(g,u,v,weight='weight'),
                nx.dag_longest_path_length(g.subgraph(area)))
    def prefix(v,extra=0):
        return [w.ADMIT+n+extra for n in span(w.START,v)]
    sample,arm,opening = (one(g,p) for p in (0x2ee12,e.START,0x2d5c0))
    assert opening in opens
    assert not opens&nx.descendants(g,one(g,0x2d32c))&nx.ancestors(g,opening)
    d = 9 if kind=='old' else 47
    assert span(sample,arm)==(d-2,d-2)
    return dict(**curve,sample=prefix(sample),read=prefix(sample,1),arm=prefix(arm,2),firstOpen=prefix(opening),
                afterSample=span(sample,w.END)[1]+w.RETI,afterArm=span(arm,w.END)[1]+w.RETI-2,
                toOpen=[n-2 for n in span(arm,opening)])


def key(kind,long):
    return ('long' if long else 'short') if kind=='plain' else kind+('Long' if long else 'Short')


def linked(root,archive,sources):
    if not __debug__:
        raise ValueError('Assertions required')
    files = w.job.sense.sources(sources)
    x.profile(files)
    e.profile(files)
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
    anchors(ins)
    w.fault.reject_changes(anchors,ins,{0x2ee1a:'.+82',0x2ee44:'.+6',0x2ee72:'0x006e, r18'})
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = w.batch.a.tx.w.cold_boot.linked.Image(archive,w.batch.a.tx.w.image.BOARD)
    graph,_ = w.work.phase.irq_graph(code,17)
    assert w.batch.timer(code,ins,irq)['prefix']==1943
    cuts = w.work.witnesses(archive)
    groups = {}
    for kind in KINDS:
        for long in (True,False):
            g = unfold(restrict(graph,kind,long),cuts)
            groups[key(kind,long)] = g,measure(g,op,cost,long,kind)
    validate(img,groups,cost)
    return {k:curve for k,(_,curve) in groups.items()}


def seed(img,case,distance,offset):
    cpu = x.seed(img,*case)
    # Enter the calculated X350 state directly. Keep the three initial Z ages.
    for a,v,n in ((0x88,1886,2),(0x221,x.period(350),4),(0x694,2,4),(0x6a3,FIRST*D,4),
                  (0x6ab,isqrt(FIRST*D),2),(0x78c,isqrt(350*D),2),(0xa35,1,2),(0xa3e,36,4),
                  (0xa46,1082,4),(0xa4e,1082,4),(s.B+60,1052,4),(0x46,255,1),
                  (0x47,(255+distance)%256,1)):
        cpu.put(a,v,n)
    assert cpu.state()==(1,0,0,36,0,0,5)
    read = cpu.read
    def shifted(a):
        if a==0x84:
            cpu.put(a,offset+cpu.cy,2)
            return cpu.get(a)
        return read(a)
    cpu.read = shifted
    return cpu


def verify(cpu,g,curve,cost):
    here = w.START
    assert cpu.trace[1][:2]==(here[0],w.ADMIT)
    for (_,t,_),(pc,end,_) in zip(cpu.trace[1:],cpu.trace[2:]):
        if pc==f.a.hand.RETURN:
            assert here==w.END and end-t==w.RETI
        else:
            nxt, = (u for u in g[here] if u[0]==pc)
            assert end-t==cost(here,nxt)
            here = nxt
    assert cpu.cy<=curve['full']


def validate(img,groups,cost):
    hits,gate = set(),set()
    for case,distance in zip(x.CASES,(0,1,255),strict=True):
        for offset in (0,1600):
            cpu = seed(img,case,distance,offset)
            d,jobs = e.chain(True,distance)
            for k in range(FIRST,LAST+1):
                # Exercise the extra gate, the armed bypass and the masked path.
                if k>FIRST:
                    cpu.put(0x35,2*int(k%2==0))
                before = cpu.state()
                cpu.vector(17)
                pcs = {pc:t for pc,t,_ in cpu.trace}
                target = offset+pcs[0x2d694]+1+period(k)
                long = target>=3000
                kind = 'plain' if k!=FIRST else 'old' if distance<2 else 'new'
                name = key(kind,long)
                hits.add(name)
                g,curve = groups[name]
                verify(cpu,g,curve,cost)
                probe = pcs[0xe83c if long else 0xe8fa]
                limit = offset+probe+1+(128 if long else 160)
                assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
                assert cpu.get(0x6a3,4)==(k+1)*D and cpu.get(0x6ab,2)==isqrt((k+1)*D)
                assert cpu.get(0x688,4)==701 and cpu.get(0x694,4)==2804-4*k
                assert cpu.get(0xa4e,4)==cpu.get(0xa46,4)==1432-k and cpu.get(s.B+60,4)==1402-k
                if k==FIRST:
                    t = pcs[0x2ee12]
                    assert cpu.samples==[t+1] and pcs[e.START]+2-t==(9 if d<2 else 47)
                    assert 79<=pcs[0x2d5c0]-pcs[e.START]-2<=87
                    assert cpu.state()==(2,0,0,36*(d<2),0,0,7) and cpu.get(0x47)==(255+d)%256
                else:
                    gate.update(set(pcs)&{0xe7b0,0xe7b4,0xe7ba})
                    assert before==cpu.state() and e.START not in pcs
                    if jobs:
                        # State transitions only. The handoff interpreter charges
                        # two additional vector-entry clocks on vector 21.
                        job = jobs.pop(0)
                        cpu.vector(21)
                        q,_,cycles = e.A[job]
                        assert cpu.cy-2==cycles
                        if q is not None:
                            assert cpu.samples==[q+1+2]
                            assert e.next_flag(0,job)==e.flag(cpu.samples[0]-2,e.A[job][1])
            assert not jobs and cpu.state()==(0,0,0,0,1,0,5)
    assert gate=={0xe7b0,0xe7b4,0xe7ba} and hits==set(groups)


def run(root,archive,sources):
    return dict(build=2995,motion=trajectory(),paths=linked(root,archive,sources),
                cases=len(x.CASES)*2*(LAST-FIRST+1),conditional=True,releaseProof=False,
                physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXSECONDX',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
