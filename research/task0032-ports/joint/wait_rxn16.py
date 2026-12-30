"""X44 #2995. Every N16 interior step and the interleaved positive E credits."""
from math import isqrt
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxjoin as j, wait_rxcruisea as a
from joint import wait_rxfirstspan as base, wait_rxcruisetimer as timer, wait_rxmotionfg as fg

b,c,x,s,w,p=j.b,j.c,j.x,j.s,j.w,j.p
FIRST,LAST = 1403,1432
MAX = 3037
BASE = (1403,1413,1423)
LEAD = (1404,1407,1411,1416)
NAMES = ('baseOld','baseNew','leadOld','leadNew','plain','reuse','reuseOld','reuseNew')


def energy(k):
    return min(MAX**2,987**2+(k-1402)*j.l.D)


def period(k):
    if type(k) is not int or not FIRST<=k<=LAST:
        raise ValueError('Expected N16 interior steps 1403..1432')
    return 31999999//(isqrt(energy(k))+isqrt(energy(k+1)))+1


def name(k,distance):
    period(k)
    if type(distance) is not int or not 0<=distance<256:
        raise ValueError('Expected an OCR0A distance')
    suffix='Old' if distance<2 else 'New'
    if k in BASE:
        return ('base' if k<1422 else 'reuse')+suffix
    if k in LEAD:
        return 'lead'+suffix
    return 'plain' if k<1422 else 'reuse'


def trajectory():
    start=j.motion()
    assert start['x']==30 and start['rate']==1196 and start['lead']==2
    assert start['energy']==energy(FIRST) and start['remaining']==31
    phase,lead=0,2
    basic,advance=[],[]
    for k in range(FIRST,LAST+1):
        phase-=3
        if phase<0:
            basic.append(k)
            phase+=31
        assert phase==(-3*(k-1402))%31
        r=isqrt(energy(k))
        target,rest=divmod(r*147,65536)
        assert rest and target-lead in (0,1)
        if target>lead:
            advance.append(k)
        lead=target
        assert (r==isqrt(energy(k-1)))==(k>=1422)
        assert 2048<=r+isqrt(energy(k+1))<8192 and 5269<=period(k)<=12452
        assert energy(k+1)==min(energy(k)+j.l.D,MAX**2) and energy(k+1)<2**24
    assert phase==3 and lead==6 and tuple(basic)==BASE and tuple(advance)==LEAD
    assert set(basic).isdisjoint(advance) and energy(1420)<MAX**2==energy(1421)
    return dict(first=FIRST,through=LAST,base=basic,advance=advance,firstReuse=1422,
                lead=lead,phase=phase,x=60,remaining=1)


def restrict(graph,kind,cuts):
    if kind not in NAMES:
        raise ValueError('Unknown N16 path')
    booking=kind not in ('plain','reuse')
    lead=kind.startswith('lead')
    base=booking and not lead
    reuse=kind.startswith('reuse')
    rules=x.gates(base,True)
    rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31312,
                  0x2ee86:0x2ee88 if lead else 0x2eeae,0x2eea8:0x2eeaa})
    if booking:
        rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                      0x2ee36:0x2ee68})
    else:
        del rules[0xe7ae]
    if reuse:
        rules.update({0x2dcea:0x2dcee,0x2dcfa:0x2dcfe,0x2dd1e:0x2dd20,
                      0x2dd48:0x2dd4c,0x2dd50:0x2dd54,0x2dd68:0x2dd6c,
                      0x2dd70:0x2dd74,0x2dd94:0x2dd98})
    else:
        rules.update({0x2cdb2:0x2cde2,0x2ca5a:0x2ca5c,0xddb8:0xddca})
        if not booking:
            for pc in (0x2ce02,0x2ce20,0x2ce8c):
                del rules[pc]
    view=nx.subgraph_view(graph,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h=view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in h if not h[u]}=={w.END}
    if not reuse:
        h=x.unfold(h,cuts)
        view=nx.subgraph_view(h,filter_edge=lambda u,v:u[0]!=0x2cb1e or v[0]==0x2cb4a)
        h=view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in h if not h[u]}=={w.END} and nx.is_directed_acyclic_graph(h)
    points={u[0] for u in h}
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,
                       0x2d236,0x2ca5e,0xd2c0,0x2cbaa,0x2aad0,0x2cb2a,0x2dc04}
    assert (0x2d450 in points)==base and (0x2ee88 in points)==lead
    assert (0x2ee6a in points)==kind.endswith('New') and (0x2ee72 in points)==booking
    assert (0x2dd98 in points)==reuse and (0x2cc84 in points)!=reuse
    if not booking:
        assert {0xe7ba,0xe7b4,0xe7b0}<=points
    for pc in (0x2d244,0x2d32c,0x2d5c2,0x2d65e,0x2d694,0x2d960,0x2d9a2,0x31314,
               0x2dcde,0x2d9c0,0xe8f4,0x2dd98 if reuse else 0x2ce3a):
        p.one(h,pc)
    return h


def measure(g,op,cost,kind):
    if kind in ('plain','reuse'):
        return p.measure(g,op,cost,True,'plain')
    curve=x.measure(g,op,cost,True)
    openings=w.guaranteed(g,list(nx.topological_sort(g)),op)
    lead=kind.startswith('lead')
    sample,arm,opening,anchor=(p.one(g,pc) for pc in
                               (0x2ee12,0x2ee72,0x3131c if lead else 0x2d5c2,0x2d694))
    assert opening in openings and not openings&nx.descendants(g,sample)&nx.ancestors(g,opening)
    assert (sample in nx.descendants(g,anchor))==lead
    def span(u,v):
        area=(nx.descendants(g,u)|{u})&(nx.ancestors(g,v)|{v})
        return (nx.shortest_path_length(g,u,v,weight='weight'),
                nx.dag_longest_path_length(g.subgraph(area)))
    def prefix(v,extra=0):
        return [w.ADMIT+n+extra for n in span(w.START,v)]
    d=9 if kind.endswith('Old') else 27
    assert span(sample,arm)==(d-2,d-2)
    return dict(**curve,sample=prefix(sample),read=prefix(sample,1),arm=prefix(arm,2),
                firstOpen=prefix(opening),toOpen=[n-2 for n in span(arm,opening)],
                afterSample=span(sample,w.END)[1]+w.RETI,afterArm=span(arm,w.END)[1]+w.RETI-2,
                minAfterRead=span(sample,w.END)[0]+w.RETI-1)


def profile(op):
    j.anchors(op)
    assert op(0x2d5be)==('sbic','0x0f, 1') and op(0x2d5c2)==('ldi','r24, 0x01')
    assert op(0x2dd48)==('brcc','.+2')
    assert not j.N16[0]&32 and j.N16[3]==0x9f
    xs=w.job.moves()[1:3]
    assert xs==(30,61) and set(w.job.heights(w.job.profile(),xs))=={0}


def seed(img,i,distance,offset):
    cpu=j.seed(img,i,distance,offset,38)
    cpu.vector(17)
    assert not cpu.get(0x31)&2
    for _ in range(3):
        cpu.vector(21)
    assert cpu.state()==(0,2,0,0,1,0,5) and cpu.get(0x6a3,4)==energy(FIRST)
    # The standalone interpreter does not connect PORTF to PINF.
    cpu.put(0x2f,cpu.get(0x31))
    return cpu


def finish(cpu,lead):
    for job,steps,mask in [('pulse',0,7),('off',0,5)]:
        cpu.vector(21)
        assert cpu.cy-2==c.e.A[job][2] and cpu.state()==(steps,lead,0,0,1,0,mask)


def validate(img,groups,cost):
    seen=set()
    for i in range(3):
        for distance in (0,1,2,255):
            for offset in (0,1600):
                cpu=seed(img,i,distance,offset)
                for k in range(FIRST,LAST+1):
                    kind=name(k,distance)
                    booking=k in BASE+LEAD
                    g,curve=groups[kind]
                    cpu.put(0x35,2*int(distance%2==0))
                    cpu.put(0x46,255)
                    cpu.put(0x47,(255+distance)%256)
                    before=cpu.state()
                    if booking:
                        assert before[0]==0 and before[-1]==5
                    cpu.vector(17)
                    p.verify(cpu,g,curve,cost)
                    pcs={pc:t for pc,t,_ in cpu.trace}
                    seen.update(set(pcs)&{0xe7b0,0xe7b4,0xe7ba,0x2ce22,0x2ce04,0x2dd98,0x2ee6a})
                    target=offset+pcs[0x2d694]+1+period(k)
                    assert cpu.get(0x88,2)==target and not cpu.get(0x4ff,4)
                    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==30+k-1402
                    assert cpu.get(0x168b,2)==s.B+65 and cpu.get(s.B+125,4)==1433-k
                    assert cpu.get(0x688,4)==15 and cpu.get(0x694,4)==(-3*(k-1402))%31
                    assert cpu.get(0x792,4)==MAX**2 and not cpu.get(0x78f)
                    assert cpu.get(0x6a7,4)==21 and cpu.get(0x6a3,4)==energy(k+1)
                    assert cpu.get(0x6ab,2)==isqrt(energy(k+1)) and cpu.get(0x78c,2)==isqrt(energy(k))
                    assert cpu.get(0x221,4)==period(k)
                    assert (0x2d450 in pcs)==(k in BASE) and (0x2ee88 in pcs)==(k in LEAD)
                    assert (0x2dd98 in pcs)==(k>=1422)
                    lead=isqrt(energy(k))*147//65536
                    if booking:
                        assert cpu.samples==[pcs[0x2ee12]+1] and cpu.get(0x47)==(255+min(distance,2))%256
                        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if distance<2 else 27)
                        assert cpu.state()==(1,lead,0,0,1,0,7)
                        if k+1 in BASE+LEAD or i==0:
                            finish(cpu,lead)
                    else:
                        assert before==cpu.state() and before[1]==lead and 0x2ee72 not in pcs
                        if before[-1]==7:
                            finish(cpu,lead)
                assert cpu.state()==(0,6,0,0,1,0,5)
    assert seen=={0xe7b0,0xe7b4,0xe7ba,0x2ce22,0x2ce04,0x2dd98,0x2ee6a}


def linked(root,archive,sources):
    img,graph,cuts,op,cost=b.prepare(root,archive,sources)
    j.source(w.job.sense.sources(sources))
    profile(op)
    groups={}
    for kind in NAMES:
        g=restrict(graph,kind,cuts)
        groups[kind]=g,measure(g,op,cost,kind)
    validate(img,groups,cost)
    return {k:curve for k,(_,curve) in groups.items()}


def separation(paths,delay):
    """Prove non-overlap assuming the local selection and Timer1 response bounds."""
    off=max(row[-1] for row in a.limits(delay).values())
    regular=min(q['anchor'][0] for q in paths.values())
    if regular<572:
        raise ValueError('Earlier Timer1 anchor than covered')
    starts=sorted(BASE+LEAD)
    lower=[]
    restart=[]
    for k,next_k in zip(starts,starts[1:]+[LAST+1],strict=True):
        # At least the minimum suffix to RETI elapses before the next flag.
        gap=min(paths[name(k,t)]['minAfterRead'] for t in (0,2))
        gap+=sum(period(step)+regular-4 for step in range(k+1,next_k))
        if k==FIRST:
            d=min(paths[name(k,t)]['anchor'][0]-paths[name(k,t)]['read'][1] for t in (0,2))
            if d<0:
                raise ValueError('Late base credit')
            gap=max(gap,period(k)+d-4)
        if gap<=off:
            raise ValueError('Possible COMPA carry into the next booking')
        lower.append(gap)
        if next_k<=LAST:
            # From the latest off selection to the next arm. Drop four clocks
            # from the earliest TCNT0 read and omit the time to the new mask.
            read=min(paths[name(next_k,t)]['read'][0] for t in (0,2))
            restart.append(gap+read-4-(off-c.e.A['off'][2]))
    if min(restart)<2470:
        raise ValueError('COMPA restart spacing not proved')
    return dict(delay=delay,off=off,targets=starts[1:]+[LAST+1],gaps=lower,
                margin=min(lower)-off,restarts=restart)


def timing(paths):
    """Conditional on the occupied-queue curve and the Timer0 service model."""
    rows=list(paths.values())
    if set(paths)!=set(NAMES) or min(q['minimum'] for q in rows)<=4:
        raise ValueError('Missing N16 path or insufficient interrupt windows')
    front=fg.CURVES['queued']
    prices=base.costs(rows,front)
    service=timer.service
    response=service.responses(prices)
    assert prices==[777,779,887,956,1013] and response['compa']==1599
    lag=service.B+front[0]+6
    wall=service.service(max(q['full'] for q in rows),9800,True)
    lo=hi=0
    for k in range(FIRST,LAST+1):
        intervals=[timer.interval(paths[name(k,d)],period(k),lag,wall) for d in (0,2)]
        lo+=min(t[0] for t in intervals)
        hi+=max(t[1] for t in intervals)
    return dict(prices=prices,service=response,lag=lag,wall=wall,following=[lo,hi],
                separation=separation(paths,response['compa']))


def run(root,archive,sources):
    paths=linked(root,archive,sources)
    return dict(build=2995,motion=trajectory(),paths=paths,**timing(paths),
                cases=720,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXN16',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))

