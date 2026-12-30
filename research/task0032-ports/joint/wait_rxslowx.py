"""X44 #2995. Thirteen-step Advance across N123..138 and the next lower caps."""
from functools import lru_cache
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxturnx as prior, wait_rxturncut as cut

h,D,prior_plan=prior.h,prior.D,prior.plan
AT=cut.CUTS[-1]
TABLE='d2ebbaf8866f1e487a09b70a1b2ff3fb9ef09901f520f993fe134bce3968066f'
PINS={'TURNX':'15b64062205f2f9cc947f795280fb0a30a7994f87eb722a2a992e77f2476bb31',
      'TURNCUT':'4e4120fe4d2d524391233fae337dc551d5d1965fa1e30c274a559de6a32a349e'}
RING=range(88,106)
DE=prior.DE[88-73:]+(3,4,3,3,4,3,4,4,3)


def slot(n):
    if type(n) is not int or n not in RING:
        raise ValueError('Expected an N88..105 slot')
    return cut.slot(n)


def descriptor(mem,n):
    b=slot(n)
    return mem[b:b+65]


def plan(n,repeat=0):
    if type(n) is not int or n not in RING or type(repeat) is not int or repeat:
        raise ValueError('Expected an unrepeated N88..105 slot')
    if n<=96:
        return prior_plan(n)
    dx=30+int(n>=99 and n%2==1)
    first=3903+30*(n-97)+max(0,(n-98)//2)
    speed=3703+dx%2
    cap=(5575 if n<99 else 5420)**2
    return dict(first=first,last=first+dx-1,dx=dx,de=DE[n-88],vmax=5575 if n<100 else 5420,
                start=speed,end=speed,advance=152 if dx==30 else 147,
                exitEnergy=cap,ceiling=cap,gain=D*(30 if n==97 else 61-dx),repeats=1)


@lru_cache(None,typed=True)
def locate(step):
    if type(step) is not int or not 3632<=step<plan(105)['last']:
        raise ValueError('Expected a step in the published table')
    return next((n,0) for n in RING if step<plan(n)['last'])


def energy(k):
    a=plan(*locate(k-1))
    return min(a['vmax']**2,a['exitEnergy']+(a['last']-k)*D)


def delay(k):
    return 31999999//(isqrt(energy(k))+isqrt(energy(k+1)))+1


def credit(step):
    n,repeat=locate(step)
    a=plan(n,repeat)
    done=step-a['first']+1
    base=sum(DE[:n-88])+(a['de']*done+a['dx']-1)//a['dx']
    pulse=done!=0 and (-a['de']*(done-1))%a['dx']<a['de']
    return 13,0,272+base,pulse


def cadence(n,repeat,step):
    a=plan(n,repeat)
    if locate(step)!=(n,repeat):
        raise ValueError('Step outside the active line')
    done=step-a['first']+1
    return dict(remaining=a['dx']-done,phase=(-done*a['de'])%a['dx'],entryRate=a['vmax'],
                primary=a['dx'],rate=isqrt(energy(step+1)),completed=isqrt(energy(step)),
                delay=delay(step),reserve=a['exitEnergy'],energy=energy(step+1),
                horizon=(a['vmax']**2-1)//D+1,braking=int(energy(step+1)<a['vmax']**2),
                netE=credit(step)[2],lead=13)


def initial(packet,step,size):
    n,repeat=locate(step)
    if type(size) is not int or not 3<=size<=40:
        raise ValueError('Missing successors or impossible occupancy')
    return cadence(n,repeat,step)|dict(packet=packet,n=n,repeat=repeat,step=step,
        mask=519 if credit(step)[3] else 517,pending=0,drive=prior.DRIVE,
        queue=[slot(n),(n+5)%40,(n+5+size)%40,size])


def validate_slot(raw,n,left):
    a=plan(n)
    if (len(raw)!=65 or raw[:4]!=bytes((207,0,0,159))
            or struct.unpack_from('<IIII',raw,4)!=(a['dx'],0,0,a['de'])
            or struct.unpack_from('<IIIHHHHIB',raw,40)!=(a['exitEnergy'],a['gain'],D//2,
                a['vmax'],a['start'],a['end'],a['advance'],left,0)):
        raise ValueError('Different published slot',n)


WINDOWS={123:(3658,3663),124:(3688,3693),125:(3715,3720),126:(3738,3743),
         127:(3765,3770),128:(3796,3801),129:(3818,3824),130:(3841,3845),
         131:(3868,3873),132:(3899,3904),133:(3930,3934),134:(3959,3965),
         135:(4000,4005),136:(4029,4034),137:(4049,4053),138:(4074,4078)}
BASE=(3659,3689,3742,3765,3818,3842,3872,3903,3933,3963,4004,4031,4075)
JOIN=(3658,3688,3719,3841,3871,3902,3932,3962)
CANCEL=()
STEPS=frozenset(k for window in WINDOWS.values() for k in range(*window))


def period(k):
    if type(k) is not int or k not in STEPS:
        raise ValueError('Expected an N123..138 step')
    return delay(k)


def rounded(k):
    amount,rest=divmod(isqrt(energy(k))*plan(*locate(k))['advance'],65536)
    assert amount in (12,13) and rest
    return amount==12


def name(k,distance):
    period(k)
    if type(distance) is not int or not 0<=distance<256:
        raise ValueError('Expected OCR0A distance')
    a=plan(*locate(k))
    cap=a['exitEnergy']<a['vmax']**2
    if k in JOIN:
        return 'capJoin' if cap else 'roundJoin' if rounded(k) else 'join'
    if k in BASE:
        prefix='cap' if cap else 'keep' if rounded(k) else 'base'
        return prefix+('Old' if distance<2 else 'New')
    if cap:
        return 'cap'
    return 'round' if rounded(k) else 'plain'


def trajectory(packet):
    if type(packet) is not int or packet not in WINDOWS:
        raise ValueError('Expected N123..138')
    first,stop=WINDOWS[packet]
    for k in range(first,stop):
        a,b=plan(*locate(k-1)),plan(*locate(k))
        assert (k==a['last'])==(k in JOIN)
        assert credit(k)[-1]==(k in BASE)
        assert energy(k)==energy(k+1)==b['vmax']**2
        assert 8192<=2*b['vmax']<16384
        if b['exitEnergy']<b['vmax']**2:
            assert rounded(k) and (3765<=k<3770 or 3962<=k<3965)
        if k in JOIN:
            assert b['first']==k+1 and a['exitEnergy']==b['vmax']**2
            assert b['dx']*D//2>b['exitEnergy']>>5
    def within(keys):
        return [k for k in keys if first<=k<stop]
    return dict(first=first,stop=stop,base=within(BASE),joins=within(JOIN),
                cancel=[],period=[period(k) for k in range(first,stop)])


def position(packet,step):
    if packet not in WINDOWS or step!=WINDOWS[packet][0]-1:
        raise ValueError('Expected the step preceding an RX window')
    correction=-int(packet==138)
    return dict(z=[256+correction,256,0,correction,correction],xyz=[step-1372,0,256+correction])


def bind(row):
    packet=row['packet']
    shape=trajectory(packet)
    expected=initial(packet,shape['first']-1,row['queue'][-1])|position(packet,row['step'])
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
        cut.observe(args,save,{AT},AT+1)
        raw,=found
    else:
        raise ValueError('Expected the X3633 observation or the six simulation inputs')
    if len(raw)!=8736 or sha256(raw).hexdigest()!=cut.PINS[AT][-1]:
        raise ValueError('Different memory or registers after X3633')
    assert struct.unpack_from('<HBBB',raw,0x168b)==(slot(88),13,1,28)
    mem=raw[:8704]
    xs=h.z.z.job.moves()
    assert initial(122,3633,28)==prior.initial(122,3633,28)
    validate_slot(descriptor(mem,88),88,25)
    table=prior.active(mem,88,31)+b''.join(descriptor(mem,n) for n in RING[1:])
    assert sha256(table).hexdigest()==TABLE
    for n in RING:
        a=plan(n)
        if n>88:
            validate_slot(descriptor(mem,n),n,a['dx'])
        assert xs[n-14:n-12]==(a['first']-1373,a['last']-1372)
        if n<105:
            b=plan(n+1)
            assert b['first']==a['last']+1 and a['gain']==D*b['dx']
            assert a['exitEnergy']==min(a['vmax'],b['vmax'])**2
    return mem


def check_credit():
    """Bridge the rate drops between packets as an arithmetic invariant."""
    assert credit(3633)==prior.credit(3633)
    for k in range(3634,max(STEPS)+1):
        a,b=plan(*locate(k-1)),plan(*locate(k))
        rate=isqrt(energy(k))
        assert prior.advance(k,a,b,rate,credit(k-1))==credit(k)
        assert rounded(k)==(rate*b['advance']<13*65536)
        if k<plan(96)['last']:
            assert credit(k)==prior.credit(k) and energy(k)==prior.energy(k)


def restrict(graph,kind,cuts):
    if kind in ('cap','capOld','capNew'):
        return h.level.restrict(graph,kind,cuts)
    if kind!='capJoin':
        return prior.restrict(graph,kind,cuts)
    # X3962 has unequal entry/exit energy, but retains the finite horizon.
    rules=h.r.j.gates('old')
    del rules[0x317be],rules[0xddb8],rules[0x30de4],rules[0x2ca5a],rules[0xe8f4]
    for pc in (0x2ce02,0x2ce20,0x2ce8c):
        del rules[pc]
    rules.update({0x2d5be:0x2d5c2,0x2d12e:0x2d130,0x2cb4c:0x2cb7c,0x2ee86:0x2eeae,
                  0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x3167c,
                  0x3168c:0x31692,0x316aa:0x316ae,0x316d4:0x316d6,
                  0x312f0:0x312f2,0x312fe:0x31300,0x3130c:0x3130e})
    rules.update({pc:v for pc,v in h.r.b.gates(True).items()
                  if 0x2ab00<=pc<=0x2acff or pc in (0x2cdb2,0x2cdde)})
    for pc in (0x2ac2e,0x2ac3a,0x2ab8a,0x2ac00):
        del rules[pc]
    dag=h.x.prior.expand(h.x.view(graph,rules),cuts)
    dag=h.x.view(dag,{0x2ca5a:0x2ca5e,0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    points={u[0] for u in dag}
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,0x2d450,
                       0x2d236,0x2cbaa,0xddf8,0x2cb2a,0x2cb58,0x2ca5c,0x2dd98,0x2ee88,0x2ee72}
    assert {0x2d1ac,0x3130e,0x2aad0,0xe802,0xe8f8,0x3167c,0x316d6}<=points
    return dag


def groups(g,cuts,op,cost):
    h.x.prior.division(op)
    paths={}
    for kind in sorted({name(k,d) for k in STEPS for d in (0,2)}):
        graph=restrict(g,kind,cuts)
        measure='join' if kind in ('capJoin','roundJoin') else kind
        curve=h.level.measure(graph,op,cost,measure)|dict(minFull=prior.prior.minimum(graph,op))
        paths[kind]=graph,curve
    return paths


def synthetic(mem,packet,size):
    row=initial(packet,WINDOWS[packet][0]-1,size)
    n=row['n']
    raw=bytearray(descriptor(mem,n))
    raw[60:64]=row['remaining'].to_bytes(4,'little')
    return row|position(packet,row['step'])|dict(descriptorNow=raw.hex(),successor=descriptor(mem,n+1).hex(),
                    following=descriptor(mem,n+2).hex())


def validate(img,mem,rows,paths,cost):
    with patch.multiple(prior,slot=slot,plan=plan,locate=locate,cadence=cadence,credit=credit,
                        rounded=rounded,period=period,name=name,descriptor=descriptor,
                        WINDOWS=WINDOWS,BASE=BASE,JOIN=JOIN,CANCEL=CANCEL):
        return probes(img,mem,rows,paths,cost)


def probes(img,mem,rows,paths,cost):
    seen,tops=set(),set()
    cases=0
    for row in rows:
        window=WINDOWS[row['packet']]
        assert row['mask']==517
        z=struct.pack('<iiiii',*row['z'])
        for i in range(3):
            for d in (0,1,2,255):
                offset=1600*(d%2)
                cpu=prior.seed(img,mem,row,i,d,offset)
                cpu.mem[0x45e:0x472]=z
                for k in range(*window):
                    cpu.put(0x35,2*int(d%2==0))
                    if k in BASE:
                        assert cpu.state()[-1]==5
                        cpu.put(0x46,255)
                        cpu.put(0x47,(255+d)%256)
                        with patch.object(h.r,'service',prior.service),h.old.lead.pulse(cpu) as events:
                            cpu.vector(17)
                        assert events==[231]
                    else:
                        cpu.vector(17)
                    tops.add(prior.check(cpu,mem,k,d,offset,row))
                    assert cpu.mem[0x45e:0x472]==z
                    kind=name(k,d)
                    graph,curve=paths[kind]
                    h.p.verify(cpu,graph,curve,cost)
                    assert cpu.cy>=curve['minFull']
                    assert period(k)+curve['anchor'][0]-4>=3000
                    seen.add(kind)
                    cases+=1
                    if cpu.state()[-1]==7 and not (i and k in BASE):
                        prior.service(cpu)
                if cpu.state()[-1]==7:
                    prior.service(cpu)
                assert cpu.state()==(0,row['lead'],70,0,1,0,5)
    assert seen==set(paths) and tops=={(True,False),(True,True)}
    return cases


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    previous,state=[h.x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:2],strict=True)]
    assert previous['motion']==[prior.bind(row) for row in state['cuts']]
    row=state['cuts'][-1]
    assert row['at']==AT and row['memory']==cut.PINS[AT][-1]
    mem=snapshot(inputs[2:])
    assert descriptor(mem,88).hex()==row['descriptorNow']
    assert descriptor(mem,89).hex()==row['successor']
    assert descriptor(mem,90).hex()==row['following']
    check_credit()
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    paths=groups(g,cuts,op,cost)
    assert all(previous['paths'][k]==paths[k][1] for k in paths if not k.startswith('cap'))
    rows=[synthetic(mem,p,s) for p in WINDOWS for s in (3,29,40)]
    assert all(bind(row)==trajectory(row['packet']) for row in rows)
    cases=validate(img,mem,rows,paths,cost)
    assert cases==36*len(STEPS)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,table=TABLE,at=AT,motion=[trajectory(k) for k in WINDOWS],
                cases=cases,paths={k:q for k,(_,q) in paths.items()})


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXSLOWX',json.dumps(run(*args),sort_keys=True))
