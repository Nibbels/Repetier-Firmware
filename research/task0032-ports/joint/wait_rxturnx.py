"""X44 #2995. Deceleration and deferred Advance across the N107+ receive windows."""
from functools import lru_cache
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxmorex as more, wait_rxmorecut as cut, wait_rxdebt as debt

h,prior,D=more.h,more.prior,more.D
AT=cut.CUTS[-1]
TABLE='343fe2181a530a5df384c6b3cccd24eddf518624250c9c708494cfa87d3cabb6'
PINS={'MOREX':cut.INPUTS['MOREX'],
      'MORECUT':'30feb73c0b6f4f21148558a731208a1d96cfa8638d12355d8bdea1bfb14923cd'}
DRIVE='46240000000000000001000100'
DE=(3,3,4,4,3,4,3,3,4,4,3,3,4,4,3,4,3,3,4,4,3,4,3,4)
RING=range(73,97)


def slot(n):
    if type(n) is not int or n not in RING:
        raise ValueError('Expected an N73..96 slot')
    return 0xc63+65*((n+5)%40)


def descriptor(mem,n):
    b=slot(n)
    return mem[b:b+65]


def vmax(n):
    return 7673 if n<75 else 6821 if n<79 else 6121 if n<86 else 5774 if n<93 else 5575


def dx(n):
    return 30+int(n<76 and n%2 or 76<n<97 and n%2==0)


def plan(n,repeat=0):
    if type(n) is not int or n not in RING or type(repeat) is not int or repeat:
        raise ValueError('Expected an unrepeated N73..96 slot')
    length=dx(n)
    speed=3703+length%2
    first=3171+sum(dx(i) for i in range(73,n))
    cap=vmax(n+1)**2
    return dict(first=first,last=first+length-1,dx=length,de=DE[n-73],vmax=vmax(n),
                start=speed,end=speed,advance=152 if length==30 else 147,
                exitEnergy=cap,ceiling=cap,gain=D*dx(n+1),repeats=1)


@lru_cache(None,typed=True)
def locate(step):
    if type(step) is not int or not 3200<=step<plan(96)['last']:
        raise ValueError('Expected a step in the published table')
    return next((n,0) for n in RING if step<plan(n)['last'])


def energy(k):
    if k==3200 and type(k) is int:
        return more.RATE**2
    a=plan(*locate(k-1))
    return min(a['vmax']**2,a['exitEnergy']+(a['last']-k)*D)


def delay(k):
    return 31999999//(isqrt(energy(k))+isqrt(energy(k+1)))+1


def advance(step,a,b,rate,previous):
    """The completed speed and the next line's multiplier are used on a join."""
    lead,pending,net,_=previous
    base=(-a['de']*(step-a['first']))%a['dx']<a['de']
    pending+=base
    pulse=pending>0
    if pulse:
        assert pending==1
        pending=0
        net+=1
    assert debt.deferred(DRIVE,pending)
    amount,rest=divmod(rate*b['advance'],65536)
    target=amount+int(amount<lead and rest!=0 and pending<=0)
    pending+=target-lead
    assert target<=lead and -1<=pending<=0 and debt.deferred(DRIVE,pending)
    return target,pending,net,pulse


@lru_cache(None)
def credits():
    values=[(17,0,227,False)]
    for k in range(3201,plan(RING[-1])['last']):
        values.append(advance(k,plan(*locate(k-1)),plan(*locate(k)),isqrt(energy(k)),values[-1]))
    return tuple(values)


def credit(step):
    locate(step)
    return credits()[step-3200]


def cadence(n,repeat,step):
    a=plan(n,repeat)
    if locate(step)!=(n,repeat):
        raise ValueError('Step outside the active line')
    done=step-a['first']+1
    lead,_,net,_=credit(step)
    return dict(remaining=a['dx']-done,phase=(-done*a['de'])%a['dx'],entryRate=a['vmax'],
                primary=a['dx'],rate=isqrt(energy(step+1)),completed=isqrt(energy(step)),
                delay=delay(step),reserve=a['exitEnergy'],energy=energy(step+1),
                horizon=0xffffffff if n==74 else (a['vmax']**2-1)//D+1,
                braking=int(n!=74 and energy(step+1)<a['vmax']**2),
                netE=net,lead=lead)


def initial(packet,step,size):
    n,repeat=locate(step)
    if type(size) is not int or not 3<=size<=40:
        raise ValueError('Missing successors or impossible occupancy')
    _,pending,_,pulse=credit(step)
    return cadence(n,repeat,step)|dict(packet=packet,n=n,repeat=repeat,step=step,
        mask=519 if pulse else 517,pending=pending%65536,
        drive=DRIVE,queue=[slot(n),(n+5)%40,(n+5+size)%40,size])


def validate_slot(raw,n,left):
    a=plan(n)
    if (len(raw)!=65 or raw[:4]!=bytes((207,0,0,159))
            or struct.unpack_from('<IIII',raw,4)!=(a['dx'],0,0,a['de'])
            or struct.unpack_from('<IIIHHHHIB',raw,40)!=(a['exitEnergy'],a['gain'],D//2,
                a['vmax'],a['start'],a['end'],a['advance'],left,0)):
        raise ValueError('Different published slot',n)

WINDOWS={107:(3201,3208),108:(3246,3252),109:(3277,3283),110:(3305,3310),
         111:(3342,3347),112:(3370,3375),113:(3397,3402),114:(3423,3429),
         115:(3451,3456),116:(3475,3480),117:(3502,3507),118:(3526,3532),
         119:(3559,3565),120:(3586,3591),121:(3609,3614),122:(3634,3639)}
BASE=(3202,3247,3278,3374,3452,3476,3506,3526,3559,3590,3635)
CANCEL=(3346,)
JOIN=(3201,3475,3505)
STEPS=frozenset(k for window in WINDOWS.values() for k in range(*window))


def period(k):
    if type(k) is not int or k not in STEPS:
        raise ValueError('Expected an N107..122 step')
    return delay(k)


def rounded(k):
    b=plan(*locate(k))
    amount,rest=divmod(isqrt(energy(k))*b['advance'],65536)
    assert amount<=credit(k-1)[0] and rest
    return amount<credit(k-1)[0]


def name(k,distance):
    period(k)
    if type(distance) is not int or not 0<=distance<256:
        raise ValueError('Expected OCR0A distance')
    if k==3201:
        return 'turn'
    if k in JOIN:
        return 'roundJoin' if rounded(k) else 'join'
    if k in CANCEL:
        return 'cancel'
    a=plan(*locate(k-1))
    fall=a['exitEnergy']<a['vmax']**2
    if k in BASE:
        prefix='fallBase' if fall else 'keep' if rounded(k) else 'base'
        return prefix+('Old' if distance<2 else 'New')
    if fall:
        return 'brake' if rounded(k) else 'fall'
    return 'round' if rounded(k) else 'plain'


def trajectory(packet):
    if type(packet) is not int or packet not in WINDOWS:
        raise ValueError('Expected N107..122')
    first,stop=WINDOWS[packet]
    for k in range(first,stop):
        a,b=plan(*locate(k-1)),plan(*locate(k))
        base=(-a['de']*(k-a['first']))%a['dx']<a['de']
        lead,pending,net,pulse=credit(k)
        assert base==(k in BASE+CANCEL) and pulse==(k in BASE)
        assert lead==credit(k-1)[0] and net-credit(k-1)[2]==pulse
        assert pending==-int(3342<=k<3346)
        assert (k==a['last'])==(k in JOIN)
        assert 8192<=isqrt(energy(k))+isqrt(energy(k+1))<16384
        if k in JOIN:
            assert b['first']==k+1 and a['exitEnergy']==b['vmax']**2
            assert b['dx']*D//2>b['exitEnergy']>>5
        if b['exitEnergy']<b['vmax']**2:
            assert k not in BASE or not rounded(k)
            assert 3201<=k<=3207 or 3342<=k<=3346 or 3559<=k<=3564
        else:
            assert energy(k)==energy(k+1)==b['vmax']**2
    def within(keys):
        return [k for k in keys if first<=k<stop]
    return dict(first=first,stop=stop,base=within(BASE),joins=within(JOIN),
                cancel=within(CANCEL),period=[period(k) for k in range(first,stop)])


def bind(row):
    packet=row['packet']
    shape=trajectory(packet)
    expected=initial(packet,shape['first']-1,row['queue'][-1])
    if any(row[k]!=v for k,v in expected.items()):
        raise ValueError('Different queue, cadence or credit')
    n=row['n']
    validate_slot(bytes.fromhex(row['descriptorNow']),n,row['remaining'])
    for i,field in enumerate(('successor','following'),1):
        validate_slot(bytes.fromhex(row[field]),n+i,plan(n+i)['dx'])
    return shape


def snapshot(args):
    if len(args)==1:
        raw=args[0].read_bytes()
    elif len(args)==6:
        found=[]
        def save(t,data):
            if t==AT:
                found.append(data)
        cut.observe(args,save)
        raw,=found
    else:
        raise ValueError('Expected the X3154 observation or the six simulation inputs')
    if len(raw)!=8736 or sha256(raw).hexdigest()!=cut.PINS[AT][-1]:
        raise ValueError('Different memory or registers after X3154')
    assert struct.unpack_from('<HBBB',raw,0x168b)==(more.cut.slot(72),37,25,28)
    mem=raw[:8704]
    xs=h.z.z.job.moves()
    assert sha256(b''.join(descriptor(mem,n) for n in RING)).hexdigest()==TABLE
    assert slot(75)+40*65==slot(74)+65
    for n in RING:
        a=plan(n)
        validate_slot(descriptor(mem,n),n,a['dx'])
        assert xs[n-14:n-12]==(a['first']-1373,a['last']-1372)
        if n<96:
            b=plan(n+1)
            assert b['first']==a['last']+1 and a['gain']==D*b['dx']
            assert a['exitEnergy']==min(a['vmax'],b['vmax'])**2
    assert all(plan(n)==more.plan(n) for n in (73,74,75))
    assert more.initial(107,3200,28)==initial(107,3200,28)
    return mem


def restrict(graph,kind,cuts):
    if kind in h.NAMES:
        return h.restrict(graph,kind,cuts)
    if kind in ('round','roundJoin','keepOld','keepNew'):
        return h.old.restrict(graph,{'round':'plain','roundJoin':'join'}.get(kind,kind),cuts)
    if kind in ('brake','cancel'):
        return debt.restrict(graph,kind,cuts)
    if kind not in ('turn','fall','fallBaseOld','fallBaseNew'):
        raise ValueError('Unknown braking path')
    r=h.r
    booking=kind.startswith('fallBase')
    join=kind=='turn'
    if join:
        rules=r.j.gates('old')
        del rules[0x317be],rules[0xddb8],rules[0x30de4]
        rules.update({0x2d12e:0x2d130,0x2cb4c:0x2cb7c,
                      0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x3167c,
                      0x3168c:0x31692,0x316aa:0x316ae,0x316d4:0x316d8})
    else:
        rules=r.x.gates(booking,True)
        del rules[0xe7ae],rules[0x2cd66],rules[0x2dcea]
        rules.update({0x2dcfa:0x2dcfe,0x2dd1e:0x2dd20,0x2dd48:0x2dd4a,0x2cd8a:0x2ce08})
        if booking:
            rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                          0x2ee36:0x2ee68})
    del rules[0xe8f4]
    rules.pop(0x2ca5a,None)
    for pc in (0x2ce02,0x2ce20,0x2ce8c):
        del rules[pc]
    rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31312,0x2ee86:0x2eeae})
    rules.update({pc:v for pc,v in r.b.gates(True).items()
                  if 0x2ab00<=pc<=0x2acff or pc in (0x2cdb2,0x2cdde)})
    for pc in (0x2ac2e,0x2ac3a,0x2ab8a,0x2ac00):
        del rules[pc]
    dag=(h.x.prior.expand if join else r.x.unfold)(h.x.view(graph,rules),cuts)
    dag=h.x.view(dag,{0x2ca5a:0x2ca5e,0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    points={u[0] for u in dag}
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,0x31300,
                       0x2d236,0x2cbaa,0xddf8,0x2cb2a,0x2cb58,0x2ca5c,0x2dd98,0x2ee88}
    assert (0x2d1ac in points)==join and (0x2d450 in points)==(0x2ee72 in points)==booking
    assert (0x2ee6a in points)==kind.endswith('New') and {0x2aad0,0xe802,0xe8f8}<=points
    for pc in (0x2d65e,0x2d694,0x2d960,0x312c8,0x312fe,0x31312,0x2ee86,0xe8f4):
        h.p.one(dag,pc)
    return dag


def groups(g,cuts,op,cost):
    h.x.prior.division(op)
    paths={}
    for kind in sorted({name(k,d) for k in STEPS for d in (0,2)}):
        graph=restrict(g,kind,cuts)
        measure='join' if kind in ('turn','roundJoin') else kind
        curve=h.level.measure(graph,op,cost,measure)|dict(minFull=prior.minimum(graph,op))
        paths[kind]=graph,curve
    return paths


def active(mem,n,left):
    raw=bytearray(descriptor(mem,n))
    raw[60:64]=left.to_bytes(4,'little')
    return bytes(raw)


def synthetic(mem,packet,size):
    row=initial(packet,WINDOWS[packet][0]-1,size)
    n=row['n']
    return row|dict(descriptorNow=active(mem,n,row['remaining']).hex(),
                    successor=descriptor(mem,n+1).hex(),following=descriptor(mem,n+2).hex())


def seed(img,mem,row,i,d,offset):
    with patch.multiple(more.cut,slot=slot,plan=plan):
        cpu=prior.seed(img,mem,row|dict(pending=0,braking=0),i,d,offset)
    cpu.put(0xa35,row['pending'],2)
    cpu.put(0x78f,row['braking'])
    return cpu


def service(cpu):
    pending,lead,*_=cpu.state()
    assert pending in (0,1)
    cpu.vector(21)
    assert cpu.cy-2==(231 if pending else 145)
    assert cpu.state()==(0,lead,70,0,1,0,7 if pending else 5)


def check(cpu,mem,k,d,offset,row):
    n,repeat=locate(k)
    a=cadence(n,repeat,k)
    pcs={pc:t for pc,t,_ in cpu.trace}
    target=offset+pcs[0x2d694]+1+period(k)
    long=target>=3000
    limit=offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
    assert cpu.get(0x168b,2)==slot(n) and cpu.get(0x168f)==row['queue'][-1]-(n-row['n'])
    assert cpu.get(0x168d)==(n+5)%40 and cpu.get(0x168e)==row['queue'][2]
    assert descriptor(cpu.mem,n)==active(mem,n,a['remaining'])
    assert cpu.get(0x688,4)==a['primary']//2 and cpu.get(0x694,4)==a['phase']
    assert cpu.get(0x792,4)==a['reserve'] and cpu.get(0x78f)==a['braking']
    assert cpu.get(0x796,2)==a['entryRate'] and cpu.get(0x798,4)==a['primary']
    assert cpu.get(0x6a7,4)==a['horizon'] and cpu.get(0x78c,2)==a['completed']
    assert cpu.get(0x6a3,4)==a['energy'] and cpu.get(0x6ab,2)==a['rate']
    assert cpu.get(0x221,4)==period(k)
    assert (0x2d450 in pcs)==(k in BASE+CANCEL) and (0x2ee72 in pcs)==(k in BASE)
    assert (0x2d1ac in pcs)==(k in JOIN)
    assert (0x3130e in pcs)==rounded(k) and 0x2ee88 not in pcs
    assert cpu.state()==(credit(k)[1],a['lead'],70,0,1,0,cpu.get(0x6e))
    if k in BASE:
        assert cpu.get(0x6e)==7 and cpu.samples==[pcs[0x2ee12]+1]
        assert cpu.get(0x46)==(255+min(d,2))%256
        assert cpu.get(0x47)==(cpu.get(0x46)+37)%256
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if d<2 else 27)
    return long,limit>target


def validate(img,mem,rows,paths,cost):
    seen,tops=set(),set()
    cases=0
    for row in rows:
        window=WINDOWS[row['packet']]
        for i in range(3):
            for d in (0,1,2,255):
                offset=1600*(d%2)
                cpu=seed(img,mem,row,i,d,offset)
                if cpu.state()[-1]==7 and not i:
                    service(cpu)
                for k in range(*window):
                    cpu.put(0x35,2*int(d%2==0))
                    if k in BASE:
                        assert cpu.state()[-1]==5
                        cpu.put(0x46,255)
                        cpu.put(0x47,(255+d)%256)
                        with patch.object(h.r,'service',service),h.old.lead.pulse(cpu) as events:
                            cpu.vector(17)
                        assert events==[231]
                    else:
                        cpu.vector(17)
                    tops.add(check(cpu,mem,k,d,offset,row))
                    kind=name(k,d)
                    graph,curve=paths[kind]
                    h.p.verify(cpu,graph,curve,cost)
                    assert cpu.cy>=curve['minFull']
                    seen.add(kind)
                    cases+=1
                    if cpu.state()[-1]==7 and not (i and k in BASE):
                        service(cpu)
                if cpu.state()[-1]==7:
                    service(cpu)
                assert cpu.state()==(0,row['lead'],70,0,1,0,5)
    assert seen==set(paths) and tops=={(a,b) for a in (True,False) for b in (True,False)}
    return cases


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    previous,state=[h.x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:2],strict=True)]
    assert previous['motion']==[more.bind(row) for row in state['cuts']]
    row=state['cuts'][-1]
    assert row['at']==AT and row['memory']==cut.PINS[AT][-1]
    mem=snapshot(inputs[2:])
    assert descriptor(mem,73).hex()==row['successor']
    assert descriptor(mem,74).hex()==row['following']
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    paths=groups(g,cuts,op,cost)
    assert all(previous['paths'][k]==paths[k][1] for k in h.NAMES)
    rows=[synthetic(mem,p,s) for p in WINDOWS for s in (3,27,40)]
    assert all(bind(row)==trajectory(row['packet']) for row in rows)
    cases=validate(img,mem,rows,paths,cost)
    assert cases==36*len(STEPS)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,table=TABLE,at=AT,motion=[trajectory(k) for k in WINDOWS],
                cases=cases,paths={k:q for k,(_,q) in paths.items()})


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXTURNX',json.dumps(run(*args),sort_keys=True))
