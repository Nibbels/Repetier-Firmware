"""X44 #2995. Constant-rate N239+ windows at 0 and 200 ms, including the repeated line."""
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkfgboot as boot, wait_rxforkmove as m, wait_rxforkmovetime as tm

h,turn,fork=m.h,m.turn,m.fork
PINS={'FORKMOVE':'f6cc1087b2e7b66e6a029605530ad5927f293387886bea7f2089bb4a81a8a51b',
      'FORKX':m.PINS['FORKX'],'FORKGRID':m.cut.PINS['FORKGRID']}
PAGES={0:'6d539c0c415f50d95f2808e5206ab521cc711ba08569490074cfbcd1a61a0374',
       200:'4e5b62685120769e545c516144c6b01f9eaa60a6bb2742255ef1274a64ae8ced'}
RANGES={0:range(239,274),200:range(244,258)}
PERIOD=2632
MIN_GAP=3200


def front(rows,previous,first,offset):
    """Use the last foreground cut. Leave B/O work at this cut to the caller."""
    row=rows[max(t for t,r in rows.items() if not r['irq'] and previous<t<first)]
    if not (row['reads']==offset==row['received'] and not row['fifo'] and not row['sticky']
            and row['at']<row['nextT'] and not row['flags']&row['mask']&2):
        raise ValueError('Different waiting state')
    return row


def geometry(ms,row,raw,xs,n,second=False):
    """Slot 221 first plays packet 222 and then reuses that slot for 223."""
    head=row['n']
    assert head<=n<=head+2
    part=raw[m.slot(n):m.slot(n)+65]
    assert part.hex()==row[('descriptorNow','successor','following')[n-head]]
    flag=part[1]
    packet=fork.line(ms,n)
    if n==221:
        assert flag==32 and n==head
        packet-=int(not second)
    else:
        assert not flag and not second
    begin,end=(v+1372 for v in xs[packet-15:packet-13])
    dx,dy,dz,de=struct.unpack_from('<IIII',part,4)
    limit,_,half,vmax,start,exit_rate,gain,left,task=struct.unpack_from('<IIIHHHHIB',part,40)
    assert part[:4]==bytes((207,flag,0,159)) and not task
    assert dx==end-begin and dx in (30,31) and not dy and not dz and de in (3,4)
    assert start==exit_rate==3703+dx%2 and vmax==6080 and half==m.D//2 and limit==6080**2
    assert gain==(147 if dx==31 else 152) and dx*half>6080**2>>5
    assert left==(end-row['xyz'][0]-1372-30*int(second) if n==head else dx)
    return dict(n=n,start=begin+1,last=end,dx=dx,de=de,advance=gain,second=second)


def kinds(line,booking,join,repeat,wrap):
    rounded=line['advance']==147
    if booking:
        assert not join
        return [('keep' if rounded else 'base')+suffix for suffix in ('New','Old')]
    if repeat or wrap:
        assert join and rounded==wrap
        return ['repeat' if repeat else 'wrapJoin']
    if join:
        return ['roundJoin' if rounded else 'join']
    return ['round' if rounded else 'plain']


def shape(ms,row,raw,xs,first_byte,through):
    head=row['n']
    count=row['queue'][-1]
    assert row['queue']==[m.slot(head),(head+5)%40,(head+5+count)%40,count] and 3<=count<=40
    assert row['reserve']==row['energy']==6080**2 and row['rate']==row['completed']==6080
    assert row['horizon']==81 and row['braking']==row['pending']==0 and row['lead']==14
    assert row['drive']==turn.DRIVE and row['neutral'] and raw[0xaa2]==0
    level=row['z'][-1]
    assert row['z']==[level+256,256,0,level,level]
    assert row['mask']==517+2*int(row['nextA'] is not None)
    if row['nextA'] is not None:
        _,start,end=row['compa'][-1]
        assert end-start==231 and end<row['at']<row['nextA']
    flag=m.cut.retire(row,raw)
    first=row['xyz'][0]+1373
    k=first
    line=geometry(ms,row,raw,xs,head)
    assert line['start']<=k<=line['last'] and row['remaining']==line['last']-k+1
    assert row['phase']==row['remaining']*line['de']%line['dx']
    lines=[line]
    steps,joins,positive=[],[],[]
    while flag<=through:
        left=line['last']-k+1
        assert left>0
        booking=left*line['de']%line['dx']<line['de']
        join=left==1
        repeat=join and head==221
        wrap=join and (head+5)%40==39
        if join:
            joins.append(k)
            line=geometry(ms,row,raw,xs,head+int(not repeat),repeat)
            assert line['start']==k+1
            successor=geometry(ms,row,raw,xs,line['n']+1)
            assert line['last']+1==successor['start']
            lines.append(line)
        if booking:
            positive.append(k)
        whole,frac=divmod(6080*line['advance'],65536)
        assert frac and whole+int(whole<14)==14
        names=kinds(line,booking,join,repeat,wrap)
        steps.append(dict(x=k,period=PERIOD,kinds=names))
        flag+=MIN_GAP
        k+=1
    assert 0<len(steps)<=7 and len(joins)<=1 and len(positive)<=1
    assert not positive or row['nextA'] is None
    levels=list(fork.job.heights(fork.job.profile(),(first-1373,k-1373)))
    return dict(first=first,stop=k,lines=lines,steps=steps,period=[PERIOD]*len(steps),
                positive=positive,base=positive,reverse=None,joins=joins,nextT=row['nextT'],
                at=row['at'],nextA=row['nextA'],firstByte=first_byte,through=through,
                level=level,levels=levels,needsZTiming=any(b!=level for b in levels))


def entries(ms,snapshots,calendar,xs):
    rows=boot.read(snapshots,ms,PAGES[ms])
    windows=calendar['branches'][str(ms)]['windows']
    events=transitions(ms,rows,snapshots)
    out={}
    for previous,(n,z,first,last,*_) in zip(windows,windows[1:]):
        if n not in RANGES[ms]:
            continue
        assert n==z==previous[1]+1
        offset=4974+22*(min(n,271)-238)+10*max(0,n-271)
        row=front(rows,previous[3]+1919,first,offset)
        raw=(snapshots/f"{ms}-{row['at']}").read_bytes()
        r=shape(ms,row,raw,xs,first,last+1919)
        r['zTiming']=attach(r,row,raw,events)
        out[n]=(row,raw,r)
    assert list(out)==list(RANGES[ms])
    return out,events,rows


def repeat(g,cuts):
    rules=h.r.j.gates('old')
    for pc in (0x317be,0xddb8,0x30de4,0x2ca5a,0x2ce02,0x2ce20,0x2ce8c,0xe8f4):
        del rules[pc]
    rules.update({0x2cfc2:0x2cfc6,0x2cfd4:0x2cfd8,0x2cfdc:0x2cfe0,0x2cfe4:0x2cfe8,
                  0x2cff2:0x2cffe,0x2d036:0x2d038,0x2d5be:0x2d5c2,0x2d12e:0x2d130,0x2cb4c:0x2cb7c,
                  0x2ee86:0x2eeae,0x3163a:0x31656,0x3165c:0x31660,0x3166a:0x3166e,
                  0x3167a:0x31680,0x3168c:0x31692,0x316aa:0x316ae,0x316d4:0x316d6})
    dag=h.x.prior.expand(h.x.view(g,rules),cuts)
    return h.x.view(dag,{0x2ca5a:0x2ca5e,0xddb8:0xddba,0x2cb1e:0x2cb4a,0x2cb4c:0x2cb7c})


def path(g,cuts,op,cost,kind):
    if kind=='repeat':
        assert op(0x2cfc0)==('cpi','r24, 0x20') and op(0x2d002)==('std','y+1, r24')
        assert op(0x2d02c)==('lds','r24, 0x078c') and op(0x2d036)==('breq','.+120')
        dag=repeat(g,cuts)
    elif kind=='wrapJoin':
        rules=h.r.j.gates('old')
        del rules[0x30de4],rules[0x2845c]
        with patch.object(h.r.j,'gates',return_value=rules):
            dag=turn.restrict(g,'roundJoin',cuts)
    else:
        dag=turn.restrict(g,kind,cuts)
    join=kind in ('join','roundJoin','repeat','wrapJoin')
    pts={u[0] for u in dag}
    assert not pts&{0x2d5c0,0x2ee38,0x311e8,0x3127a,0x31480,0x2d972,
                    0xe818,0x2d236,0x2cbaa,0xddf8,0x2cb2a,0x2cb58,0x2ca5c,0x2aad0,0x2ee88}
    assert (0x2d002 in pts)==(kind=='repeat') and (0x2d1ac in pts)==(join and kind!='repeat')
    assert (0x2d450 in pts)==(0x2ee72 in pts)==kind.endswith(('New','Old'))
    q=h.level.measure(dag,op,cost,'join' if join else kind)
    q['minFull']=turn.prior.minimum(dag,op)
    assert q['anchor'][0]+PERIOD-4>=MIN_GAP
    return dag,q


def linked(cpu,raw,row,r,x,d,offset):
    pcs={pc:t for pc,t,_ in cpu.trace}
    target=offset+pcs[0x2d694]+1+PERIOD
    long=target>=3000
    limit=offset+pcs[0xe83c if long else 0xe8fa]+1+(128 if long else 160)
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==x-1372
    assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
    line=r['lines'][int(x>=r['lines'][0]['last'])]
    n=line['n']
    left=line['last']-x
    assert struct.unpack_from('<HBBB',cpu.mem,0x168b)==(
        m.slot(n),(n+5)%40,row['queue'][2],row['queue'][-1]-int(n!=row['n']))
    expected=bytearray(raw[m.slot(n):m.slot(n)+65])
    expected[1]|=64*int(line['second'])
    expected[60:64]=left.to_bytes(4,'little')
    assert cpu.mem[m.slot(n):m.slot(n)+65]==expected
    assert cpu.get(0x688,4)==line['dx']//2 and cpu.get(0x694,4)==left*line['de']%line['dx']
    assert cpu.get(0x792,4)==cpu.get(0x6a3,4)==6080**2
    assert cpu.get(0x796,2)==cpu.get(0x78c,2)==cpu.get(0x6ab,2)==6080
    assert cpu.get(0x798,4)==line['dx'] and cpu.get(0x78f)==0
    assert cpu.get(0x6a7,4)==81 and cpu.get(0x221,4)==PERIOD
    assert (0x2d450 in pcs)==(0x2ee72 in pcs)==(x in r['positive'])
    assert (0x2d1ac in pcs or 0x2d002 in pcs)==(x in r['joins'])
    if 0x2ee72 in pcs:
        assert cpu.samples==[pcs[0x2ee12]+1]
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if d<2 else 27)
    assert cpu.state()[:6]==(0,14,70,0,1,0)


def probes(img,row,raw,r,groups,cost):
    seen=set()
    count=0
    for i in range(3):
        for d in (0,1,2,255):
            offset=1600*(d%2)
            cpu=m.seed(img,raw,row,i,d,offset)
            cpu.put(0x6e,row['mask']&255)
            if r['nextA'] and i==0:
                m.charge(cpu,145)
            for step in r['steps']:
                x=step['x']
                cpu.put(0x35,2*int(d%2==0))
                cpu.put(0x46,255)
                cpu.put(0x47,(255+d)%256)
                if x in r['positive']:
                    assert cpu.state()[-1]==5
                    with patch.object(h.r,'service',turn.service),h.old.lead.pulse(cpu) as events:
                        cpu.vector(17)
                    assert events==[231]
                    kind,=(k for k in step['kinds'] if k.endswith('Old' if d<2 else 'New'))
                else:
                    cpu.vector(17)
                    kind,=step['kinds']
                dag,q=groups[kind]
                h.p.verify(cpu,dag,q,cost)
                assert cpu.cy>=q['minFull']
                linked(cpu,raw,row,r,x,d,offset)
                if cpu.state()[-1]==7 and (x not in r['positive'] or i<2):
                    m.charge(cpu,145)
                seen.add(kind)
                count+=1
            if cpu.state()[-1]==7:
                m.charge(cpu,145)
            assert cpu.state()==(0,14,70,0,1,0,5)
    return seen,count



def timings(row,r,paths):
    """Use the same conditional foreground and Timer0 envelope as FORKMOVETIME."""
    lag=tm.B+tm.FRONT+6
    own=max(p['full'] for p in paths.values())
    wall=tm.timer.service.service(own,14700,bool(r['positive'] or r['nextA']))
    flag=r['nextT']
    times={}
    booking=None
    if r['nextA']:
        low,high=tm.distance('pulse')
        assert low<=r['nextA']-row['compa'][-1][1]<=high
    for step in r['steps']:
        x=step['x']
        current={k:paths[k] for k in step['kinds']}
        bounds=[tm.timer.interval(q,PERIOD,lag,wall) for q in current.values()]
        gap=min(b[0] for b in bounds)
        assert gap>=MIN_GAP and all(q['minimum']>5 for q in current.values())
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


# Threshold, new level, compensation tick, actual correction owner.
TRANSITIONS={0:((7086,-7,32812,7124),(7467,-6,33125,7497),(7848,-5,33437,7886)),
             200:((7848,-5,33437,7899),)}
height=m.cut.rank.full.height


def phase(row,raw,tick):
    """A pending COMPB has not decremented the compensation counter yet."""
    b=row['nextB']
    pending=bool(row['flags']&row['mask']&4)
    if not (b==row['last22'][0]+4096 and pending==(b<=row['at']) and row['at']<b+4096):
        raise ValueError('Different Timer0 B phase')
    t=min(row['at'],b-1)
    count,mode=height.phase(raw,t,tick,raw[0x4fc])
    return count,mode,raw[0x4fc]


def transitions(ms,rows,snapshots):
    """Consecutive, pinned post-RETI states, including all steps in the delayed request."""
    taken=[r for r in rows.values() if not r['irq'] and 0<r['at']-r['last17'][-1]<=5]
    by_x={r['xyz'][0]+1372:r for r in taken}
    assert len(by_x)==len(taken)
    out=[]
    for first,z,tick,owner in TRANSITIONS[ms]:
        heights=list(fork.job.heights(fork.job.profile(),(first-1373,owner-1372)))
        assert heights==[z-1]+[z]*(owner-first+1)
        changes=[]
        for x in range(first-1,owner+1):
            row=by_x[x]
            raw=(snapshots/f"{ms}-{row['at']}").read_bytes()
            m.cut.retire(row,raw)
            assert row['xy']==[x-1372,0,x-1372,0] and raw[0x4fc] in (0,1)
            assert row['xyz'][2]==256+z-int(x<owner)
            height.zstate(row,z-int(x<owner))
            if x>=first:
                assert by_x[x-1]['nextT']==row['last17'][0]
            _,_,request=phase(row,raw,tick)
            if not changes or changes[-1][-1]!=request:
                changes.append([x,row['at'],request])
        assert [f[-1] for f in changes]==[0,1,0]
        flag,start,end=by_x[owner]['last17']
        assert by_x[first]['at']<height.date(tick)<changes[1][1]<changes[2][1]<flag
        assert by_x[owner-1]['at']<flag<=start<end<by_x[owner]['at']
        out.append(dict(first=first,level=z,tick=tick,compare=height.date(tick),owner=owner,
                        requests=changes,flag=flag,ret=end,checked=owner-first+2))
    return out


def attach(r,row,raw,events):
    i=(row['nextB']-height.date(0))//4096
    tick=i+raw[512]-1
    assert row['nextB']==height.date(i)
    count,mode,pending=phase(row,raw,tick)
    assert count==raw[512] and pending in (0,1)
    assert row['xy']==[r['first']-1373,0,r['first']-1373,0]
    prior=[e for e in events if e['owner']<r['first']]
    future=[e for e in events if e['owner']>=r['first']]
    if prior:
        assert prior[-1]['ret']<r['at']
    if future:
        assert r['through']<future[0]['flag']
    result=dict(tick=tick,next=height.date(tick),pending=pending,count=count,mode=mode)
    if r['needsZTiming']:
        e=future[0]
        assert e['level']==r['level']+1 and r['stop']<=e['owner']
        assert r['levels']==[e['level']-int(x<e['first']) for x in range(r['first']-1,r['stop'])]
        assert e['tick']==tick-(63 if tick%125==0 else 62)*pending
        result.update(threshold=e['first'],compare=e['compare'],owner=e['owner'],
                      flag=e['flag'],margin=e['flag']-r['through'])
    return result


def observed(ms,rows,history,lane,paths):
    """Match the earlier FORKX counts and every available post-RETI in the window."""
    by={r['xyz'][0]+1372:r for r in rows.values()
        if not r['irq'] and 0<r['at']-r['last17'][-1]<=5}
    frames=history['branches'][str(ms)]['frames']
    exits={x:(t,n) for t,n,_,x in history['branches'][str(ms)]['exits']}
    returned=0
    for n,(row,_,r) in lane.items():
        packet,logical,count,x,low,high=frames[n-238]
        assert packet==n and 3<=low<=count<=high<=40
        # The FORKX frame starts 640 clocks before the first byte end.
        # It may fall after the first X edge and even after retirement.
        first=r['first']
        assert first-1<=x<=first and (x<first or r['nextT']<=r['firstByte']-640)
        retired=int(first in exits and exits[first][0]<=r['firstByte']-640)
        assert [logical,count]==[row['n']+retired,row['queue'][-1]-retired]
        flag=r['nextT']
        bounds=timings(row,r,paths)
        for k,span in bounds['times'].items():
            if flag>r['through']:
                break
            if k not in by:
                # The last packet ends before this vector can return.
                assert (ms,n,k)==(0,273,7896) and flag+min(p['minFull'] for p in paths.values())>r['through']
                assert flag+span['low']>r['through']
                flag+=span['low']
                break
            actual=by[k]
            at,start,end=actual['last17']
            assert span['flag']<=at==flag<=start<end
            assert start-at<=bounds['lag'] and end-start<=bounds['wall']
            assert span['low']<=actual['nextT']-at<=span['high']
            assert actual['z']==row['z'] and actual['lead']==14 and not actual['pending']
            assert (k in exits)==(k in r['joins'] and k!=7711)
            if k in exits:
                retirement,slot=exits[k]
                assert start<retirement<end and slot==row['n']
            returned+=1
            flag=actual['nextT']
        assert flag>r['through']
    return returned


def run(root,archive,sources,snapshots,*reports):
    if len(reports)!=len(PINS):
        raise ValueError('Expected FORKMOVE, FORKX and FORKGRID')
    prior,history,calendar=m.cut.rank.prior.load(PINS,reports)
    fork.anchors(sources)
    assert PERIOD==31999999//(6080*2)+1
    assert all(history['branches'][str(ms)]['through']==calendar['branches'][str(ms)]['windows'][0][3]+1919 for ms in PAGES)
    xs=fork.job.moves()
    lanes,changes,samples={},{},{}
    for ms in PAGES:
        lanes[ms],changes[ms],samples[ms]=entries(ms,snapshots,calendar,xs)
    names={k for entries0 in lanes.values() for _,_,r in entries0.values() for step in r['steps'] for k in step['kinds']}
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    h.x.prior.division(op)
    groups={k:path(g,cuts,op,cost,k) for k in sorted(names)}
    for k in names&prior['paths'].keys():
        assert groups[k][1]==prior['paths'][k]
    paths={k:q for k,(_,q) in groups.items()}
    seen=set()
    cases=0
    result={}
    for ms,lane in lanes.items():
        assert observed(ms,samples[ms],history,lane,paths)=={0:154,200:65}[ms]
        out={}
        for n,(row,raw,r) in lane.items():
            covered,count=probes(img,row,raw,r,groups,cost)
            assert covered=={k for step in r['steps'] for k in step['kinds']}
            seen.update(covered)
            cases+=count
            out[n]=r|timings(row,r,paths)|dict(cases=count)
        result['motion' if not ms else 'motion200']=out
    assert seen==names and cases==3024
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,cases=cases,paths=paths,transitions=changes,**result)


if __name__=='__main__':
    print('WAIT_RXFORKMOVEZERO',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
