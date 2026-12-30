"""X44 #2995. Positive raster steps in N17 to N20, separate from queue transitions."""
from math import isqrt
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxn16 as n, wait_rxjoincut as cut

j,b,c,x,s,w,p = n.j,n.b,n.c,n.x,n.s,n.w,n.p
D = j.l.D
# The fourth transition inspects N21 even before its first X.
SLOTS = (j.N16,j.N17)+tuple(bytes.fromhex(t) for t in (
    'cf00009f1f0000000000000000000000030000009ce8b7419ce8b7410000000000000000b0f89a3fa13dbb001843d100da7c0300af0d4a0daf0d93001f00000000',
    'cf00009f1e00000000000000000000000300000052d0c84152d0c84100000000000000006edbae3fe13edf00cc3cd800da7c0300f10eae0d770e98001e00000000',
    'cf00009f1f000000000000000000000004000000d87bce41d87bce4100000000000000001cfee73fc907ec001843d100da7c03005d0f780e780e93001f00000000',
    'cf00009f1e000000000000000000000003000000d564dd41d564dd410000000000000000f3c6c03f31590f01cc3cd800da7c03007910770e770e98001e00000000',
    ))
JOIN = (1433,1463,1494,1524)
LAST = 1554
RATE = (3037,3402,3503,3825,3933)
LEAD = (1433,1494)
BASE = (1434,1441,1449,1456,1464,1474,1484,1495,1505,1515,1525,1532,1540,1548)
NAMES = ('baseOld','baseNew','held','plain','reuse','reuseOld','reuseNew')


def addr(i):
    return s.B+65*(i+1)


def prior(mem,regs):
    status=cut.sample(cut.META,mem,regs)
    if mem[addr(0):addr(6)]!=b''.join(SLOTS):
        raise ValueError('Different N16 to N21 raster')
    assert status['off'] and status['queued']==37 and status['motion']==j.motion()


def segment(k):
    if type(k) is not int or not JOIN[0]<=k<=LAST:
        raise ValueError('Expected X1433..X1554')
    return sum(k>=a for a in JOIN)


def amount(i):
    return SLOTS[i][4],SLOTS[i][16],SLOTS[i][58]


def energy(k):
    i=segment(k)
    return min(RATE[i-1]**2+(k-JOIN[i-1])*D,RATE[i]**2)


def period(k):
    i=segment(k)
    r=energy(k)
    return 31999999//(isqrt(r)+isqrt(min(r+D,RATE[i]**2)))+1


def name(k,distance):
    i=segment(k)
    if k in JOIN or type(distance) is not int or not 0<=distance<256:
        raise ValueError('Expected an interior step and unsigned OCR0A distance')
    reuse=energy(k-1)==RATE[i]**2
    if k not in BASE:
        return 'reuse' if reuse else 'plain'
    return ('reuse' if reuse else 'base')+('Old' if distance<2 else 'New')


def trajectory(slots=SLOTS):
    if tuple(slots)!=SLOTS:
        raise ValueError('Expected the checked X/E geometry')
    assert n.LAST+1==JOIN[0] and n.trajectory()['remaining']==1
    assert all(len(q)==65 and q[:4]==bytes.fromhex('cf00009f') and q[64]==0 for q in slots)
    leads,base,reuse=[],[],[]
    for i,q in enumerate(slots):
        count,steps,gain=amount(i)
        assert count in (30,31) and steps in (3,4) and gain in (147,152)
        assert struct.unpack_from('<IIII',q,4)==(count,0,0,steps)
        acceleration,peak,start,end,advance,left=struct.unpack_from('<IHHHHI',q,48)
        assert acceleration*2==D and advance==gain and left==count
        assert 0<start<=peak<=4217 and 0<end<=peak
        if not 1<=i<=4:
            continue
        k=JOIN[i-1]
        assert k+count==(JOIN[i] if i<4 else LAST+1)
        assert peak==RATE[i] and int.from_bytes(q[40:44],'little')==peak**2
        before=energy(k)
        assert before==RATE[i-1]**2 and 0<before<before+D<peak**2<2**24
        horizon=(peak**2-1)//D+1
        assert (count>=horizon)==(i<=2)
        if count<horizon:
            change=peak**2-before
            assert count*D>change and (count*D-change)//2>peak**2>>5
        assert energy(k+count-1)==peak**2
        credit=RATE[i-1]*gain//65536
        assert credit-RATE[i-1]*amount(i-1)[2]//65536==int(k in LEAD)
        leads.append(credit)
        phase=0
        for t in range(k,k+count):
            if t!=k:
                phase-=steps
                if phase<0:
                    phase+=count
                    base.append(t)
                assert phase==(-steps*(t-k))%count
                assert (isqrt(energy(t-1))==isqrt(energy(t)))==(energy(t-1)==peak**2)
            r=isqrt(energy(t))
            assert r*gain//65536==credit and r*gain%65536
            assert 4096<=r+isqrt(min(peak**2,energy(t)+D))<8192
            assert 4069<=period(t)<=5205
        reuse.append(next(t for t in range(k+1,k+count) if energy(t-1)==peak**2))
        assert phase==steps
    assert tuple(base)==BASE
    return dict(joins=list(JOIN),through=LAST,advance=list(LEAD),base=base,
                entry=list(RATE[:-1]),lead=leads,period=[period(k) for k in JOIN],firstReuse=reuse)


def seed(img,i,distance,offset):
    cpu=n.seed(img,i,distance,offset)
    cpu.mem[addr(2):addr(6)]=b''.join(SLOTS[2:])
    for k in range(n.FIRST,n.LAST+1):
        cpu.vector(17)
        if cpu.state()[-1]==7:
            n.finish(cpu,isqrt(n.energy(k))*147//65536)
    assert cpu.state()==(0,6,0,0,1,0,5) and cpu.get(addr(0)+60,4)==1
    return cpu


def restrict(graph,kind,cuts):
    if kind not in NAMES:
        raise ValueError('Unknown raster path')
    booking=kind not in ('plain','reuse')
    held=kind=='held'
    reuse=kind.startswith('reuse')
    rules=x.gates(booking,True)
    del rules[0xe7ae]
    rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31312})
    if held:
        rules[0x2d458]=0x2d45e
    elif booking:
        rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                      0x2ee36:0x2ee68})
    if reuse:
        rules.update({0x2dcea:0x2dcee,0x2dcfa:0x2dcfe,0x2dd48:0x2dd4c,0x2dd50:0x2dd54,
                      0x2dd68:0x2dd6c,0x2dd70:0x2dd74,0x2dd94:0x2dd98})
    else:
        rules.update({0x2cdb2:0x2cde2,0x2ca5a:0x2ca5c,0xddb8:0xddca})
        for pc in (0x2ce02,0x2ce20,0x2ce8c):
            del rules[pc]
    view=nx.subgraph_view(graph,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h=view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in h if not h[u]}=={w.END}
    if not reuse:
        h=x.unfold(h,cuts)
        jumps={0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c}
        view=nx.subgraph_view(h,filter_edge=lambda u,v:jumps.get(u[0],v[0])==v[0])
        h=view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in h if not h[u]}=={w.END} and nx.is_directed_acyclic_graph(h)
    points={u[0] for u in h}
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,
                       0x2d236,0x2ca5e,0xd2c0,0x2cbaa,0x2aad0,0x2cb2a,0x2cb58,0x2dc04,0x2ee88}
    assert (0x2d450 in points)==booking and (0x2ee72 in points)==(booking and not held)
    assert (0x2ee6a in points)==kind.endswith('New')
    assert (0x2dd98 in points)==reuse and (0x2cc84 in points)!=reuse
    assert {0xe7ba,0xe7b4,0xe7b0}<=points
    for pc in (0x2d244,0x2d32c,0x2d5c2,0x2d65e,0x2d694,0x2d960,0x2d9a2,0x31314,
               0x2dcde,0x2d9c0,0xe8f4,0x2dd98 if reuse else 0x2ce3a):
        p.one(h,pc)
    return h


def measure(g,op,cost,kind):
    if kind in ('plain','reuse','held'):
        return p.measure(g,op,cost,True,'plain')
    curve=n.measure(g,op,cost,kind)
    # The previous COMPA may have stopped between the early gate and the credit.
    # Count the A-only opening for the maximum, never for guaranteed opportunities.
    gate,=(u for u in g if u[0]==0xe7ba)
    openings=w.guaranteed(g,list(nx.topological_sort(g)),op)
    assert gate in openings
    with patch.object(w,'guaranteed',return_value=openings-{gate}):
        return curve|w.curves(g,op,cost)


def check(cpu,k,before,distance,offset):
    i=segment(k)
    steps,e,gain=amount(i)
    pcs={pc:t for pc,t,_ in cpu.trace}
    target=offset+pcs[0x2d694]+1+period(k)
    assert cpu.get(0x88,2)==target and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
    assert cpu.get(0x168b,2)==addr(i) and cpu.get(0x168f)==37-i
    assert cpu.get(addr(i)+60,4)==steps-(k-JOIN[i-1])
    assert cpu.get(0x688,4)==steps//2 and cpu.get(0x694,4)==(-e*(k-JOIN[i-1]))%steps
    assert cpu.get(0x792,4)==RATE[i]**2 and not cpu.get(0x78f)
    assert cpu.get(0x6a7,4)==1+(RATE[i]**2-1)//D
    r=min(energy(k)+D,RATE[i]**2)
    assert cpu.get(0x6a3,4)==r and cpu.get(0x6ab,2)==isqrt(r)
    assert cpu.get(0x78c,2)==isqrt(energy(k)) and cpu.get(0x221,4)==period(k)
    assert (0x2d450 in pcs)==(k in BASE) and (0x2ee88 in pcs)==(k in LEAD)
    assert (0x2dd98 in pcs)==(k not in JOIN and name(k,distance).startswith('reuse'))
    pending=before[0]+int(k in BASE+LEAD)
    lead=isqrt(energy(k))*gain//65536
    mask=7 if pending else before[-1]
    assert cpu.state()==(pending,lead,0,0,1,0,mask)
    arm=k in BASE+LEAD and before[-1]==5
    assert (0x2ee72 in pcs)==arm
    if arm:
        assert cpu.samples==[pcs[0x2ee12]+1] and cpu.get(0x47)==(255+min(distance,2))%256
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if distance<2 else 27)
    elif k in BASE:
        assert k-1 in LEAD and 0x2d45a not in pcs and pending in (1,2)


def service(cpu):
    pending,lead,*_=cpu.state()
    cpu.vector(21)
    assert cpu.cy-2==c.e.A['pulse' if pending else 'off'][2]
    assert cpu.state()==(max(pending-1,0),lead,0,0,1,0,7 if pending else 5)


def validate(img,groups,cost,joins=False):
    seen=set()
    for i in range(3):
        for distance in (0,1,2,255):
            offset=1600*(distance%2)
            cpu=seed(img,i,distance,offset)
            for k in range(JOIN[0],LAST+1):
                cpu.put(0x35,2*int(distance%2==0))
                cpu.put(0x46,255)
                cpu.put(0x47,(255+distance)%256)
                before=cpu.state()
                cpu.vector(17)
                check(cpu,k,before,distance,offset)
                if (k in JOIN)==joins:
                    if joins:
                        kind=('old' if distance<2 else 'new') if k in LEAD else 'quiet'
                    else:
                        kind='held' if k in BASE and before[-1]==7 else name(k,distance)
                    g,curve=groups[kind]
                    p.verify(cpu,g,curve,cost)
                    seen.add(kind)
                # Synthetic order only. Test a still armed start both before
                # and after the first pulse and an inactive new start.
                if k in LEAD and i:
                    if i==1:
                        service(cpu)
                elif k in BASE and i==1:
                    continue
                else:
                    while cpu.state()[-1]==7:
                        service(cpu)
            assert cpu.state()==(0,8,0,0,1,0,5)
    assert seen==set(groups)


def prepare(root,archive,sources):
    data=b.prepare(root,archive,sources)
    j.source(w.job.sense.sources(sources))
    j.anchors(data[3])
    assert data[3](0x2d458)==('sbrs','r22, 1') and data[3](0x2dd48)==('brcc','.+2')
    xs=w.job.moves()[2:7]
    assert xs==(61,91,122,152,183) and set(w.job.heights(w.job.profile(),xs))=={0}
    return data


def linked(root,archive,sources):
    img,graph,cuts,op,cost=prepare(root,archive,sources)
    groups={}
    for kind in NAMES:
        g=restrict(graph,kind,cuts)
        groups[kind]=g,measure(g,op,cost,kind)
    validate(img,groups,cost)
    return {k:curve for k,(_,curve) in groups.items()}


def run(root,archive,sources):
    return dict(build=2995,motion=trajectory(),paths=linked(root,archive,sources),
                cases=12*(LAST+1-JOIN[0]-len(JOIN)),conditional=True,releaseProof=False,
                physicalAcceptance=False)


if __name__=='__main__':
    args=[Path(s).resolve() for s in sys.argv[1:]]
    if len(args)==5:
        prior(*(f.read_bytes() for f in args[3:]))
        args=args[:3]
    print('WAIT_RXRASTERX',json.dumps(run(*args),sort_keys=True))

