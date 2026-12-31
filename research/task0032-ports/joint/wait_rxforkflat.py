"""X44 #2995. Rank isolated RX packets on a constant-rate motion path."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforktrain as tr, wait_rxforkfgspan as fg

rank,rx,v=tr.rank,tr.rx,tr.v
PINS={'FORKSPAN':'57a984185787196c5cce8e5f5642ff33462a76e46b97622183b21552beb489ae',
      'FORKGRID':rank.PINS['FORKGRID'],
      'FORKFGSPAN':'c1980a6550cdfdea3092e18a186d4c36cd67390ef9e377ee308d0281317fa296',
      'FORKZ':'4ce910ede834a464573fc03abe748e2cc3328473b6758f3adf309144b9f50c82',
      'FORKMOVEZERO':'2ba5d7e270d768c3170d6c1938bbf652c713aaa1cd9432c5412f77ef34bf3203'}
LIMITS=[1279,1919,1919]


def dates(row):
    """Include flags waiting at the cut, each at its original time."""
    active=fg.timer0(row)
    if active!=row['active0'] or any(q=='A' for q,t in active):
        raise ValueError('Unaccounted flags on entry')
    at=row['at']
    begin=min([at]+[t for q,t in active])
    end=row['through']
    calendar=rank.grid.calendar(begin,end)
    for group,q in zip(calendar,'BO',strict=True):
        flag=row['next'+q]
        if (group[0][1] if group else None)!=(flag if flag<=end else None):
            raise ValueError('Unaccounted Timer0 date')
    return calendar


def envelope(row,calendar,paths,front,lag):
    wide=rx.costs(paths,front,True)
    heavy=max([p for _,_,p in calendar[0]]+[85])
    if (heavy>498 or any(p>85 for _,_,p in calendar[1]) or heavy+front[0]+6>lag
            or min(q['minimum'] for q in paths.values())<=5):
        raise ValueError('Timer1 or Timer0 envelope not established')
    service=tr.tail.tail.n.response(wide,heavy,85,rx.GAP)
    for source,date in row['active0']:
        # A request waiting at the cut can use the entire service
        # allowance again from the cut. Keep that extra age even later.
        service[{'B':'compb','O':'overflow'}[source]]+=row['at']-date
    b,o=service['compb'],service['overflow']
    if (b>rank.SERVICE[0] or o>rank.SERVICE[1] or service['compa']>1251
            or b+o>=4096 or max(b,o)+231>=rx.GAP or max(b,o)+1919-v.READ>=4032):
        raise ValueError('Insufficient response or separation')
    return dict(wide=wide,heavy=heavy,service=service)


def classes(row,motion,paths,front,clock):
    """Plain, interior positive, trailing OFF, or one inherited OFF."""
    end=motion['through']
    wide=clock['wide']
    out={0:(row['at'],end,wide)}
    old=row['nextA']
    booking=motion['booking']
    if motion['reverse'] is not None or len(motion['positive'])>1:
        raise ValueError('Not a single positive booking')
    if old is not None:
        _,start,ret=row['compa'][-1]
        if (booking or motion['positive'] or row['pending'] or ret-start!=231
                or not ret<row['at']<old or not 2553<=old-start<=2616):
            raise ValueError('Different outstanding A')
        finish=old+clock['service']['compa']+145
        second=row['nextT']+motion['times'][str(motion['first'])]['low']
        margin=second-(finish+1919-v.READ)
        if margin<=0:
            raise ValueError('A second Timer1 could overlap the inherited OFF')
        clock['singleMargin']=margin
        out[145]=(old,finish,rx.costs(paths,front,False))
    elif booking:
        if (motion['positive']!=[booking['x']] or booking['room']<=0
                or booking['next']-booking['read']<rx.GAP or booking['kind']!='pulse'):
            raise ValueError('Unverified interior pulse')
        out[231]=(booking['read'],end,booking['inside'])
        out[145]=(booking['next'],end,wide)
    elif motion['positive']:
        raise ValueError('Missing pulse proof')
    return out


def pair(motion,paths,front,clock,calendar,extra):
    """The returning and fresh Timer1 in the critical triple cannot predate P."""
    (i,bfee),(j,ofee)=extra
    b,o=calendar
    f=next(t for k,t,p in b if k==i)
    prior=next((p for k,t,p in b if k==i-1 and t==f-4096),None)
    if ((j,f-64,ofee) not in o or (bfee,ofee) not in ((270,80),(276,80)) or not prior
            or motion['nextA'] is not None or len(set(motion['period']))!=1):
        raise ValueError('Unverified paired flags or period')
    x=motion['booking']['x']
    suffix={k:paths[k] for step in motion['steps'] if step['x']>=x for k in step['kinds']}
    owners=[k for k,q in suffix.items() if 'arm' in q]
    proof=tr.tail.bound(suffix,owners,front,prior,(bfee,ofee),clock['heavy'],85,
                        period=motion['period'][0])
    geom=proof['geometry']
    if (proof['wide']!=clock['wide'] or proof['service']!=clock['service'] or
            f-geom['last']-geom['bLatest']<=motion['at']):
        raise ValueError('Missing history or unequal response')
    return dict(b=i,o=j,predecessor=prior,price=proof['first'],curve=proof['prices'],
                longMargin=proof['longMin']-geom['last'],tight=proof['tight']['closest']['margin'])


def flags(t,k,i,calendar,service):
    if i and not k:
        # The previous RX had to be selected before this run began.
        # Earlier higher-priority requests are gone. Keep equality.
        calendar=tuple([r for r in group if r[1]>=t-v.FRAME] for group in calendar)
    return tr.eligible(t,t+LIMITS[k]-v.READ,calendar,service)


def carried(t,i,calendar,extra,wide):
    """Price a pending pair back to its later flag, with one OFF in the RX run."""
    (j,b),(l,o)=extra
    f=next(time for idx,time,fee in calendar[0] if j==idx and b==fee)
    flags=sorted(s for group in calendar for _,s,_ in group if t-v.FRAME<=s<=t+LIMITS[0]-v.READ)
    if (i<=0 or (l,f-64,o) not in calendar[1] or flags!=[f-64,f] or not t-v.FRAME<=f-64<f<t
            or t+LIMITS[0]-v.READ-(f-231)>=rx.GAP):
        raise ValueError('Pair cannot be charged back to the later flag')
    base=tr.s.TX+145+v.READ
    return max(base+wide[1],base+wide[3]+b+o-(t-f))


def packet(row,motion,curves,front,count):
    if (any(motion[k]!=row[k] for k in ('at','nextA','nextT','firstByte','through'))
            or motion['first']!=row['step']+1 or motion['level']!=row['z'][-1]
            or motion['excluded']<=row['through'] or not row['at']<row['firstByte']
            or row['through']!=row['firstByte']+(count-1)*v.FRAME+1919
            or row['fifo'] or row['sticky'] or row['irq'] or not row['enabled'] or row['skip']):
        raise ValueError('Incompatible packet or motion cut')
    paths={k:curves[k] for step in motion['steps'] for k in step['kinds']}
    calendar=dates(row)
    clock=envelope(row,calendar,paths,front,motion['lag'])
    jobs=classes(row,motion,paths,front,clock)
    peak={a:[0]*3 for a in jobs}
    critical=[]
    proofs={}
    for i in range(count):
        t=row['firstByte']+i*v.FRAME
        for k in range(min(3,count-i)):
            extra=flags(t,k,i,calendar,clock['service'])
            for cost,(start,stop,curve) in jobs.items():
                if start>t+LIMITS[k]-v.READ or stop<t:
                    continue
                m=k+len(extra)+bool(cost)
                price=tr.s.TX+v.READ+k*v.RX+cost+sum(p for _,p in extra)
                if cost==145 and k==0 and len(extra)==2 and motion['booking']:
                    first=motion['first']
                    if (motion['booking']['x']==first and
                            t+LIMITS[k]-v.READ<row['nextT']+motion['times'][str(first)]['low']):
                        curve=rx.costs(paths,front,False)
                        clock.setdefault('singleStarts',[]).append(i)
                    elif extra[0][1]>276:
                        # Both flags precede t. If either still matters, count from
                        # the later flag. The only possible A in this class is OFF.
                        bound=carried(t,i,calendar,extra,clock['wide'])
                        if bound>LIMITS[k]:
                            raise ValueError('Paired carry not bounded')
                        clock.setdefault('carried',[]).append([i,bound])
                        peak[cost][k]=max(peak[cost][k],bound)
                        continue
                    else:
                        idx=extra[0][0]
                        if idx not in proofs:
                            proofs[idx]=pair(motion,paths,front,clock,calendar,extra)
                        curve=proofs[idx]['curve']
                        critical.append(i)
                if len(curve)!=6 or min(curve)<=0 or curve!=sorted(curve) or price+curve[m]>LIMITS[k]:
                    raise ValueError('Unproved read',i,k,cost,price+curve[m],extra)
                peak[cost][k]=max(peak[cost][k],price+curve[m])
    return dict(first=row['firstByte'],through=row['through'],byRun=list(map(max,zip(*peak.values()))),
                count=count,clock=clock,classes=peak,pairs=list(proofs.values()),critical=critical)


def size(n):
    if not 238<=n<=273:
        raise ValueError('Unexpected packet')
    return 22 if n<=270 else 10 if n<=272 else 14


def branch(data,ms,prior,windows,fgs,changes,motion,paths):
    records={}
    total=prior['bytes']
    end=prior['tail']
    pending=prior['nextPacket']
    for w in windows[1:]:
        n,last,first,t=w[:4]
        if str(n) not in motion:
            break
        row=fgs['branches'][str(ms)]['cuts'][str(n)]
        count=size(n)
        if (n!=last or n!=pending or row['firstByte']!=first or t+1919!=row['through']
                or row['at']<=end or first-v.FRAME<=end or row['reads']!=68+total):
            raise ValueError('Packet continuity')
        shape=motion[str(n)]
        if shape['needsZTiming']:
            gate=shape['zTiming']
            link=next(c for c in changes if c['packet']>=n)
            if (link['x']!=gate['owner'] or link['flag']!=gate['flag']
                    or link['level']!=shape['level']+1 or gate['flag']<=row['through']):
                raise ValueError('Missing delayed Z handoff')
        r=packet(row,shape,paths,fgs[row['curve']],count)
        r['measured']=tr.review(data,first,count,r['byRun'],68+total)
        records[n]=r
        total+=count
        end=r['through']
        pending+=1
    assert len(records)==len(motion)
    return dict(through=pending-1,bytes=total,remaining=5666-total,tail=end,
                byRun=list(map(max,zip(*(r['byRun'] for r in records.values())))),
                measured=max(r['measured']['peak'] for r in records.values()),packets=records)


def run(traces,*inputs):
    prefix,clock,fgs,z,graph=rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS) and fgs['arbitraryExtra']==6 and graph['cases']==3024
    assert [tr.prev.rank(k) for k in range(3)]==LIMITS
    assert (tr.s.TX,v.FRAME,v.READ,v.RX,rx.GAP)==(84,640,33,82,2470)
    result={}
    for ms,name,stop in ((0,'motion',273),(200,'motion200',257)):
        key=str(ms)
        data=v.host.actual.load(traces/f'pause-{ms}.json',v.host.actual.PINS[ms][0])
        b=branch(data,ms,prefix['branches'][key],clock['branches'][key]['windows'],
                 fgs,z['branches'][key]['changes'],graph[name],graph['paths'])
        assert b['through']==stop and b['remaining']==sum(size(k) for k in range(stop+1,274))
        result[ms]=b
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,branches=result)


if __name__=='__main__':
    print('WAIT_RXFORKFLAT',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
