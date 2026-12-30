"""X44 #2995. Published 7673 grid and Timer1 paths for packets N84..90."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnextx as old, wait_rxnextcut as cut

r,w,p,z,level=old.r,old.w,old.p,old.z,old.level
x=old.x
AT=7590407
BLOCK='8e49d41e4c4e1eeabbba30dcc612543cbad2648894cb9c1f6421ca97f01d2d9b'
RATE=7673
PERIOD=31999999//(2*RATE)+1
WINDOWS={84:(2386,2392),85:(2419,2425),86:(2456,2462),87:(2488,2494),
         88:(2524,2530),89:(2558,2564),90:(2591,2598)}
BASE=(2386,2424,2460,2493,2562,2592)
JOIN=(2561,2591)
NAMES=('plain','join','baseOld','baseNew')
PINS={'NEXTCUT':old.PINS['NEXTCUT'],'RASTERZ':x.PINS['RASTERZ'],
      'NEXTX':'6b7295a35791ac2f0dca10c4b9163c352f81e55b5bf3c0b9fdcb7e826c96d26a'}


def slot(n):
    if type(n) is not int or not 48<=n<=56:
        raise ValueError('Expected an N48..N56 entry')
    return 4016+65*(n-48)


def descriptor(mem,n):
    a=slot(n)
    return bytes(mem[a:a+65])


def plan(n):
    slot(n)
    first=2379+((n-48)*61)//2
    dx=30+n%2
    de=(4,4,3,4,3,4,3,3,4)[n-48]
    return dict(first=first,last=first+dx-1,dx=dx,de=de,vmax=RATE,advance=147 if n%2 else 152,
                exitEnergy=RATE**2,gain=z.DROP*(60 if n==55 else 61-dx))


def validate_slot(raw,n,left):
    a=plan(n)
    nominal=3703+n%2
    if (len(raw)!=65 or raw[:4]!=bytes((207,32 if n==56 else 0,0,159))
            or struct.unpack_from('<IIII',raw,4)!=(a['dx'],0,0,a['de'])
            or struct.unpack_from('<IIIHHHHIB',raw,40)!=(RATE**2,a['gain'],z.DROP//2,
                RATE,nominal,nominal,a['advance'],left,0)):
        raise ValueError('Different active grid entry',n)


def snapshot(args):
    if len(args)==1:
        raw=args[0].read_bytes()
    elif len(args)==6:
        found=[]
        sample=cut.sample
        def capture(cpu,pc,n):
            row=sample(cpu,pc,n)
            if row['at']==AT:
                found.append(bytes(cpu.mem)+bytes(cpu.r))
            return row
        with patch.object(cut,'sample',capture):
            cut.observe(args)
        raw,=found
    else:
        raise ValueError('Expected an observation or the six NEXTCUT inputs')
    if len(raw)!=8736 or sha256(raw).hexdigest()!=cut.PINS[AT][2]:
        raise ValueError('Different memory or registers after X2340')
    mem=raw[:8704]
    assert sha256(mem[slot(48):slot(56)+65]).hexdigest()==BLOCK
    assert slot(48)==z.slot(48) and RATE**2==58874929
    xs=z.z.job.moves()
    for n in range(48,57):
        a=plan(n)
        validate_slot(descriptor(mem,n),n,a['dx'])
        assert xs[n-15:n-13]==(a['first']-1373,a['last']-1372)
        if n<52:
            assert z.plan(n)['exitEnergy']<a['exitEnergy']==z.plan(n)['ceiling']
    assert xs[43]-xs[42]==30 and plan(55)['gain']==2*30*z.DROP
    return mem


def segment(k):
    if type(k) is not int or not any(a<=k<b for a,b in WINDOWS.values()):
        raise ValueError('Expected a step inside packets N84..90')
    return next(n for n in range(48,56) if plan(n)['first']-1<=k<plan(n)['last'])


def name(k,distance):
    segment(k)
    if type(distance) is not int or not 0<=distance<256:
        raise ValueError('Expected OCR0A distance')
    if k in JOIN:
        return 'join'
    return ('baseOld' if distance<2 else 'baseNew') if k in BASE else 'plain'


def period(k):
    segment(k)
    return PERIOD


def trajectory(packet):
    if type(packet) is not int or packet not in WINDOWS:
        raise ValueError('Expected N84..90')
    first,stop=WINDOWS[packet]
    n=packet-36
    a=plan(n)
    assert a['first']<=first<=a['last']
    phase=(-a['de']*(first-a['first']))%a['dx']
    booked,joins=[],[]
    for k in range(first,stop):
        phase-=a['de']
        if phase<0:
            phase+=a['dx']
            booked.append(k)
        if k==a['last']:
            assert not phase
            joins.append(k)
            n+=1
            a=plan(n)
            assert a['dx']*z.DROP//2>a['exitEnergy']>>5
        assert segment(k)==n and a['exitEnergy']==RATE**2
        amount,rest=divmod(RATE*a['advance'],65536)
        assert amount==17 and rest and PERIOD==2086
    assert booked==[k for k in BASE if first<=k<stop]
    assert joins==[k for k in JOIN if first<=k<stop]
    return dict(first=first,stop=stop,base=booked,joins=joins,period=PERIOD)


def initial(packet,size=30):
    n=packet-36
    a=plan(n)
    step=WINDOWS[packet][0]-1
    head=(n+5)%40
    return dict(n=n,step=step,packet=packet,remaining=a['last']-step,
                phase=(-a['de']*(step-a['first']+1))%a['dx'],mask=517,pending=0,lead=17,
                horizon=(RATE**2-1)//z.DROP+1,delay=PERIOD,energy=RATE**2,reserve=RATE**2,
                completed=RATE,rate=RATE,entryRate=RATE,braking=0,primary=a['dx'],
                queue=[slot(n),head,(head+size)%40,size],drive='46240000000000000001000100')


def bind(row):
    """Match the later active slot and the next two slots to the movement proof."""
    packet=row['packet']
    shape=trajectory(packet)
    size=row['queue'][-1]
    if not 3<=size<=40 or any(row[k]!=v for k,v in initial(packet,size).items()):
        raise ValueError('Different active segment or credit')
    n=row['n']
    for i,field in enumerate(('descriptorNow','successor','following')):
        validate_slot(bytes.fromhex(row[field]),n+i,plan(n+i)['dx'] if i else row['remaining'])
    return shape


def restrict(graph,kind,cuts):
    if kind not in NAMES:
        raise ValueError('Unknown constant-rate path')
    if kind=='plain':
        return old.fast.restrict(graph,'reuse',cuts)
    if kind=='join':
        rules=r.j.gates('old')
        del rules[0x317be],rules[0xddb8],rules[0x30de4],rules[0x2ca5a]
        rules.update({0x2d5be:0x2d5c2,0x2d12e:0x2d130,0x2cb4c:0x2cb7c,0x2ee86:0x2eeae,
                      0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x31680,
                      0x3168c:0x31692,0x316aa:0x316ae,0x316d4:0x316d6})
        for pc in (0x2ce02,0x2ce20,0x2ce8c):
            del rules[pc]
    else:
        rules=r.x.gates(True,True)
        del rules[0xe7ae]
        rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31312,0x2edf6:0x2ee0e,
                      0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,0x2ee36:0x2ee68,
                      0x2dcea:0x2dcee,0x2dcfa:0x2dcfe,0x2dd48:0x2dd4c,0x2dd50:0x2dd54,
                      0x2dd68:0x2dd6c,0x2dd70:0x2dd74,0x2dd94:0x2dd98})
    del rules[0xe8f4]
    h=x.view(graph,rules)
    if kind=='join':
        h=x.prior.expand(h,cuts)
        h=x.view(h,{0x2ca5a:0x2ca5e,0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    points={u[0] for u in h}
    assert nx.is_directed_acyclic_graph(h)
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,0x31300,
                       0x2d236,0x2cbaa,0xddf8,0x2cb2a,0x2cb58,0x2aad0,0x2ca5c,0x2ee88}
    assert (0x2d1ac in points)==(kind=='join') and (0x2dd98 in points)==(kind!='join')
    assert (0x2d450 in points)==(0x2ee72 in points)==kind.startswith('base')
    assert (0x2ee6a in points)==kind.endswith('New') and {0xe802,0xe8f8}<=points
    for pc in (0x2d65e,0x2d694,0x2d960,0x312c8,0x312fe,0x31312,0x2ee86,0xe8f4):
        p.one(h,pc)
    return h


def service(cpu):
    pending,credit,*_=cpu.state()
    assert pending in (0,1) and credit==17
    cpu.vector(21)
    assert cpu.cy-2==(231 if pending else 145)
    assert cpu.state()==(0,17,70,0,1,0,7 if pending else 5)


def seed(img,mem,row,i,d,offset):
    with patch.object(z,'plan',plan),patch.object(z,'slot',slot),patch.object(z,'descriptor',descriptor):
        cpu=level.seed(img,mem,row|dict(top=3200),i,d,offset)
    cpu.mem[0xa39:0xa46]=bytes.fromhex(row['drive'])
    return cpu


def check(cpu,k,distance,offset,row):
    n=segment(k)
    a=plan(n)
    count=k-a['first']+1
    pcs={pc:t for pc,t,_ in cpu.trace}
    target=offset+pcs[0x2d694]+1+PERIOD
    long=target>=3000
    limit=offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
    assert cpu.get(0x168b,2)==slot(n) and cpu.get(0x168f)==row['queue'][-1]-(n-row['n'])
    assert cpu.get(slot(n)+60,4)==a['dx']-count
    assert cpu.get(0x688,4)==a['dx']//2 and cpu.get(0x694,4)==(-a['de']*count)%a['dx']
    assert cpu.get(0x792,4)==cpu.get(0x6a3,4)==RATE**2 and not cpu.get(0x78f)
    assert cpu.get(0x6a7,4)==129 and cpu.get(0x6ab,2)==cpu.get(0x78c,2)==RATE
    assert cpu.get(0x221,4)==PERIOD and (0x2d450 in pcs)==(k in BASE)
    assert (0x2dd98 in pcs)==(k not in JOIN)
    assert 0x31300 not in pcs and 0x2ee88 not in pcs
    assert cpu.state()==(0,17,70,0,1,0,cpu.get(0x6e))
    assert (0x2ee72 in pcs)==(k in BASE)
    if k in BASE:
        assert cpu.get(0x6e)==7 and cpu.samples==[pcs[0x2ee12]+1]
        assert cpu.get(0x46)==(255+min(distance,2))%256
        assert cpu.get(0x47)==(cpu.get(0x46)+37)%256
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if distance<2 else 27)
    return long,limit>target


def validate(img,mem,groups,cost):
    seen,tops=set(),set()
    for packet,window in WINDOWS.items():
        for i in range(3):
            row=initial(packet,(3,30,40)[i])
            for d in (0,1,2,255):
                offset=1600*(d%2)
                cpu=seed(img,mem,row,i,d,offset)
                for k in range(*window):
                    cpu.put(0x35,2*int(d%2==0))
                    if k in BASE:
                        cpu.put(0x46,255)
                        cpu.put(0x47,(255+d)%256)
                        with patch.object(r,'service',service),old.lead.pulse(cpu) as events:
                            cpu.vector(17)
                        assert events==[231]
                    else:
                        cpu.vector(17)
                    tops.add(check(cpu,k,d,offset,row))
                    kind=name(k,d)
                    h,curve=groups[kind]
                    p.verify(cpu,h,curve,cost)
                    seen.add(kind)
                    if cpu.state()[-1]==7 and not (i and k in BASE):
                        service(cpu)
                if cpu.state()[-1]==7:
                    service(cpu)
                assert cpu.state()==(0,17,70,0,1,0,5)
    assert seen==set(groups) and tops=={(a,b) for a in (True,False) for b in (True,False)}


def linked(root,archive,sources,mem):
    img,g,cuts,op,cost=r.prepare(root,archive,sources)
    x.prior.division(op)
    assert op(0x312fe)==('brge','.+18') and op(0xe8f4)==('brcs','.+2')
    groups={}
    for kind in NAMES:
        h=restrict(g,kind,cuts)
        groups[kind]=h,level.measure(h,op,cost,kind)
    validate(img,mem,groups,cost)
    return {k:q for k,(_,q) in groups.items()}


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    state,grid,previous=[x.s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:3],strict=True)]
    assert previous['motion']==old.trajectory(state['cuts'][:4])
    assert state['extra'][-1]['at']==AT and state['extra'][-1]['memory']==cut.PINS[AT][2]
    assert grid['scale']==0 and grid['range']['lastZero']>=plan(56)['last']-1372
    assert grid['stableThrough']==47 and grid['block']==z.BLOCK
    mem=snapshot(inputs[3:])
    paths=linked(root,archive,sources,mem)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,block=BLOCK,at=AT,motion=[trajectory(q) for q in WINDOWS],paths=paths,
                cases=12*sum(b-a for a,b in WINDOWS.values()))


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXHIGHX',json.dumps(run(*args),sort_keys=True))
