"""X44 #2995. One deferred reverse credit and no direction change in N81..83."""
from math import isqrt
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnextjoint as prior

x,fg,grid=prior.x,prior.fg,prior.grid
level,r,w,p,z=x.level,x.r,x.w,x.p,x.z
post=x.x
s,v,rx,timer=prior.s,prior.v,prior.rx,prior.timer
PINS={
    **{k:prior.PINS[k] for k in ('NEXTCUT','NEXTX','LATEFG','LATEGRID')},
    'NEXTJOINT':'22562330bf95415c842334b2a0374714650a3b0cc9ef8c9a8b7368df5690f139',
}
WINDOWS={81:(2271,2282),82:(2312,2317),83:(2341,2346)}
NAMES=('minus','cancel','brake','plain')


def segment(k):
    if type(k) is not int:
        raise ValueError('Expected integer X step')
    for n,(a,b) in WINDOWS.items():
        if a<=k<b:
            return n-37
    raise ValueError('Step outside N81..N83')


def energy(k):
    if k in (b for _,b in WINDOWS.values()) and type(k) is int:
        n=segment(k-1)
    else:
        n=segment(k)
    a=z.plan(n)
    return min(a['vmax']**2,a['exitEnergy']+(a['last']-k)*z.DROP)


def period(k):
    segment(k)
    return 31999999//(isqrt(energy(k))+isqrt(energy(k+1)))+1


def name(k,distance):
    if type(distance) is not int or not 0<=distance<256:
        raise ValueError('Expected OCR0A distance')
    if segment(k)==44:
        return {2271:'minus',2277:'cancel'}.get(k,'brake')
    return 'plain'


def deferred(drive,pending):
    """Branch at 0x2edec for a negative balance and at 0x2edb0 for zero."""
    raw=bytes.fromhex(drive)
    if len(raw)!=13 or type(pending) is not int or not -32768<=pending<=32767:
        raise ValueError('Expected the drive block and a signed balance')
    if pending==0:
        return True
    direction=-1 if pending<0 else 1
    return (raw[9]!=direction%256 and bool(raw[11]) and
            (pending+1)%65536<3 and raw[10]==0)


def trajectory(row):
    packet,n=row['packet'],row['n']
    first,stop=WINDOWS[packet]
    a=z.plan(n)
    if (row['step']!=first-1 or not a['stable'] or not a['first']<=first<stop<=a['last']
            or row['remaining']!=a['last']+1-first or row['pending'] or row['mask']!=(519 if n==46 else 517)
            or row['phase']!=(-a['de']*(first-a['first']))%a['dx']
            or row['energy']!=energy(first) or row['rate']!=isqrt(energy(first))
            or row['reserve']!=a['exitEnergy'] or row['lead']!=(18 if n==44 else 16)
            or row['horizon']!=(0xffffffff if n==44 else 102)):
        raise ValueError('Different starting state')
    phase,credit,balance=row['phase'],row['lead'],0
    base,advance=[],[]
    for k in range(first,stop):
        assert segment(k)==n
        rate=isqrt(energy(k))
        if n==44:
            assert energy(k+1)==energy(k)-z.DROP and rate<a['vmax']
        else:
            assert energy(k)==energy(k+1)==a['vmax']**2==a['exitEnergy']
        assert 8192<=rate+isqrt(energy(k+1))<16384 and 2195<=period(k)<=2346
        phase-=a['de']
        if phase<0:
            phase+=a['dx']
            base.append(k)
            balance+=1
            assert deferred(row['drive'],balance)
        amount,rest=divmod(rate*a['advance'],65536)
        assert amount<credit and rest and balance<=0
        change=amount+1-credit
        if change:
            advance.append([k,change])
        balance+=change
        if change:
            assert deferred(row['drive'],balance)
        credit+=change
        assert balance==-int(2271<=k<=2276)
    assert base=={81:[2277],82:[],83:[]}[packet]
    assert advance==([[2271,-1]] if n==44 else []) and not balance
    return dict(first=first,stop=stop,base=base,advance=advance,lead=credit,
                period=[period(k) for k in range(first,stop)])


def restrict(graph,kind,cuts):
    if kind not in NAMES:
        raise ValueError('Unknown E path')
    if kind in x.NAMES:
        return x.restrict(graph,kind,cuts)
    minus=kind=='minus'
    cancel=kind=='cancel'
    rules=r.x.gates(cancel,True)
    del rules[0xe7ae],rules[0xe8f4]
    rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31300,0x3130c:0x3130e,
                  0x2ee86:0x2ee88 if minus else 0x2eeae,0x2eea8:0x2eeaa})
    if minus:
        rules[0x2edec]=0x2edee
    if cancel:
        rules[0x2edb0]=0x2edb2
    rules.pop(0x2ca5a,None)
    for pc in (0x2ce02,0x2ce20,0x2ce8c):
        del rules[pc]
    rules.update({pc:v for pc,v in r.b.gates(True).items()
                  if 0x2ab00<=pc<=0x2acff or pc in (0x2cd8a,0x2cdb2,0x2cdde)})
    del rules[0x2ac2e],rules[0x2ac3a]
    del rules[0x2ab8a],rules[0x2ac00],rules[0x2cd66],rules[0x2dcea]
    rules.update({0x2dcfa:0x2dcfe,0x2dd1e:0x2dd20,0x2dd48:0x2dd4a})
    h=r.x.unfold(post.view(graph,rules),cuts)
    h=post.view(h,{0x2ca5a:0x2ca5e,0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
    points={u[0] for u in h}
    assert nx.is_directed_acyclic_graph(h)
    assert not points&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,0x2ee72,
                       0x2d236,0x2cbaa,0xddf8,0x2cb2a,0x2cb58,0x2ca5c,0x2dd98,0x2ee12}
    assert (0x2d450 in points)==cancel and (0x2ee88 in points)==minus
    assert {0x31300,0x3130e,0x2aad0,0xe802,0xe8f8}<=points
    for pc in (0x2d65e,0x2d694,0x312c8,0x3130e,0x2ee86,0xe8f4):
        p.one(h,pc)
    for pc in ((0x2edee,0x2ee0c,0x2ee76) if minus else (0x2edb2,0x2ee76) if cancel else ()):
        p.one(h,pc)
    return h


def stop(cpu):
    assert cpu.state()==(0,16,70,0,1,0,7)
    cpu.vector(21)
    assert cpu.cy-2==145 and cpu.state()==(0,16,70,0,1,0,5)


def check(cpu,k,offset,row):
    a=z.plan(segment(k))
    count=k-a['first']+1
    pcs={pc:t for pc,t,_ in cpu.trace}
    target=offset+pcs[0x2d694]+1+period(k)
    long=target>=3000
    limit=offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
    assert cpu.get(0x168b,2)==z.slot(row['n']) and cpu.get(0x168f)==row['queue'][-1]
    assert cpu.get(z.slot(row['n'])+60,4)==a['dx']-count
    assert cpu.get(0x688,4)==a['dx']//2 and cpu.get(0x694,4)==(-a['de']*count)%a['dx']
    assert cpu.get(0x792,4)==row['reserve'] and not cpu.get(0x78f)
    assert cpu.get(0x6a7,4)==row['horizon'] and cpu.get(0x78c,2)==isqrt(energy(k))
    assert cpu.get(0x6a3,4)==energy(k+1) and cpu.get(0x6ab,2)==isqrt(energy(k+1))
    assert cpu.get(0x221,4)==period(k)
    assert (0x2d450 in pcs)==(k==2277) and (0x2ee88 in pcs)==(k==2271)
    assert (0x2dd98 in pcs)==(segment(k)!=44) and 0x3130e in pcs and 0x2ee72 not in pcs
    assert cpu.state()==(-int(2271<=k<=2276),17 if k<2300 else 16,70,0,1,0,cpu.get(0x6e))
    assert cpu.mem[0xa39:0xa46].hex()==row['drive'] and not cpu.samples
    return long


def validate(img,mem,rows,extra,groups,cost):
    seen,tops=set(),set()
    for row in rows:
        first,end=WINDOWS[row['packet']]
        for i in range(3):
            for d in (0,1,2,255):
                offset=1600*(d%2)
                cpu=level.seed(img,mem,row,i,d,offset)
                cpu.mem[0xa39:0xa46]=bytes.fromhex(row['drive'])
                edges=len(cpu.edges)
                for k in range(first,end):
                    if cpu.state()[-1]==7 and k==first+i:
                        stop(cpu)
                    cpu.put(0x35,2*int(d%2==0))
                    cpu.put(0x46,255)
                    cpu.put(0x47,(255+d)%256)
                    mask=cpu.get(0x6e)
                    cpu.vector(17)
                    tops.add(check(cpu,k,offset,row))
                    assert cpu.get(0x6e)==mask and cpu.get(0x47)==(255+d)%256
                    if k==2274:
                        assert cpu.get(0xa35,2)==extra['pending']==65535
                        assert cpu.get(0xa37,2)==extra['lead']==17
                        assert cpu.get(0x694,4)==extra['phase'] and cpu.get(0x6a3,4)==extra['energy']
                    kind=name(k,d)
                    h,curve=groups[kind]
                    p.verify(cpu,h,curve,cost)
                    seen.add(kind)
                assert [e[:2] for e in cpu.edges[edges:]]==[('X',1),('X',0)]*(end-first)
                assert cpu.state()[0]==0 and cpu.state()[-1]==5
    assert seen==set(groups) and tops=={True,False}


def linked(root,archive,sources,mem,rows,extra):
    img,g,cuts,op,cost=r.prepare(root,archive,sources)
    assert op(0x2edec)==('brlt','.+2') and op(0x2edb0)==('brne','.+2')
    assert op(0x2edee)==('ldi','r18, 0xff') and op(0x2edb2)==('rjmp','.+194')
    assert op(0x2ee0c)==('breq','.+104') and op(0x2ee76)==('ret','')
    groups={}
    for kind in NAMES:
        h=restrict(g,kind,cuts)
        groups[kind]=h,level.measure(h,op,cost,kind)
    validate(img,mem,rows,extra,groups,cost)
    return {k:q for k,(_,q) in groups.items()}


def following(paths,row):
    first,stop=WINDOWS[row['packet']]
    lower=row['nextT']
    for k in range(first,stop):
        path=paths[name(k,0)]
        assert path['anchor'][0]>=572 and path['afterProbe']<128
        if lower>row['firstByte']+21*640+1919:
            raise ValueError('Unnecessary Timer1 graph')
        lower+=path['anchor'][0]+period(k)-4
    if lower<=row['firstByte']+21*640+1919:
        raise ValueError('Additional Timer1 step may meet the packet')
    return dict(packet=row['packet'],first=first,stop=stop,earliest=lower)


def run(root,archive,sources,*inputs):
    if not __debug__:
        raise ValueError('Enable assertions')
    initial,graph,front,calendar,previous=[s.load(k,f.read_bytes(),sha)
        for (k,sha),f in zip(PINS.items(),inputs[:5],strict=True)]
    assert graph['motion']==x.trajectory(initial['cuts'][:4])
    assert previous['observed'][-1]==calendar['first'][4] and calendar['through']==front['through']
    rows=initial['cuts'][4:6]+initial['extra'][1:]
    extra=initial['extra'][0]
    assert [row['packet'] for row in rows]==[81,82,83]
    assert previous['through']<rows[0]['at']<extra['at']<rows[0]['firstByte']
    assert extra['step']==2274 and extra['netE']==rows[0]['netE'] and extra['mask']==517
    assert all(row['drive']=='46240000000000000001000100' and row['neutral'] for row in rows)
    assert rows[-1]['step']==2340 and rows[-1]['nextA']==7591962
    motion=[trajectory(row) for row in rows]
    paths=linked(root,archive,sources,post.observation(inputs[5:]),rows,extra)
    assert paths['plain']==graph['paths']['plain']
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,motion=motion,paths=paths,cases=12*sum(b-a for a,b in WINDOWS.values()),
                following=[following(paths,row) for row in rows])


if __name__=='__main__':
    args=[Path(v).resolve() for v in sys.argv[1:]]
    print('WAIT_RXDEBT',json.dumps(run(*args),sort_keys=True))
