"""X44 #2995. Rising, capped, braking and level grid segments N21 through N24."""
from math import isqrt
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxrasterjoin as prior, wait_rxrasterz as z

r,p,w,s = prior.r,prior.p,prior.w,prior.span.s
D = r.D
JOIN = (1555,1585,1616,1646)
LAST = 1676
BASE = (1556,1566,1576,1586,1593,1601,1609,1617,1627,1637,1647,1654,1662,1670)
LEAD = (1555,1590,1653)
LOW = ('baseOld','baseNew','held','reuse','reuseOld','reuseNew')
RISE = ('riseOld','riseNew')
NEW = ('mixed','fast','cap','fastHeld','join','joinCap')+tuple(
    a+b+c for a in ('fast','cap') for b in ('Base','Lead') for c in ('Old','New'))
PINS = {
    'RASTERX':prior.PINS['RASTERX'],
    'RASTERJOIN':'03b545e071f7fc31ce1f4426d11768bb84eb5081aadde03cee1ab71088912a9e',
    'RASTERZ':'bdf82ab0b2ffbddcc1c6bca8aba4c6e4c715f9e774efd3f46f75427200d0d923',
}


def segment(k):
    if type(k) is not int or not JOIN[0]<=k<=LAST:
        raise ValueError('Expected X1555..X1676')
    return 20+sum(k>=a for a in JOIN)


def energy(k):
    if type(k) is int and k==LAST+1:
        return z.plan(24)['exitEnergy']
    n=segment(k)
    plan=z.plan(n)
    return min(z.plan(n-1)['exitEnergy']+(k-plan['first']+1)*D,
               plan['exitEnergy']+(plan['last']-k)*D,plan['vmax']**2)


def period(k):
    segment(k)
    return 31999999//(isqrt(energy(k))+isqrt(energy(k+1)))+1


def name(k,distance,held=False):
    n=segment(k)
    if type(distance) is not int or not 0<=distance<256 or type(held) is not bool:
        raise ValueError('Expected unsigned OCR0A distance and Boolean pending state')
    if held and not (k in BASE and k-1 in LEAD):
        raise ValueError('Unexpected COMPA carry')
    suffix='Old' if distance<2 else 'New'
    if k in JOIN:
        if k in LEAD:
            return 'rise'+suffix
        return 'joinCap' if n==22 else 'join'
    if held:
        return 'held' if k==1556 else 'fastHeld'
    if k==1556:
        return 'base'+suffix
    if k==1557:
        return 'mixed'
    if energy(k-1)==energy(k)==z.plan(n)['vmax']**2==z.plan(n)['exitEnergy']:
        return 'reuse'+(suffix if k in BASE else '')
    prefix='cap' if n==22 else 'fast'
    return prefix+('Base'+suffix if k in BASE else 'Lead'+suffix if k in LEAD else '')


def trajectory():
    assert r.LAST+1==JOIN[0] and r.trajectory()['lead'][-1]==8
    phase,credit=0,8
    base,lead,first_reuse=[],[],[]
    for n,start in enumerate(JOIN,21):
        a=z.plan(n)
        assert a['first']==start+1 and a['last']==(JOIN[n-20] if n<24 else LAST+1)
        assert a['stable'] and a['exitEnergy']==a['ceiling'] and a['dx']<(a['vmax']**2-1)//D+1
        entry=energy(start)
        assert entry==z.plan(n-1)['exitEnergy'] and isqrt(entry)**2==entry
        change=a['exitEnergy']-entry
        assert change>=0 and (a['dx']*D-change)//2>a['exitEnergy']>>5
        phase=0
        reuse=None
        for k in range(start,a['last']):
            before,after=energy(k),energy(k+1)
            assert 0<before<=a['vmax']**2<2**30
            cap=a['exitEnergy']+(a['last']-k-1)*D
            assert after==min(a['vmax']**2,before+D,cap) and after>=before-D
            assert (after==cap if n==22 else False)==(1613<=k<=1615)
            if k in (1614,1615):
                assert after==before-D
            if k!=start:
                phase-=a['de']
                if phase<0:
                    phase+=a['dx']
                    base.append(k)
                assert phase==(-a['de']*(k-start))%a['dx']
                steady=isqrt(energy(k-1))==isqrt(before)==a['vmax'] and before<=a['exitEnergy']
                assert name(k,0).startswith('reuse')==steady
                if steady and reuse is None:
                    reuse=k
            amount,rest=divmod(isqrt(before)*a['advance'],65536)
            assert rest and amount-credit in (0,1)
            if amount!=credit:
                lead.append(k)
            credit=amount
            denom=isqrt(before)+isqrt(after)
            assert (after<2**24)==(k<1557) and (4096<=denom<8192)==(k<1558)
            assert 3170<=period(k)<=4039 and (period(k)-1)*denom<32000000<=period(k)*denom
        assert phase==a['de'] and energy(a['last'])==a['exitEnergy']
        first_reuse.append(reuse)
    assert tuple(base)==BASE and tuple(lead)==LEAD and set(base).isdisjoint(lead)
    assert credit==11 and first_reuse==[1562,None,1617,1657]
    return dict(first=JOIN[0],through=LAST,joins=list(JOIN),base=base,advance=lead,
                firstReuse=first_reuse,entry=[isqrt(energy(k)) for k in JOIN],
                period=[period(k) for k in JOIN],ramp=1613,lead=credit)


def view(graph,rules):
    v=nx.subgraph_view(graph,filter_edge=lambda u,t:rules.get(u[0],t[0])==t[0])
    h=v.subgraph(nx.descendants(v,w.START)|{w.START}).copy()
    assert {u for u in h if not h[u]}=={w.END}
    return h


def restrict(graph,kind,cuts):
    if kind in LOW:
        return r.restrict(graph,kind,cuts)
    if kind in RISE:
        return prior.restrict(graph,kind[4:].lower(),cuts)
    if kind not in NEW:
        raise ValueError('Unknown high-root path')
    held=kind=='fastHeld'
    base='Base' in kind or held
    lead='Lead' in kind
    cap=kind.lower().startswith('cap') or kind=='joinCap'
    join=kind.startswith('join')
    if join:
        rules=r.j.gates('old')
        del rules[0x317be],rules[0xddb8]
        rules.update({0x2d5be:0x2d5c2,0x2d12e:0x2d130,0x2cb4c:0x2cb7c,0x2ee86:0x2eeae,
                      0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x31680,
                      0x316aa:0x316ae,0x316d4:0x316d6})
    else:
        rules=r.x.gates(base,True)
        del rules[0xe7ae]
        rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31312,
                      0x2ee86:0x2ee88 if lead else 0x2eeae,0x2eea8:0x2eeaa})
        if held:
            rules[0x2d458]=0x2d45e
        elif base or lead:
            rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                          0x2ee36:0x2ee68})
    rules.pop(0x2ca5a,None)
    for pc in (0x2ce02,0x2ce20,0x2ce8c):
        del rules[pc]
    if cap:
        # Keep both the rising and falling sides of boundedReducedEnergy.
        rules.update({pc:v for pc,v in r.b.gates(True).items()
                      if 0x2ab00<=pc<=0x2acff or pc in (0x2cd8a,0x2cdb2,0x2cdde)})
        del rules[0x2ac00]
        if not join:
            del rules[0x2cd66],rules[0x2dcea]
            rules.update({0x2dcfa:0x2dcfe,0x2dd1e:0x2dd20,0x2dd48:0x2dd4a})
    else:
        rules[0x2cdb2]=0x2cde2
    h=(prior.expand if join else r.x.unfold)(view(graph,rules),cuts)
    h=view(h,{0x2ca5a:0x2ca5c if kind=='mixed' else 0x2ca5e,
              0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    points={u[0] for u in h}
    assert nx.is_directed_acyclic_graph(h)
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,
                       0x2d236,0x2dd98,0x2cbaa,0xddf8,0x2cb2a,0x2cb58}
    assert (0x2aad0 in points)==cap and (0x2d1ac in points)==join
    assert (0x2d450 in points)==base and (0x2ee88 in points)==lead
    assert (0x2ee72 in points)==((base or lead) and not held)
    assert (0x2ee6a in points)==kind.endswith('New')
    for pc in (0x2d65e,0x2d694,0x2d960,0x2cc84,0x2ce3a,0xe8f4,
               0x2ca5c if kind=='mixed' else 0x2ca5e):
        p.one(h,pc)
    return h


def measure(h,op,cost,kind):
    if kind in RISE:
        return prior.measure(h,op,cost,kind[4:].lower())
    if kind.startswith('join'):
        return prior.measure(h,op,cost,'quiet')
    if kind in LOW:
        return r.measure(h,op,cost,kind)
    if kind.endswith(('New','Old')):
        return r.measure(h,op,cost,('lead' if 'Lead' in kind else 'base')+kind[-3:])
    return r.measure(h,op,cost,'plain')


def observation(args):
    capture=[]
    check=z.checked
    def record(mem):
        capture.append(bytes(mem))
        return check(mem)
    with patch.object(z,'checked',record):
        assert z.initial(args)==47
    mem,=capture
    assert b''.join(z.descriptor(mem,n) for n in range(16,22))==b''.join(r.SLOTS)
    return mem


def seed(img,mem,i,distance,offset):
    cpu=r.seed(img,i,distance,offset)
    for n in range(22,26):
        addr=z.slot(n)
        cpu.mem[addr:addr+65]=z.descriptor(mem,n)
    for k in range(r.JOIN[0],JOIN[0]):
        cpu.vector(17)
        while cpu.state()[-1]==7:
            r.service(cpu)
    assert cpu.get(0x168f)==33 and cpu.get(z.slot(20)+60,4)==1
    assert cpu.get(0x6a3,4)==energy(JOIN[0]) and cpu.get(0x694,4)==4
    assert cpu.state()==(0,8,0,0,1,0,5)
    return cpu


def check(cpu,k,before,distance,offset):
    n=segment(k)
    a=z.plan(n)
    count=k-a['first']+1
    pcs={pc:t for pc,t,_ in cpu.trace}
    target=offset+pcs[0x2d694]+1+period(k)
    assert cpu.get(0x88,2)==target and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
    assert cpu.get(0x168b,2)==z.slot(n) and cpu.get(0x168f)==53-n
    assert cpu.get(z.slot(n)+60,4)==a['dx']-count
    assert cpu.get(0x688,4)==a['dx']//2 and cpu.get(0x694,4)==(-a['de']*count)%a['dx']
    assert cpu.get(0x792,4)==a['exitEnergy'] and cpu.get(0x78f)==int(1613<=k<=1615)
    assert cpu.get(0x6a7,4)==1+(a['vmax']**2-1)//D
    assert cpu.get(0x6a3,4)==energy(k+1) and cpu.get(0x6ab,2)==isqrt(energy(k+1))
    assert cpu.get(0x78c,2)==isqrt(energy(k)) and cpu.get(0x221,4)==period(k)
    assert (0x2d450 in pcs)==(k in BASE) and (0x2ee88 in pcs)==(k in LEAD)
    assert (0x2dd98 in pcs)==name(k,distance).startswith('reuse')
    pending=before[0]+int(k in BASE+LEAD)
    lead=isqrt(energy(k))*a['advance']//65536
    mask=7 if pending else before[-1]
    assert cpu.state()==(pending,lead,0,0,1,0,mask)
    arm=k in BASE+LEAD and before[-1]==5
    assert (0x2ee72 in pcs)==arm
    if arm:
        assert cpu.samples==[pcs[0x2ee12]+1] and cpu.get(0x47)==(255+min(distance,2))%256
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if distance<2 else 27)
    elif k in BASE:
        assert k-1 in LEAD and 0x2d45a not in pcs and pending in (1,2)


def validate(img,mem,groups,cost):
    seen=set()
    for i in range(3):
        for distance in (0,1,2,255):
            offset=1600*(distance%2)
            cpu=seed(img,mem,i,distance,offset)
            for k in range(JOIN[0],LAST+1):
                cpu.put(0x35,2*int(distance%2==0))
                cpu.put(0x46,255)
                cpu.put(0x47,(255+distance)%256)
                before=cpu.state()
                cpu.vector(17)
                check(cpu,k,before,distance,offset)
                kind=name(k,distance,k in BASE and before[-1]==7)
                g,curve=groups[kind]
                p.verify(cpu,g,curve,cost)
                seen.add(kind)
                # Synthetic order. Carry the pulse or just the stop over a
                # following base step, and exercise an enabled ordinary step.
                if k in LEAD and k+1 in BASE and i:
                    if i==1:
                        r.service(cpu)
                elif k in BASE and i==1:
                    continue
                else:
                    while cpu.state()[-1]==7:
                        r.service(cpu)
            assert cpu.state()==(0,11,0,0,1,0,5)
    assert seen==set(groups)


def linked(root,archive,sources,mem):
    img,graph,cuts,op,cost=r.prepare(root,archive,sources)
    prior.division(op)
    groups={}
    for kind in LOW+RISE+NEW:
        g=restrict(graph,kind,cuts)
        groups[kind]=g,measure(g,op,cost,kind)
    validate(img,mem,groups,cost)
    return {k:curve for k,(_,curve) in groups.items()}


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    graph,join,grid=[s.load(k,f.read_bytes(),sha)
                     for (k,sha),f in zip(PINS.items(),inputs[:3],strict=True)]
    assert graph['motion']==r.trajectory() and grid['stableThrough']==47
    assert grid['scale']==0 and grid['block']==z.BLOCK
    paths=linked(root,archive,sources,observation(inputs[3:]))
    assert all(paths[k]==graph['paths'][k] for k in LOW)
    assert all(paths[k]==join['paths'][k[4:].lower()] for k in RISE)
    return dict(build=2995,motion=trajectory(),paths=paths,cases=12*(LAST+1-JOIN[0]),
                conditional=True,releaseProof=False,physicalAcceptance=False,rxProof=False)


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXPOSTX',json.dumps(run(*args),sort_keys=True))
