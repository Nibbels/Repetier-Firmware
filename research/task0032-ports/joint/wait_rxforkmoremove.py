"""X44 #2995. Further constant-rate Timer1 windows in the 200 and 275 ms traces."""
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkmovezero as z

m,h,turn,boot,fork=z.m,z.h,z.turn,z.boot,z.fork
PINS={'FORKMOVEZERO':'2ba5d7e270d768c3170d6c1938bbf652c713aaa1cd9432c5412f77ef34bf3203',
      'FORKX':z.PINS['FORKX'],'FORKGRID':z.PINS['FORKGRID']}
PAGES={200:z.PAGES[200],275:'c412941a7c7b9f6b958d3c09c622bcbe2da2c663da35da03930c10882f7d0df2'}
PACKETS={200:[*range(259,262),*range(263,274)],275:list(range(260,274))}
RATES={200:{5405:13,4306:10},275:{2455:5,2533:5,2947:6,3503:7,3710:8}}
TRANSITIONS={200:(33750,8260),275:(33937,8255)}


def sequence(ms,rows,snapshots):
    """Cover every Timer1 return from just before the mesh threshold through physical correction."""
    tick,owner=TRANSITIONS[ms]
    first=8229
    taken=[r for r in rows.values() if not r['irq'] and 0<r['at']-r['last17'][-1]<=5
           and first-1<=r['xyz'][0]+1372<=owner]
    assert len(taken)==owner-first+2
    levels=list(fork.job.heights(fork.job.profile(),(first-1373,owner-1372)))
    assert levels==[-5]+[-4]*(owner-first+1)
    changes=[]
    for x,row in enumerate(taken,first-1):
        assert row['xy']==[x-1372,0,x-1372,0] and row['xyz']==[x-1372,0,251+int(x==owner)]
        z.height.zstate(row,-5+int(x==owner))
        raw=(snapshots/f"{ms}-{row['at']}").read_bytes()
        m.cut.retire(row,raw)
        if x>=first:
            assert taken[x-first]['nextT']==row['last17'][0]
        _,_,pending=z.phase(row,raw,tick)
        if not changes or changes[-1][-1]!=pending:
            changes.append([x,row['at'],pending])
    assert [c[-1] for c in changes]==[0,1,0]
    flag,start,ret=taken[-1]['last17']
    compare=z.height.date(tick)
    assert taken[1]['at']<compare<changes[1][1]<changes[2][1]<=taken[-1]['at']
    # At 275 ms the first observed clear is the correction return itself.
    assert changes[2][0]=={200:8258,275:8255}[ms]
    assert taken[-2]['at']<flag<=start<ret<taken[-1]['at']
    return [dict(first=first,level=-4,tick=tick,compare=compare,owner=owner,
                 requests=changes,flag=flag,ret=ret,checked=len(taken))]


def geometry(ms,row,raw,xs,n,consume=True):
    head=row['n']
    assert 0<=n-head<=2
    p=raw[m.slot(n):m.slot(n)+65]
    assert p.hex()==row[('descriptorNow','successor','following')[n-head]]
    packet=fork.line(ms,n)
    start,end=(v+1372 for v in xs[packet-15:packet-13])
    dx,dy,dz,de=struct.unpack_from('<IIII',p,4)
    limit,_,half,vmax,entry,exit_rate,gain,left,task=struct.unpack_from('<IIIHHHHIB',p,40)
    assert p[:4]==bytes((207,0,0,159)) and not task
    assert dx==end-start and dx in (30,31) and not dy and not dz and de in (3,4)
    assert left==(end-row['xyz'][0]-1372 if n==head else dx)
    assert half==m.D//2 and gain==(147 if dx==31 else 152) and 0<=entry<=vmax and 0<exit_rate<=vmax
    if consume:
        assert vmax==row['rate'] and limit==row['reserve']==vmax**2
    if n!=head:
        assert entry and left>0
    return dict(n=n,start=start+1,last=end,dx=dx,de=de,advance=gain)


def classify(rate,lead,gain,booking,join):
    """Retained advance is selected by the product, independently of the line length."""
    integer,remainder=divmod(rate*gain,65536)
    if not remainder or lead!=integer+int(integer<lead) or booking and join:
        raise ValueError('Different advance or combined booking and handoff')
    held=integer<lead
    if booking:
        return [('keep' if held else 'base')+suffix for suffix in ('New','Old')]
    if join:
        if not held:
            raise ValueError('Different handoff')
        return ['roundJoin']
    return ['round' if held else 'plain']


def shape(ms,row,raw,xs,first_byte,through,events):
    rate,lead=row['rate'],row['lead']
    assert RATES[ms][rate]==lead and row['completed']==row['entryRate']==rate
    assert row['energy']==row['reserve']==rate**2 and row['horizon']==(rate**2-1)//m.D+1
    assert row['mask']==517 and row['nextA'] is None and not row['pending'] and not row['braking']
    assert row['drive']==turn.DRIVE and row['neutral'] and raw[0xaa2]==0
    head=row['n']
    count=row['queue'][-1]
    assert row['queue']==[m.slot(head),(head+5)%40,(head+5+count)%40,count] and 3<=count<=40
    level=row['z'][-1]
    z.height.zstate(row,level)
    period=31999999//(2*rate)+1
    assert period==int.from_bytes(raw[0x221:0x225],'little')
    flag=m.cut.retire(row,raw)
    first=row['xyz'][0]+1373
    x=first
    line=geometry(ms,row,raw,xs,head)
    assert line['start']<=x<=line['last'] and row['remaining']==line['last']-x+1
    assert row['phase']==row['remaining']*line['de']%line['dx']
    lines=[line]
    steps,joins,positive=[],[],[]
    while flag<=through:
        left=line['last']-x+1
        assert left>0
        booking=left*line['de']%line['dx']<line['de']
        join=left==1
        if join:
            joins.append(x)
            line=geometry(ms,row,raw,xs,head+1)
            assert line['start']==x+1 and line['dx']*m.D//2>rate**2>>5
            further=geometry(ms,row,raw,xs,head+2,False)
            assert further['start']==line['last']+1
            lines.append(line)
        if booking:
            positive.append(x)
        names=classify(rate,lead,line['advance'],booking,join)
        steps.append(dict(x=x,period=period,kinds=names))
        flag+=period+568
        x+=1
    assert 0<len(steps)<=5 and len(joins)<=1 and len(positive)<=1
    levels=list(fork.job.heights(fork.job.profile(),(first-1373,x-1373)))
    r=dict(first=first,stop=x,steps=steps,period=[period]*len(steps),lines=lines,
           joins=joins,positive=positive,base=positive,reverse=None,at=row['at'],
           nextT=row['nextT'],nextA=None,firstByte=first_byte,through=through,
           level=level,levels=levels,needsZTiming=any(b!=level for b in levels),rate=rate,lead=lead)
    r['zTiming']=z.attach(r,row,raw,events)
    return r


def lane(ms,snapshots,calendar,xs):
    rows=boot.read(snapshots,ms,PAGES[ms])
    events=sequence(ms,rows,snapshots)
    windows=calendar['branches'][str(ms)]['windows']
    out={}
    for previous,(n,stop,first,last,*_) in zip(windows,windows[1:]):
        if n not in PACKETS[ms]:
            continue
        assert n==stop==previous[1]+1
        offset=4974+22*(min(n,271)-238)+10*max(n-271,0)
        row=z.front(rows,previous[3]+1919,first,offset)
        raw=(snapshots/f"{ms}-{row['at']}").read_bytes()
        out[n]=(row,raw,shape(ms,row,raw,xs,first,last+1919,events))
    assert list(out)==PACKETS[ms]
    return out,events,rows


def linked(cpu,raw,row,r,x,d,offset):
    pcs={pc:t for pc,t,_ in cpu.trace}
    period=r['period'][0]
    target=offset+pcs[0x2d694]+1+period
    assert target>=3000
    limit=offset+pcs[0xe83c]+1+128
    assert cpu.get(0x88,2)==max(target,limit) and not cpu.get(0x4ff,4)
    assert cpu.get(0xa46,4)==cpu.get(0xa4e,4)==x-1372
    assert cpu.mem[0x45e:0x472]==raw[0x45e:0x472]
    line=r['lines'][int(x>=r['lines'][0]['last'])]
    n=line['n']
    left=line['last']-x
    assert struct.unpack_from('<HBBB',cpu.mem,0x168b)==(
        m.slot(n),(n+5)%40,row['queue'][2],row['queue'][-1]-int(n!=row['n']))
    expected=bytearray(raw[m.slot(n):m.slot(n)+65])
    expected[60:64]=left.to_bytes(4,'little')
    assert cpu.mem[m.slot(n):m.slot(n)+65]==expected
    assert cpu.get(0x688,4)==line['dx']//2 and cpu.get(0x694,4)==left*line['de']%line['dx']
    assert cpu.get(0x792,4)==cpu.get(0x6a3,4)==r['rate']**2
    assert cpu.get(0x796,2)==cpu.get(0x78c,2)==cpu.get(0x6ab,2)==r['rate']
    assert cpu.get(0x798,4)==line['dx'] and cpu.get(0x78f)==0
    assert cpu.get(0x6a7,4)==row['horizon'] and cpu.get(0x221,4)==period
    assert (0x2d450 in pcs)==(0x2ee72 in pcs)==(x in r['positive'])
    assert (0x2d1ac in pcs)==(x in r['joins'])
    if 0x2ee72 in pcs:
        assert cpu.samples==[pcs[0x2ee12]+1]
        assert pcs[0x2ee72]+2-pcs[0x2ee12]==(9 if d<2 else 27)
    assert cpu.state()[:6]==(0,r['lead'],70,0,1,0)


def probes(img,row,raw,r,groups,cost):
    seen=set()
    count=0
    for i in range(3):
        for d in (0,1,2,255):
            offset=1600*(d%2)
            cpu=h.r.n.seed(img,i,d,offset)
            cpu.mem[0x200:0x1690]=raw[0x200:0x1690]
            cpu.put(0x6e,5)
            cpu.put(0x88,row['top'],2)
            assert cpu.state()==(0,r['lead'],70,0,1,0,5)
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
            assert cpu.state()==(0,r['lead'],70,0,1,0,5)
    assert seen=={k for step in r['steps'] for k in step['kinds']}
    return count


def pricing(row,r,paths):
    period,=set(r['period'])
    assert period>z.PERIOD and all(step['period']==period for step in r['steps'])
    with patch.object(z,'PERIOD',period):
        data=z.timings(row,r,paths)
    assert all(v['low']>=period+568 for v in data['times'].values())
    return data


def observed(ms,rows,history,lane,paths):
    """Match FORKX counts and every available post-RETI in the window."""
    first_x=min(r['first'] for _,_,r in lane.values())
    taken=[r for r in rows.values() if not r['irq'] and 0<r['at']-r['last17'][-1]<=5
           and r['xyz'][0]+1372>=first_x]
    by={r['xyz'][0]+1372:r for r in taken}
    assert len(by)==len(taken)
    frames=history['branches'][str(ms)]['frames']
    exits={x:(t,n) for t,n,_,x in history['branches'][str(ms)]['exits']}
    returned=0
    for n,(row,_,r) in lane.items():
        packet,logical,count,x,low,high=frames[n-238]
        assert packet==n and 3<=low<=count<=high<=40
        first=r['first']
        assert first-1<=x<=first and (x<first or r['nextT']<=r['firstByte']-640)
        retired=int(first in exits and exits[first][0]<=r['firstByte']-640)
        assert [logical,count]==[row['n']+retired,row['queue'][-1]-retired]
        flag=r['nextT']
        bounds=pricing(row,r,paths)
        for k,span in bounds['times'].items():
            if flag>r['through']:
                break
            if k not in by:
                assert (ms,n,k)==(275,273,8366) and flag+min(p['minFull'] for p in paths.values())>r['through']
                assert flag+span['low']>r['through']
                flag+=span['low']
                break
            actual=by[k]
            at,start,end=actual['last17']
            assert span['flag']<=at==flag<=start<end
            assert start-at<=bounds['lag'] and end-start<=bounds['wall']
            assert span['low']<=actual['nextT']-at<=span['high']
            assert actual['z']==row['z'] and actual['lead']==row['lead'] and not actual['pending']
            assert (k in exits)==(k in r['joins'])
            if k in exits:
                retirement,slot=exits[k]
                assert start<retirement<end and slot==row['n']
            returned+=1
            flag=actual['nextT']
        assert flag>r['through']
    return returned


def run(root,archive,sources,snapshots,*reports):
    if len(reports)!=len(PINS):
        raise ValueError('Expected FORKMOVEZERO, FORKX and FORKGRID')
    prior,history,calendar=m.cut.rank.prior.load(PINS,reports)
    fork.anchors(sources)
    xs=fork.job.moves()
    lanes,changes,samples={},{},{}
    for ms in PAGES:
        lanes[ms],changes[ms],samples[ms]=lane(ms,snapshots,calendar,xs)
    names={k for entries in lanes.values() for _,_,r in entries.values() for step in r['steps'] for k in step['kinds']}
    img,g,cuts,op,cost=h.r.prepare(root,archive,sources)
    h.x.prior.division(op)
    groups={k:z.path(g,cuts,op,cost,k) for k in sorted(names)}
    paths={k:q for k,(_,q) in groups.items()}
    assert paths=={k:prior['paths'][k] for k in names}
    cases=0
    result={}
    for ms,entries in lanes.items():
        assert observed(ms,samples[ms],history,entries,paths)=={200:52,275:34}[ms]
        out={}
        for n,(row,raw,r) in entries.items():
            count=probes(img,row,raw,r,groups,cost)
            cases+=count
            out[n]=r|pricing(row,r,paths)|dict(cases=count)
        result[f'motion{ms}']=out
    assert cases==1044
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,cases=cases,paths=paths,transitions=changes,**result)


if __name__=='__main__':
    print('WAIT_RXFORKMOREMOVE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
