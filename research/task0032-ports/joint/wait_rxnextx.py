"""X44 #2995. Positive E and Advance at 8522 in the N77..80 windows."""
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxfastx as fast, wait_rxnextcut as cut, wait_rxlead as lead, wait_rxlevelx as level

r,w,p,z=fast.r,fast.w,fast.p,fast.z
x=fast.x
RATE=8522
PERIOD=31999999//(2*RATE)+1
NAMES=('plain','join','keepOld','keepNew')
BASE=(2089,2135,2172,2216)
JOIN=(2134,)
START=(2089,2130,2170,2210)
COUNT=7
PINS={
    'NEXTCUT':'2d9da95787289c4416a18d3007bb1ed8f7a03dade47c3c487e4d040cbaeff7df',
    'FASTX':'6e06e3166ba7d8aad14f14f5319cee5f68922ed633a85b5046a727dd6543e099',
}


def segment(k):
    if type(k) is not int or not any(a<=k<a+COUNT for a in START):
        raise ValueError('Expected an X step inside N77..80')
    return next(n for n in range(38,43) if z.plan(n)['first']-1<=k<z.plan(n)['last'])


def name(k,distance):
    segment(k)
    if type(distance) is not int or not 0<=distance<256:
        raise ValueError('Expected OCR0A distance')
    if k in JOIN:
        return 'join'
    if k not in BASE:
        return 'plain'
    return 'keepOld' if distance<2 else 'keepNew'


def trajectory(rows):
    assert [a['packet'] for a in rows]==list(range(77,81))
    bookings,joins=[],[]
    for row,start in zip(rows,START,strict=True):
        assert row['step']+1==start and row['n']==segment(start)
        assert row['lead']==20 and row['pending']==0 and row['mask']==0x205
        assert row['energy']==row['reserve']==RATE**2 and row['delay']==PERIOD==1878
        assert row['completed']==row['rate']==RATE and row['horizon']==159
        phase=row['phase']
        n=row['n']
        for k in range(start,start+COUNT):
            a=z.plan(n)
            assert a['stable'] and a['exitEnergy']==a['ceiling']==a['vmax']**2==RATE**2
            assert phase==(-a['de']*(k-a['first']))%a['dx']
            phase-=a['de']
            if phase<0:
                phase+=a['dx']
                bookings.append(k)
            if k==a['last']:
                assert not phase and n==39
                joins.append(k)
                n+=1
                a=z.plan(n)
                assert a['dx']*x.D//2>a['exitEnergy']>>5
            assert segment(k)==n
            amount,rest=divmod(RATE*a['advance'],65536)
            assert amount==19 and rest
        assert start<=bookings[-1]<start+COUNT
    assert tuple(bookings)==BASE and tuple(joins)==JOIN
    return dict(first=list(START),count=COUNT,base=bookings,joins=joins,rate=RATE,lead=20,period=PERIOD)


def restrict(graph,kind,cuts):
    if kind not in NAMES:
        raise ValueError('Unknown constant-rate path')
    booking=kind.startswith('keep')
    if kind=='join':
        rules=r.j.gates('old')
        del rules[0x317be],rules[0xddb8]
        rules.update({0x2d5be:0x2d5c2,0x2d12e:0x2d130,0x2cb4c:0x2cb7c,0x2ee86:0x2eeae,
                      0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x31680,
                      0x3168c:0x31692,0x316aa:0x316ae,0x316d4:0x316d6})
        del rules[0x2ca5a]
        for pc in (0x2ce02,0x2ce20,0x2ce8c):
            del rules[pc]
    else:
        rules=r.x.gates(booking,True)
        del rules[0xe7ae]
        rules.update({0x2d5be:0x2d5c2,0x2dcea:0x2dcee,0x2dcfa:0x2dcfe,0x2dd48:0x2dd4c,
                      0x2dd50:0x2dd54,0x2dd68:0x2dd6c,0x2dd70:0x2dd74,0x2dd94:0x2dd98})
        if booking:
            rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                          0x2ee36:0x2ee68})
    del rules[0xe8f4]
    rules.update({0x312f0:0x312f2,0x312fe:0x31300,0x3130c:0x3130e})
    h=x.view(graph,rules)
    if kind=='join':
        h=x.prior.expand(h,cuts)
        h=x.view(h,{0x2ca5a:0x2ca5e,0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    points={u[0] for u in h}
    assert nx.is_directed_acyclic_graph(h)
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,
                       0x2d236,0x2cbaa,0xddf8,0x2cb2a,0x2cb58,0x2aad0,0x2ca5c,0x2ee88}
    assert (0x2d1ac in points)==(kind=='join') and (0x2dd98 in points)==(kind!='join')
    assert (0x2d450 in points)==(0x2ee72 in points)==booking
    assert (0x2ee6a in points)==kind.endswith('New') and {0xe802,0xe8f8}<=points
    for pc in (0x2d65e,0x2d694,0x2d960,0x312c8,0x312fe,0x31300,0x3130e,0x2ee86,0xe8f4):
        p.one(h,pc)
    return h


def check(cpu,k,distance,offset,row):
    n=segment(k)
    a=z.plan(n)
    count=k-a['first']+1
    pcs={pc:t for pc,t,_ in cpu.trace}
    target=offset+pcs[0x2d694]+1+PERIOD
    long=target>=3000
    limit=offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
    assert cpu.get(0x168b,2)==z.slot(n) and cpu.get(0x168f)==row['queue'][-1]-(n-row['n'])
    assert cpu.get(z.slot(n)+60,4)==a['dx']-count
    assert cpu.get(0x688,4)==a['dx']//2 and cpu.get(0x694,4)==(-a['de']*count)%a['dx']
    assert cpu.get(0x792,4)==cpu.get(0x6a3,4)==RATE**2 and not cpu.get(0x78f)
    assert cpu.get(0x6a7,4)==159 and cpu.get(0x6ab,2)==cpu.get(0x78c,2)==RATE
    assert cpu.get(0x221,4)==PERIOD and (0x2d450 in pcs)==(k in BASE)
    assert (0x2dd98 in pcs)==(k not in JOIN)
    assert 0x3130e in pcs and 0x2ee88 not in pcs and cpu.state()==(0,20,0,0,1,0,cpu.get(0x6e))
    assert (0x2ee72 in pcs)==(k in BASE)
    if k in BASE:
        assert cpu.get(0x6e)==7 and cpu.samples==[pcs[0x2ee12]+1]
        assert cpu.get(0x46)==(255+min(distance,2))%256
        assert cpu.get(0x47)==(cpu.get(0x46)+37)%256
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if distance<2 else 27)
    return long,limit>target


def validate(img,mem,rows,groups,cost):
    seen,tops=set(),set()
    for row in rows:
        for i in range(3):
            for distance in (0,1,2,255):
                offset=1600*(distance%2)
                cpu=level.seed(img,mem,row,i,distance,offset)
                for k in range(row['step']+1,row['step']+1+COUNT):
                    cpu.put(0x35,2*int(distance%2==0))
                    if k in BASE:
                        cpu.put(0x46,255)
                        cpu.put(0x47,(255+distance)%256)
                        with lead.pulse(cpu) as events:
                            cpu.vector(17)
                        assert events==[231]
                    else:
                        cpu.vector(17)
                    tops.add(check(cpu,k,distance,offset,row))
                    kind=name(k,distance)
                    g,curve=groups[kind]
                    p.verify(cpu,g,curve,cost)
                    seen.add(kind)
                    if cpu.state()[-1]==7 and not (i and k in BASE):
                        r.service(cpu)
                if cpu.state()[-1]==7:
                    r.service(cpu)
                assert cpu.state()==(0,20,0,0,1,0,5)
    assert seen==set(groups) and tops=={(a,b) for a in (True,False) for b in (True,False)}
    # Deliberately suppress the mandatory COMPA. The linked binary then
    # consumes the positive credit by reducing Advance. This is a negative
    # control for the opening argument, outside the timed executions.
    cpu=level.seed(img,mem,rows[0],0,2,0)
    cpu.vector(17)
    assert cpu.state()==(0,19,0,0,1,0,7) and any(t[0]==0x2ee88 for t in cpu.trace)


def linked(root,archive,sources,mem,rows):
    img,graph,cuts,op,cost=r.prepare(root,archive,sources)
    x.prior.division(op)
    assert op(0x312fe)==('brge','.+18') and op(0x3130c)==('brlt','.+4')
    assert op(0xe8f4)==('brcs','.+2')
    groups={}
    gates={}
    for kind in NAMES:
        g=restrict(graph,kind,cuts)
        curve=level.measure(g,op,cost,kind)
        if kind.startswith('keep'):
            gates[kind]=curve['beforeRound']
        groups[kind]=g,curve
    validate(img,mem,rows,groups,cost)
    return {k:curve for k,(_,curve) in groups.items()},gates


def following(paths,row):
    start=row['step']+1
    lower=row['nextT']
    for k in range(start,start+COUNT):
        anchor=min(paths[name(k,d)]['anchor'][0] for d in (0,2))
        lower+=anchor+PERIOD-4
    if lower<=row['firstByte']+21*640+1919:
        raise ValueError('Additional Timer1 step may meet the packet')
    return dict(packet=row['packet'],first=start,stop=start+COUNT,earliest=lower)


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    initial,graph=[x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:2],strict=True)]
    assert graph['motion']==fast.trajectory() and initial['prior']==cut.LATECUT
    rows=initial['cuts'][:4]
    motion=trajectory(rows)
    paths,gates=linked(root,archive,sources,x.observation(inputs[2:]),rows)
    return dict(build=2995,motion=motion,paths=paths,gates=gates,cases=12*COUNT*len(rows),
                following=[following(paths,row) for row in rows],
                conditional=True,releaseProof=False,physicalAcceptance=False,rxProof=False)


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXNEXTX',json.dumps(run(*args),sort_keys=True))
