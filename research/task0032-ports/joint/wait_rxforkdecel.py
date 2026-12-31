"""X44 #2995. The two deceleration intervals in the last 200 ms packets."""
import json
from math import isqrt
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkflat as flat, wait_rxforkmovezero as steady

m,tm=steady.m,steady.tm
h,turn=m.h,m.turn
PINS={k:flat.PINS[k] for k in ('FORKFGSPAN','FORKZ')}
# First X, final X of this line, cap, exit, gain, lead, active slot.
PLAN={258:(8148,8168,6080,5405,152,14,235),262:(8243,8260,5405,4306,147,12,238)}


def energy(n,k):
    first,last,cap,exit_rate,*_=PLAN[n]
    if type(k) is not int or not first-1<=k<=first+5:
        raise ValueError('Step outside deceleration window')
    return min(cap**2,exit_rate**2+(last-k)*m.D)


def step(n,k):
    first,last,cap,exit_rate,gain,lead,_=PLAN[n]
    if not first<=k<first+5:
        raise ValueError('Missing deceleration step')
    done,after=(isqrt(energy(n,x)) for x in (k,k+1))
    dx=30+int(gain==147)
    base=(last-k+1)*3%dx<3
    amount,rest=divmod(done*gain,65536)
    assert rest and amount+int(amount<lead)==lead and (base==(k==8149))
    assert 8192<=done+after<16384 and exit_rate<cap
    assert (amount<lead)==(n==262)
    kinds=['fallBaseNew','fallBaseOld'] if base else ['brake' if amount<lead else 'fall']
    return dict(x=k,period=31999999//(done+after)+1,kinds=kinds,
                completed=done,rate=after,energy=energy(n,k+1),braking=int(energy(n,k+1)<cap**2))


def start(n,row,raw):
    first,last,cap,exit_rate,gain,lead,head=PLAN[n]
    dx=30+int(gain==147)
    part=raw[m.slot(head):m.slot(head)+65]
    assert row['step']==first-1==row['xyz'][0]+1372 and row['n']==head
    assert row['queue']==[m.slot(head),(head+5)%40,(head+5+row['minimum'])%40,row['minimum']]
    assert row['minimum']>=3 and row['mask']==517 and row['nextA'] is None
    assert row['drive']==turn.DRIVE and row['neutral'] and not row['pending'] and row['lead']==lead
    assert row['z']==[251,256,0,-5,-5] and row['reserve']==exit_rate**2
    assert row['horizon']==(cap**2-1)//m.D+1 and row['energy']==energy(n,first)
    assert row['rate']==isqrt(row['energy']) and row['completed']==isqrt(energy(n,first-1))
    assert row['braking']==int(row['energy']<cap**2) and row['entryRate']==cap
    assert row['remaining']==last-first+1 and row['phase']==row['remaining']*3%dx
    assert part.hex()==row['descriptorNow'] and part[:4]==bytes((207,0,0,159))
    assert struct.unpack_from('<IIII',part,4)==(dx,0,0,3)
    assert struct.unpack_from('<IHHHHIB',part,48)==(m.D//2,cap,3703+dx%2,3703+dx%2,
                                                      gain,row['remaining'],0)
    assert int.from_bytes(part[40:44],'little')==row['reserve']
    assert m.cut.retire(row,raw)==row['nextT']


def shape(n,row,raw,events,paths):
    start(n,row,raw)
    first,_,_,_,_,_,_=PLAN[n]
    steps=[step(n,k) for k in range(first,first+5)]
    levels=list(m.fork.job.heights(m.fork.job.profile(),(first-1373,first+4-1372)))
    assert levels==[-5+(n==262)]*6
    r={k:row[k] for k in ('at','firstByte','through','nextT','nextA')}
    r.update(first=first,stop=first+5,level=-5,levels=levels,needsZTiming=n==262,
             steps=steps,period=[s['period'] for s in steps],positive=[8149] if n==258 else [],
             booking=None,reverse=None,lag=872)
    r['zTiming']=steady.attach(r,row,raw,events)
    flag=r['nextT']
    wall=tm.timer.service.service(max(p['full'] for p in paths.values()),14700,n==258)
    for s in steps:
        group={k:paths[k] for k in s['kinds']}
        assert all(('arm' in p)==(s['x']==8149) for p in group.values())
        if s['x']==8149:
            read=flag+min(p['read'][0] for p in group.values())
            room=min(p['beforeRound'] for p in group.values())-198
            assert row['compa'][-1][-1]+tm.GAP<read and room>0
            r['booking']=dict(x=s['x'],room=room,read=read,kind='pulse',
                              inside=tm.pulse.inside(group),next=read+tm.distance('pulse')[0])
        s['flag']=flag
        flag+=min(tm.timer.interval(p,s['period'],r['lag'],wall)[0] for p in group.values())
    assert steps[-1]['flag']<=r['through']<flag
    return r|dict(excluded=flag,margin=flag-r['through'],wall=wall)


def linked(cpu,raw,row,s,offset,d):
    k=s['x']
    n=row['n']
    pcs={pc:t for pc,t,_ in cpu.trace}
    target=offset+pcs[0x2d694]+1+s['period']
    long=target>=3000
    limit=offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==k-1372
    assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
    assert cpu.mem[0x168b:0x1690]==raw[0x168b:0x1690]
    expected=bytearray(raw[m.slot(n):m.slot(n)+65])
    left=row['remaining']-(k-row['step'])
    expected[60:64]=left.to_bytes(4,'little')
    assert cpu.mem[m.slot(n):m.slot(n)+65]==expected
    assert cpu.get(0x688,4)==row['primary']//2 and cpu.get(0x694,4)==left*3%row['primary']
    for address,size,field in ((0x792,4,'reserve'),(0x796,2,'entryRate'),(0x798,4,'primary'),
                               (0x6a7,4,'horizon')):
        assert cpu.get(address,size)==row[field]
    for address,size,field in ((0x78f,1,'braking'),(0x78c,2,'completed'),(0x6a3,4,'energy'),
                               (0x6ab,2,'rate'),(0x221,4,'period')):
        assert cpu.get(address,size)==s[field]
    assert (0x2d450 in pcs)==(0x2ee72 in pcs)==(k==8149) and 0x2d1ac not in pcs
    if k==8149:
        assert cpu.samples==[pcs[0x2ee12]+1]
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if d<2 else 27)
    assert cpu.state()[:6]==(0,row['lead'],70,0,1,0)


def probes(img,raw,row,steps,groups,cost):
    seen=set()
    count=0
    for i in range(3):
        for d in (0,1,2,255):
            offset=1600*(d%2)
            cpu=h.r.n.seed(img,i,d,offset)
            cpu.mem[0x200:0x1690]=raw[0x200:0x1690]
            cpu.put(0x6e,5)
            cpu.put(0x88,row['top'],2)
            assert cpu.state()==(0,row['lead'],70,0,1,0,5)
            for s in steps:
                cpu.put(0x35,2*int(d%2==0))
                cpu.put(0x46,255)
                cpu.put(0x47,(255+d)%256)
                if s['x']==8149:
                    with patch.object(h.r,'service',turn.service),h.old.lead.pulse(cpu) as events:
                        cpu.vector(17)
                    assert events==[231]
                    kind,=(k for k in s['kinds'] if k.endswith('Old' if d<2 else 'New'))
                else:
                    cpu.vector(17)
                    kind,=s['kinds']
                dag,q=groups[kind]
                h.p.verify(cpu,dag,q,cost)
                assert cpu.cy>=q['minFull']
                linked(cpu,raw,row,s,offset,d)
                if cpu.state()[-1]==7 and s['x']>=8149+i:
                    m.charge(cpu,145)
                seen.add(kind)
                count+=1
            assert cpu.state()[-1]==5
    assert seen=={k for s in steps for k in s['kinds']}
    return count


def run(root,archive,sources,snapshots,traces,*inputs):
    fgs,z=flat.rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS)
    m.fork.anchors(sources)
    rows=steady.boot.read(snapshots,200,steady.PAGES[200])
    with patch.dict(steady.TRANSITIONS,{200:((8229,-4,33750,8260),)}):
        events=steady.transitions(200,rows,snapshots)
    assert events[0]['flag']==z['branches']['200']['changes'][-1]['flag']
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    h.x.prior.division(op)
    groups={}
    for name in ('fall','fallBaseOld','fallBaseNew','brake'):
        dag=turn.restrict(g,name,cuts)
        q=h.level.measure(dag,op,cost,name)
        groups[name]=dag,q|dict(minFull=turn.prior.minimum(dag,op))
    paths={k:q for k,(_,q) in groups.items()}
    actual=flat.v.host.actual
    data=actual.load(traces/'pause-200.json',actual.PINS[200][0])
    records={}
    for n in PLAN:
        row=fgs['branches']['200']['cuts'][str(n)]
        raw=(snapshots/f"200-{row['at']}").read_bytes()
        assert rows[row['at']]['memory']==row['memory']
        r=shape(n,row,raw,events,paths)
        count=probes(img,raw,row,r['steps'],groups,cost)
        assert count==60
        proof=flat.packet(row,r,paths,fgs[row['curve']],22)
        measured=flat.tr.review(data,r['firstByte'],22,proof['byRun'],68+22*(n-15))
        records[n]=dict(motion=r,cases=count,rx=proof,measured=measured)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,packets=records,paths=paths,z=events[0])


if __name__=='__main__':
    print('WAIT_RXFORKDECEL',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
