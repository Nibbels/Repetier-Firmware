"""X44 #2995. Recover the remaining 500 ms motion windows N258..273."""
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path
import struct
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkmovezero as zero, wait_rxforkidleup as up, wait_rxforkidlearm as arm

m,h,tm=zero.m,zero.h,zero.tm
PINS={**up.PINS,'FORKZ':'4ce910ede834a464573fc03abe748e2cc3328473b6758f3adf309144b9f50c82'}
CHANGE=(8229,-4,34750,8266)
RATES={241:2947,242:3503,243:3402,244:3640,245:3640,246:3640,247:3640}
PULSES=(8207,8240,8283,8301,8352,8367)


def line(row,raw,xs,n):
    part=raw[m.slot(n):m.slot(n)+65]
    assert part.hex()==row[('descriptorNow','successor','following')[n-row['n']]]
    number=m.fork.line(500,n)
    start,end=(v+1372 for v in xs[number-15:number-13])
    dx,dy,dz,de=struct.unpack_from('<IIII',part,4)
    reserve,_,half,rate,entry,exit_rate,gain,left,task=struct.unpack_from('<IIIHHHHIB',part,40)
    assert part[:4]==bytes((207,0,0,159)) and not task
    assert dx==end-start and dx in (30,31) and not dy and not dz and de in (3,4)
    assert gain==(147 if dx==31 else 152) and half==m.D//2 and rate==RATES[n]
    # The grid word, not the nominal integer vEnd, is the reservation.
    assert reserve==(3402**2 if n==242 else rate**2)
    assert 0<entry<=rate and 0<exit_rate<=rate and left==(end-row['step'] if n==row['n'] else dx)
    horizon=(rate**2-1)//m.D+1
    assert dx>=horizon
    return dict(n=n,start=start+1,last=end,dx=dx,de=de,advance=gain,second=False,
                rate=rate,reserve=reserve,entry=entry,horizon=horizon)


def next_energy(active,energy,left):
    """Use the distance cap even at the constant 3503 rate."""
    target=active['rate']**2
    reserve=active['reserve']
    if not 0<left<=active['dx'] or energy>target or not 0<reserve<=target:
        raise ValueError('Different interior energy or distance')
    end=min(energy+m.D,target)
    if reserve<target and left<=active['horizon']:
        cap=reserve+(left-1)*m.D
        if cap<=end:
            raise ValueError('Brake becomes reachable')
    return end


def shape(row,raw,xs,changes):
    if (len(raw)!=8736 or sha256(raw).hexdigest()!=row['memory']
            or row['pending'] or row['nextA'] is not None or row['mask']!=517
            or not row['neutral'] or row['drive']!=m.turn.DRIVE or raw[0xaa2]):
        raise ValueError('Different E profile or motion image')
    head=row['n']
    size=row['queue'][-1]
    assert row['queue']==[m.slot(head),(head+5)%40,(head+5+size)%40,size] and 3<=size<=40
    active=line(row,raw,xs,head)
    rate=active['rate']
    assert row['rate']==row['completed']==rate==row['entryRate'] and row['energy']==rate**2
    assert row['reserve']==active['reserve'] and row['horizon']==active['horizon'] and not row['braking']
    first=row['step']+1
    assert row['remaining']==active['last']-first+1
    assert row['phase']==row['remaining']*active['de']%active['dx']
    z=row['z'][-1]
    m.cut.tc.same(row,m.cut.tc.settled(first-1,z,z))
    m.cut.tc.timer(row)
    flag=m.cut.retire(row,raw)
    x=first
    lines=[active]
    steps,joins,positive=[],[],[]
    while flag<=row['through']:
        left=active['last']-x+1
        assert active['start']<=x<=active['last'] and active['rate']==rate
        base=left*active['de']%active['dx']<active['de']
        join=left==1
        if join:
            joins.append(x)
            active=line(row,raw,xs,head+1)
            assert not base and x in (8229,8351) and active['start']==x+1
            assert active['entry']==rate and active['last']+1==line(row,raw,xs,head+2)['start']
            lines.append(active)
            names=['join']
        else:
            capped=active['reserve']<rate**2
            assert not capped or left-1<=active['horizon']
            name='cap' if capped else 'reuse'
            names=[name+'Base'+s for s in ('New','Old')] if base else [name]
        if base:
            positive.append(x)
        assert base==(x in PULSES)
        lead,frac=divmod(rate*active['advance'],65536)
        assert frac and lead==row['lead']
        energy=next_energy(active,rate**2,active['last']-x)
        assert energy==rate**2 or x==8229
        denom=rate+isqrt(energy)
        assert 4096<=denom<8192
        period=31999999//denom+1
        steps.append(dict(x=x,kinds=names,period=period,energy=energy))
        flag+=period+568
        x+=1
    assert 0<len(steps)<=4 and len(joins)<=1 and len(positive)<=1
    levels=list(m.fork.job.heights(m.fork.job.profile(),(first-1373,x-1373)))
    r=dict(first=first,stop=x,lines=lines,steps=steps,period=[q['period'] for q in steps],
           positive=positive,base=positive,reverse=None,joins=joins,nextT=row['nextT'],
           at=row['at'],nextA=None,firstByte=row['firstByte'],through=row['through'],
           level=z,levels=levels,needsZTiming=any(b!=z for b in levels))
    r['zTiming']=zero.attach(r,row,raw,changes)
    return r


def path(graph,cuts,op,cost,kind):
    if kind=='join':
        rules=h.r.j.gates('old')
        for pc in (0x317be,0x30de4,0x2cdb2,0x2ce02,0x2ce20,0x2ce8c,0xe8f4):
            del rules[pc]
        rules.update({0x2d5be:0x2d5c2,0x2d12e:0x2d130,0x2cb4c:0x2cb7c,0x2ee86:0x2eeae,
                      0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,0x3167a:0x31680,
                      0x3168c:0x3168e,0x316aa:0x316ae,0x316d4:0x316d6})
        dag=h.x.prior.expand(h.x.view(graph,rules),cuts)
    else:
        base=kind.endswith(('New','Old'))
        rules=h.r.x.gates(base,True)
        del rules[0xe8f4]
        rules.update({0x2d5be:0x2d5c2,0x312f0:0x312f2,0x312fe:0x31312,0x2ee86:0x2eeae})
        if base:
            rules.update({0x2edf6:0x2ee0e,0x2ee1a:0x2ee70 if kind.endswith('Old') else 0x2ee1c,
                          0x2ee36:0x2ee68})
        else:
            del rules[0xe7ae]
        if kind.startswith('cap'):
            rules.update({0x2cdb2:0x2cdb4,0x2cdde:0x2cde0,0x2ca5a:0x2ca5c,0xddb8:0xddca,
                          0x2dcfa:0x2dcfe,0x2dd1e:0x2dd20,0x2dd48:0x2dd4a})
            for pc in (0x2dcea,0x2ce02,0x2ce20,0x2ce8c):
                del rules[pc]
            dag=h.r.x.unfold(h.x.view(graph,rules),cuts)
            dag=h.x.view(dag,{0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})
        elif kind.startswith('reuse'):
            rules.update({0x2dcea:0x2dcee,0x2dcfa:0x2dcfe,0x2dd48:0x2dd4c,0x2dd50:0x2dd54,
                          0x2dd68:0x2dd6c,0x2dd70:0x2dd74,0x2dd94:0x2dd98})
            dag=h.x.view(graph,rules)
        else:
            raise ValueError('Unknown motion path')
    pcs={u[0] for u in dag}
    assert nx.is_directed_acyclic_graph(dag)
    assert not pcs&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,0xe818,0x2d236,
                    0x2ca5e,0xd2c0,0x2cbaa,0x2cb2a,0x2cb58,0x2ee88}
    assert (0x2d1ac in pcs)==(kind=='join') and (0x2dd98 in pcs)==kind.startswith('reuse')
    assert (0x2aad0 in pcs)==kind.startswith('cap')
    assert (0x2d450 in pcs)==(0x2ee72 in pcs)==kind.endswith(('New','Old'))
    q=h.level.measure(dag,op,cost,kind)
    q['minFull']=m.turn.prior.minimum(dag,op)
    assert q['anchor'][0]>=572
    return dag,q


def linked(cpu,raw,row,r,step,d,offset):
    pcs={pc:t for pc,t,_ in cpu.trace}
    x=step['x']
    target=offset+pcs[0x2d694]+1+step['period']
    limit=offset+pcs[0xe83c]+1+128
    assert target>=3000 and cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==x-1372
    assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
    active=r['lines'][int(x>=r['lines'][0]['last'])]
    n=active['n']
    left=active['last']-x
    assert struct.unpack_from('<HBBB',cpu.mem,0x168b)==(
        m.slot(n),(n+5)%40,row['queue'][2],row['queue'][-1]-int(n!=row['n']))
    expected=bytearray(raw[m.slot(n):m.slot(n)+65])
    expected[60:64]=left.to_bytes(4,'little')
    assert cpu.mem[m.slot(n):m.slot(n)+65]==expected
    assert cpu.get(0x688,4)==active['dx']//2 and cpu.get(0x694,4)==left*active['de']%active['dx']
    assert cpu.get(0x792,4)==active['reserve'] and cpu.get(0x6a3,4)==step['energy']
    assert cpu.get(0x796,2)==active['rate'] and cpu.get(0x78c,2)==row['rate']
    assert cpu.get(0x6ab,2)==isqrt(step['energy']) and cpu.get(0x798,4)==active['dx']
    assert not cpu.get(0x78f) and cpu.get(0x6a7,4)==active['horizon']
    assert cpu.get(0x221,4)==step['period']
    assert (0x2d450 in pcs)==(0x2ee72 in pcs)==(x in r['positive'])
    assert (0x2d1ac in pcs)==(x in r['joins'])
    if 0x2ee72 in pcs:
        assert cpu.samples==[pcs[0x2ee12]+1]
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if d<2 else 27)
    assert cpu.state()[:6]==(0,row['lead'],70,0,1,0)


def probes(img,row,raw,r,groups,cost):
    seen=set()
    count=0
    for i in range(3):
        for d in (0,1,2,255):
            offset=1600*(d%2)
            cpu=up.n.seed(img,i,d,offset)
            cpu.mem[0x200:0x1690]=raw[0x200:0x1690]
            cpu.put(0x6e,5)
            cpu.put(0x88,row['top'],2)
            assert cpu.state()==(0,row['lead'],70,0,1,0,5)
            for step in r['steps']:
                x=step['x']
                cpu.put(0x35,2*int(d%2==0))
                cpu.put(0x46,255)
                cpu.put(0x47,(255+d)%256)
                if x in r['positive']:
                    with patch.object(h.r,'service',m.turn.service),h.old.lead.pulse(cpu) as events:
                        cpu.vector(17)
                    assert events==[231]
                    kind,=(k for k in step['kinds'] if k.endswith('Old' if d<2 else 'New'))
                else:
                    cpu.vector(17)
                    kind,=step['kinds']
                dag,q=groups[kind]
                h.p.verify(cpu,dag,q,cost)
                assert cpu.cy>=q['minFull']
                linked(cpu,raw,row,r,step,d,offset)
                if cpu.state()[-1]==7 and (x not in r['positive'] or i<2):
                    m.charge(cpu,145)
                seen.add(kind)
                count+=1
            if cpu.state()[-1]==7:
                m.charge(cpu,145)
            assert cpu.state()==(0,row['lead'],70,0,1,0,5)
    assert seen=={k for step in r['steps'] for k in step['kinds']}
    return count


def timings(row,r,paths):
    lag=tm.B+tm.FRONT+6
    own=max(paths[k]['full'] for step in r['steps'] for k in step['kinds'])
    wall=tm.timer.service.service(own,14700,bool(r['positive']))
    flag=r['nextT']
    times={}
    booking=None
    for step in r['steps']:
        x=step['x']
        current={k:paths[k] for k in step['kinds']}
        bounds=[tm.timer.interval(q,step['period'],lag,wall) for q in current.values()]
        gap=min(b[0] for b in bounds)
        assert gap>=568+step['period'] and all(q['minimum']>5 for q in current.values())
        times[x]=dict(flag=flag,low=gap,high=max(b[1] for b in bounds))
        owner=x in r['positive']
        assert all(('arm' in q)==owner for q in current.values())
        if owner:
            assert booking is None and r['nextA'] is None
            read=flag+min(q['read'][0] for q in current.values())
            assert row['compa'][-1][-1]+tm.GAP<read
            room=min(q['beforeRound'] for q in current.values())-192-6
            assert room>0
            booking=dict(x=x,read=read,inside=tm.pulse.inside(current),kind='pulse',
                         room=room,next=read+tm.distance('pulse')[0])
        flag+=gap
    if flag<=r['through']:
        raise ValueError('Unpriced Timer1 selection')
    return dict(times=times,wall=wall,lag=lag,booking=booking,
                excluded=flag,margin=flag-r['through'])


def observed(rows,packets,motion,paths):
    """Check immediately following returns after computing the bounds."""
    by={r['xyz'][0]+1372:r for r in rows.values()
        if not r['irq'] and 0<r['at']-r['last17'][-1]<=5}
    returned=0
    for packet,r in motion.items():
        row=packets[str(packet)]
        flag=r['nextT']
        for step in r['steps']:
            x=step['x']
            span=r['times'][x]
            if flag>r['through']:
                break
            if x not in by:
                assert packet==273 and x==8411 and flag+paths['reuse']['minFull']>r['through']
                flag+=span['low']
                break
            post=by[x]
            due,start,end=post['last17']
            assert span['flag']<=due==flag<=start<end
            assert start-due<=r['lag'] and end-start<=r['wall']
            assert span['low']<=post['nextT']-due<=span['high']
            assert post['energy']==step['energy'] and post['lead']==row['lead'] and not post['pending']
            assert post['z']==row['z'] and post['n']==row['n']+sum(x>=a for a in r['joins'])
            flag=post['nextT']
            returned+=1
        assert flag>r['through']
    return returned


def run(root,archive,sources,directory,*reports):
    if len(reports)!=len(PINS):
        raise ValueError('Expected FORKFGSPAN and FORKZ')
    fg,z=up.rank.prior.load(PINS,reports)
    packets=fg['branches']['500']['cuts']
    snapshots=arm.boot.read(directory,500,arm.CUTS)
    rows={t:r for t,r in snapshots.items() if t>31800000}
    with patch.object(zero,'TRANSITIONS',{500:(CHANGE,)}):
        changes=zero.transitions(500,rows,directory)
    event,=z['branches']['500']['changes']
    change,=changes
    assert (change['owner'],change['level'],change['flag'])==(event['x'],event['level'],event['flag'])
    m.fork.anchors(sources)
    lane={}
    xs=m.fork.job.moves()
    for packet in range(258,274):
        row=packets[str(packet)]
        raw=(directory/f"500-{row['at']}").read_bytes()
        lane[packet]=(row,raw,shape(row,raw,xs,changes))
    assert tuple(x for _,_,r in lane.values() for x in r['positive'])==PULSES
    assert [x for _,_,r in lane.values() for x in r['joins']]==[8229,8351]
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    h.x.prior.division(op)
    names={k for _,_,r in lane.values() for step in r['steps'] for k in step['kinds']}
    groups={k:path(g,cuts,op,cost,k) for k in sorted(names)}
    paths={k:q for k,(_,q) in groups.items()}
    motion={}
    for packet,(row,raw,r) in lane.items():
        count=probes(img,row,raw,r,groups,cost)
        motion[packet]=r|timings(row,r,paths)|dict(cases=count)
    cases=sum(r['cases'] for r in motion.values())
    assert cases==576 and observed(rows,packets,motion,paths)==45
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,cases=cases,paths=paths,transitions={500:changes},motion500=motion)


if __name__=='__main__':
    print('WAIT_RXFORKIDLEFLAT',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
