"""X44 #2995. Rising grid rates on N25..N28 and the short TOP path."""
from math import isqrt
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpostjoin as post

x,timer=post.x,post.timer
z,r,s,p,w=x.z,x.r,x.r.s,x.p,x.w
D=x.D
JOIN=(1677,1707,1738,1768)
LAST=1798
BASE=(1678,1685,1693,1700,1708,1718,1728,1739,1749,1759,1769,1776,1784,1792)
LEAD=(1680,1691,1701,1720,1733,1739,1754,1779)
CARRY={1680:1678,1693:1691,1701:1700,1720:1718,1779:1776}
NAMES=('plain','join','reuse','baseHeld','leadHeld')+tuple(
    a+b for a in ('base','lead','both') for b in ('Old','New'))
PINS={
    'POSTX':post.PINS['POSTX'],
    'POSTJOIN':'5320e59c7d0ab8767d83564a220c6c8883b951b838ea0c3350e9e7046611109a',
    'POSTFG':post.PINS['POSTFG'],
}


def segment(k):
    if type(k) is not int or not JOIN[0]<=k<=LAST:
        raise ValueError('Expected X1677..X1798')
    return 24+sum(k>=a for a in JOIN)


def energy(k):
    if type(k) is not int or not JOIN[0]<=k<=LAST+1:
        raise ValueError('Expected X1677..X1799')
    return min(5048**2+(k-JOIN[0])*D,8875**2)


def period(k):
    segment(k)
    return 31999999//(isqrt(energy(k))+isqrt(energy(k+1)))+1


def name(k,distance,held=False):
    segment(k)
    if type(distance) is not int or not 0<=distance<256 or type(held) is not bool:
        raise ValueError('Expected unsigned OCR0A distance and Boolean pending state')
    if held and k not in CARRY:
        raise ValueError('Unexpected COMPA carry')
    if k in JOIN:
        return 'join'
    if k not in BASE+LEAD:
        return 'reuse' if energy(k-1)==8875**2 else 'plain'
    prefix='both' if k in BASE and k in LEAD else 'base' if k in BASE else 'lead'
    return prefix+('Held' if held else 'Old' if distance<2 else 'New')


def kinds(k):
    return sorted({name(k,d,h) for d in (0,2) for h in (False,k in CARRY)})


def trajectory():
    assert x.LAST+1==JOIN[0] and x.energy(JOIN[0])==energy(JOIN[0])
    credit=x.trajectory()['lead']
    base,lead,reuse=[],[],[]
    for n,start in enumerate(JOIN,25):
        a=z.plan(n)
        assert a['first']==start+1 and a['last']==(JOIN[n-24] if n<28 else LAST+1)
        assert a['stable'] and a['exitEnergy']==a['ceiling']==a['vmax']**2==8875**2
        gap=a['exitEnergy']-energy(start)
        budget=a['dx']*D
        assert gap>0 and (budget<gap)==(n<28)
        if n==28:
            assert 0<=(budget-gap)//2<=a['exitEnergy']>>5
        phase=0
        for k in range(start,a['last']):
            before,after=energy(k),energy(k+1)
            assert after==min(a['vmax']**2,before+D)
            if k!=start:
                phase-=a['de']
                if phase<0:
                    phase+=a['dx']
                    base.append(k)
                assert phase==(-a['de']*(k-start))%a['dx']
                steady=isqrt(energy(k-1))==isqrt(before)==a['vmax']
                assert (name(k,1)=='reuse')==steady
                if steady:
                    reuse.append(k)
            amount,rest=divmod(isqrt(before)*a['advance'],65536)
            assert rest and amount-credit in (0,1)
            if amount!=credit:
                lead.append(k)
            credit=amount
            denom=isqrt(before)+isqrt(after)
            assert 2**24<=after<2**30 and 8192<=denom<32768
            assert 1803<=period(k)<=3156 and (period(k)-1)*denom<32000000<=period(k)*denom
        assert phase==a['de']
    assert tuple(base)==BASE and tuple(lead)==LEAD and set(base)&set(lead)=={1739}
    assert credit==19 and reuse==list(range(1795,1799))
    return dict(first=JOIN[0],through=LAST,joins=list(JOIN),base=base,advance=lead,
                firstReuse=reuse[0],entry=[isqrt(energy(k)) for k in JOIN],
                period=[period(k) for k in JOIN],lead=credit)


def restrict(graph,kind,cuts):
    if kind not in NAMES:
        raise ValueError('Unknown accelerating path')
    join=kind=='join'
    reuse=kind=='reuse'
    base=kind.startswith(('base','both'))
    lead=kind.startswith(('lead','both'))
    held=kind.endswith('Held')
    if join:
        rules=r.j.gates('old')
        del rules[0x317be],rules[0xddb8]
        rules.update({0x2d5be:0x2d5c2,0x2d12e:0x2d130,0x2cb4c:0x2cb7c,0x2ee86:0x2eeae,
                      0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x31680,
                      0x3168c:0x3168e,0x316d4:0x316d8,0x316e8:0x316ea})
    else:
        rules=r.x.gates(base,True)
        del rules[0xe7ae]
        rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31312,
                      0x2ee86:0x2ee88 if lead else 0x2eeae,
                      0x2eea8:0x2eeae if held or base else 0x2eeaa})
        if held and base:
            rules[0x2d458]=0x2d45e
        elif (base or lead) and not held:
            rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                          0x2ee36:0x2ee68})
    del rules[0xe8f4]
    if reuse:
        rules.update({0x2dcea:0x2dcee,0x2dcfa:0x2dcfe,0x2dd48:0x2dd4c,0x2dd50:0x2dd54,
                      0x2dd68:0x2dd6c,0x2dd70:0x2dd74,0x2dd94:0x2dd98})
        h=x.view(graph,rules)
    else:
        rules.pop(0x2ca5a,None)
        for pc in (0x2ce02,0x2ce20,0x2ce8c):
            del rules[pc]
        rules[0x2cdb2]=0x2cde2
        h=(x.prior.expand if join else r.x.unfold)(x.view(graph,rules),cuts)
        h=x.view(h,{0x2ca5a:0x2ca5e,0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    points={u[0] for u in h}
    assert nx.is_directed_acyclic_graph(h)
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,
                       0x2d236,0x2cbaa,0xddf8,0x2cb2a,0x2cb58,0x2aad0,0x2ca5c}
    assert (0x2d1ac in points)==join and (0x2dd98 in points)==reuse
    assert (0x2d450 in points)==base and (0x2ee88 in points)==lead
    assert (0x2ee72 in points)==((base or lead) and not held)
    assert (0x2ee6a in points)==kind.endswith('New')
    assert {0xe802,0xe8f8}<=points
    if join:
        assert {0x316ac,0x316d8,0x316fe}<=points
    for pc in (0x2d65e,0x2d694,0x2d960,0xe8f4,0x2dd98 if reuse else 0x2ca5e):
        p.one(h,pc)
    return h


def measure(g,op,cost,kind):
    restore={}
    if kind=='join':
        restore=s.RESTORE.copy()
        del restore[0x8b68]
        restore[0x30f04]=(0x30efc,28,True)
    with patch.object(s,'RESTORE',restore):
        low,up=s.windows(g,op)
    # The optional early A gate counts for the maximum only.
    low={v for v in low if v[0]!=0xe7ba}
    with patch.object(w,'guaranteed',return_value=low):
        curve=w.curves(g,op,cost)
    nx.set_edge_attributes(g,{(u,z):int(z in up) for u,z in g.edges},'admissions')
    slots=nx.dag_longest_path_length(g,weight='admissions')
    def at(pc):
        q,=(u for u in g if u[0]==pc)
        return q
    def span(a,b):
        area=(nx.descendants(g,a)|{a})&(nx.ancestors(g,b)|{b})
        return (nx.shortest_path_length(g,a,b,weight='weight'),
                nx.dag_longest_path_length(g.subgraph(area)))
    def stamp(pc,extra=0):
        return [w.ADMIT+extra+n for n in span(w.START,at(pc))]
    def after(pc,extra=0):
        return span(at(pc),w.END)[1]+w.RETI-extra
    stops=(0xe802,0xe8f8)
    probes=(0xe83c,0xe8fa)
    writes=(0xe854,0xe912)
    for pc in stops:
        assert at(pc) in low and not up&nx.descendants(g,at(pc))
    row=dict(**curve,slots=slots,head=stamp(0xe792,2)[1],x=stamp(0x2d65e),anchor=stamp(0x2d694),
             last=max(stamp(v)[1] for v in stops),probe=max(stamp(v)[1] for v in probes),
             write=max(stamp(v,2)[1] for v in writes),afterAnchor=after(0x2d694),
             afterProbe=max(after(v) for v in probes),afterWrite=max(after(v,2) for v in writes))
    if kind.endswith(('New','Old')):
        opening=0x3131c if kind.startswith('lead') else 0x2d5c2
        sample,arm,gate=(p.one(g,pc) for pc in (0x2ee12,0x2ee72,opening))
        assert gate in low and not up&nx.descendants(g,sample)&nx.ancestors(g,gate)
        d=9 if kind.endswith('Old') else 27
        assert span(sample,arm)==(d-2,d-2)
        row.update(read=stamp(0x2ee12,1),arm=stamp(0x2ee72,2),firstOpen=stamp(opening),
                   minAfterRead=span(sample,w.END)[0]+w.RETI-1,
                   toOpen=[n-2 for n in span(arm,gate)])
        if kind.startswith('both'):
            row['toAdvance']=span(gate,p.one(g,0x2eea4))[1]
    return row


def seed(img,mem,i,distance,offset):
    cpu=x.seed(img,mem,i,distance,offset)
    for n in range(26,30):
        addr=z.slot(n)
        cpu.mem[addr:addr+65]=z.descriptor(mem,n)
    for k in range(x.JOIN[0],JOIN[0]):
        cpu.vector(17)
        while cpu.state()[-1]==7:
            r.service(cpu)
    assert cpu.get(0x168f)==29 and cpu.get(z.slot(24)+60,4)==1
    assert cpu.get(0x6a3,4)==energy(JOIN[0]) and cpu.get(0x694,4)==4
    assert cpu.state()==(0,11,0,0,1,0,5)
    return cpu


def check(cpu,k,before,distance,offset):
    n=segment(k)
    a=z.plan(n)
    count=k-a['first']+1
    pcs={pc:t for pc,t,_ in cpu.trace}
    target=offset+pcs[0x2d694]+1+period(k)
    long=target>=3000
    limit=offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
    assert cpu.get(0x168b,2)==z.slot(n) and cpu.get(0x168f)==53-n
    assert cpu.get(z.slot(n)+60,4)==a['dx']-count
    assert cpu.get(0x688,4)==a['dx']//2 and cpu.get(0x694,4)==(-a['de']*count)%a['dx']
    assert cpu.get(0x792,4)==a['exitEnergy'] and not cpu.get(0x78f)
    assert cpu.get(0x6a7,4)==(0 if n==28 else 1+(a['vmax']**2-1)//D)
    assert cpu.get(0x6a3,4)==energy(k+1) and cpu.get(0x6ab,2)==isqrt(energy(k+1))
    assert cpu.get(0x78c,2)==isqrt(energy(k)) and cpu.get(0x221,4)==period(k)
    assert (0x2d450 in pcs)==(k in BASE) and (0x2ee88 in pcs)==(k in LEAD)
    assert (0x2dd98 in pcs)==(k>=1795)
    pending=before[0]+int(k in BASE)+int(k in LEAD)
    lead=isqrt(energy(k))*a['advance']//65536
    mask=7 if pending else before[-1]
    assert cpu.state()==(pending,lead,0,0,1,0,mask)
    arm=k in BASE+LEAD and before[-1]==5
    assert (0x2ee72 in pcs)==arm
    if arm:
        assert cpu.samples==[pcs[0x2ee12]+1] and cpu.get(0x47)==(255+min(distance,2))%256
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if distance<2 else 27)
    elif k in BASE+LEAD:
        assert k in CARRY and 0x2d45a not in pcs and pending in (1,2)
    return long,limit>target


def validate(img,mem,groups,cost):
    seen,tops=set(),set()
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
                tops.add(check(cpu,k,before,distance,offset))
                kind=name(k,distance,k in BASE+LEAD and before[-1]==7)
                g,curve=groups[kind]
                p.verify(cpu,g,curve,cost)
                seen.add(kind)
                # Synthetic pending pulse and pending stop. Only the time
                # argument can limit how long a credit actually survives.
                if i and any(a<=k<b for b,a in CARRY.items()):
                    if i==1 and k in CARRY.values():
                        r.service(cpu)
                else:
                    while cpu.state()[-1]==7:
                        r.service(cpu)
            assert cpu.state()==(0,19,0,0,1,0,5)
    assert seen==set(groups) and tops=={(a,b) for a in (True,False) for b in (True,False)}


def linked(root,archive,sources,mem):
    img,graph,cuts,op,cost=r.prepare(root,archive,sources)
    x.prior.division(op)
    groups={}
    for kind in NAMES:
        g=restrict(graph,kind,cuts)
        groups[kind]=g,measure(g,op,cost,kind)
    validate(img,mem,groups,cost)
    return {k:curve for k,(_,curve) in groups.items()}


def double(paths,response,b,o):
    # At X1739 a second OCIE0A start would require the first pulse and
    # then its stop before the Advance read. Bound from pulse selection.
    q=timer.service.q
    gap,grid,wrap,_=q.PERIOD
    cap=min(gap-1,grid-response['compb'],wrap-response['overflow'])
    (_,_,_,tx),(a,_,_,rx)=q.quota(cap)
    assert a==231 and cap<gap
    own=max(paths[k]['toAdvance'] for k in ('bothOld','bothNew'))
    work=own+a+b+o+rx+tx*timer.service.s.TX
    if work>=cap:
        raise ValueError('Possible second OCIE0A start on X1739')
    return dict(cap=cap,work=work,own=own)


def separation(delay):
    gap=post.span.rx.GAP
    single=max(row[-1] for row in r.n.a.limits(delay).values())
    sample,d,_=r.c.e.A['pulse']
    paired=3*(sample+1+64*(d+1)+delay)+145
    groups=sorted(set(BASE+LEAD)-set(CARRY))
    seconds={start:end for end,start in CARRY.items()}
    assert len(seconds)==len(CARRY)
    singles,pairs=[],[]
    for k,target in zip(groups,groups[1:]+[LAST+1],strict=True):
        target=min([target]+[m for m in JOIN if m>k])
        end=seconds.get(k,k)
        assert k<=end<target
        def distance(first):
            return sum(period(i)+568 for i in range(first+1,target))
        # If OCIE0A is still set at the second credit, both pulses
        # and the final stop are bounded from the FIRST read. Otherwise
        # only one fresh pulse and its stop remain from the SECOND read.
        if k!=end or k in BASE and k in LEAD:
            pairs.append(distance(k))
        if k!=1739:
            singles.append(distance(end))
    if min(singles)<=single+gap or min(pairs)<=paired+gap:
        raise ValueError('Possible COMPA carry between groups')
    return dict(single=single,nearest=min(singles),double=paired,nearestDouble=min(pairs))


def timing(paths,previous,initial,front):
    curves=[*paths.values(),*previous.values()]
    assert all(t['minimum']>5 and t['anchor'][0]>=572 for t in curves)
    b,o=post.calendar.calendar()
    heavy=max(t for _,_,t in b)
    overflow=max(t for _,_,t in o)
    assert (heavy,overflow)==(498,85)
    service,prices=x.prior.response(curves,front,heavy,overflow)
    assert service==initial['service']
    pair=double(paths,service,heavy,overflow)
    lag=heavy+front[0]+6
    wall=timer.service.service(max(t['full'] for t in curves),14700,True)
    lower=initial['following']
    flags={}
    for k in range(JOIN[0],LAST+1):
        if k in JOIN or k in (1708,1716,1750,1760):
            flags[str(k)]=lower
        lower+=min(timer.interval(paths[q],period(k),lag,wall)[0] for q in kinds(k))
    assert lower<post.calendar.END
    return dict(earliest=flags,following=lower,lag=lag,wall=wall,prices=prices,
                service=service,separation=separation(service['compa']),simultaneous=pair)


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    graph,join,fg=[x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:3],strict=True)]
    assert graph['motion']==x.trajectory() and join['through']==fg['through']==post.calendar.END
    paths=linked(root,archive,sources,x.observation(inputs[3:]))
    data={label:timing(paths,graph['paths'],join[label],fg[label])
          for label in ('thermal','bedOff','narrow')}
    return dict(build=2995,motion=trajectory(),paths=paths,cases=12*(LAST+1-JOIN[0]),
                conditional=True,releaseProof=False,physicalAcceptance=False,rxProof=False,**data)


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXFASTX',json.dumps(run(*args),sort_keys=True))
