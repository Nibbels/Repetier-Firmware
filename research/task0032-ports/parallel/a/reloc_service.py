"""X44 #3006/#1442. Join all temperature ticks to both heater channels.
Use after reloc_bound. Arguments: checkout, pilot traces, native traces,
D's heat_age.py from 738dcc25. Optionally add --events OUT.jsonl.
No Timer5 claim, no new model run, no release verdict.
"""
from argparse import ArgumentParser
from bisect import bisect_right as right
from hashlib import sha256
from importlib.util import module_from_spec,spec_from_file_location
from itertools import pairwise
import json
from pathlib import Path

import reloc_age as old

WRAP=65536*256
DPIN='19276ab67f3eae831fc18b7f65ea79e3de6fc11106207fcbf23ecec4f240642a'


def load(path):
    assert sha256(path.read_bytes()).hexdigest()==DPIN
    spec=spec_from_file_location('checked_heat_age',path)
    mod=module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def boot(d,b):
    # The OUT clearing TOV3 is followed by LDI and STS starting Timer3.
    origin=d['timer3']-3
    assert origin+19==d['w1c']<b[0][0]<=d['w1c']+16384
    assert d['wrap']==(d['timer3']//256+65536)*256
    assert b[0][0]-origin<=17213 and b[63][-1]-origin<=280860
    assert b[254][-1]-origin<=1062833 and b[390][0]-b[254][-1]>=551820
    assert b[390][0]-origin<=1614653
    assert d['restarts']==len(b)+1 and d['polls']==2*len(b) and not d['adcLost']
    # Channel 0 first publishes without a preceding batch start.
    for i,(n,t,c,stamp) in enumerate(d['published'][:4],1):
        assert n==i*32 and c==(i-1)%3 and b[n-1][1]<t<b[n-1][-1]
    assert b[127][-1]<b[390][0]<d['wrap']
    return [b[0][0]-origin,b[63][-1]-origin,b[127][-1]-origin,
            b[254][-1]-origin,b[390][0]-origin]


def wraps(d,b,masks):
    # Each wrap lies immediately before a publishing COMPB. A read may
    # already have acknowledged it. The mask and continuity are invariant
    # through that publishing B either way.
    inactive=[]
    active=[]
    times=[t for t,m in masks]
    for k,t in enumerate(range(d['wrap'],b[-1][-1]+1,WRAP),1):
        j=4096*k-1
        assert b[j-1][-1]<t and b[j][0]==t+1280
        n,p,_,_=d['published'][j//32]
        assert n==j+1 and b[j][1]<p<b[j][-1]
        i=right(times,t)-1
        assert 0<=i and masks[i][0]<t and (i+1==len(times) or b[j][-1]<times[i+1])
        mask=masks[i][1]
        if mask==0:
            inactive.append(t)
        else:
            assert mask==6
            for key in ('grants','bedGrants'):
                g=max(v for v in d[key] if v[0]<t)
                assert old.deadline(d['timer3'],g)>b[j][-1]
                assert not any(t<=x<=b[j][-1] for x,_ in d[key])
            active.append(t)
    assert len(inactive)==6 and 6<=len(active)<=7
    return inactive,active


def passes(d,ticks):
    # The early foreground observer starts with the heated part. Before
    # then only the TIMSK3 pair is available as an outer service witness.
    ctrl=d['controllers']
    m=d['leaseMask']
    assert all(t<u for (t,_),(u,_) in pairwise(m))
    pre=[w for w in m if w[0]<ctrl[0][0]]
    assert len(pre)==130 and pre[-1][0]<d['commands'][1]
    assert all(bits==0 for t,bits in pre)
    assert len(ctrl)+65==len(ticks)
    n=len(d['grants'])
    offers=d['offers']
    assert d['commands'][2]<ctrl[0][0]
    # The two explicit heater-off commands do not count as periodic calls.
    assert d['commands'][-2]<offers[2*n][0]<d['commands'][-1]<offers[2*n+1][0]
    assert [r[2:] for r in offers[2*n:]]==[[0,0],[1,0]]*(len(ctrl)-n+1)
    view=m[len(pre):]
    assert len(view)==len(offers)
    for i,(mask,offer) in enumerate(zip(view,offers,strict=True)):
        assert offer[0]<mask[0] and (i+1==len(view) or mask[0]<offers[i+1][0])
        if i>=2*n:
            assert mask[1]==(4 if i==2*n else 0)
    for j,(f,s,_,ret) in enumerate(ticks):
        if j<65:
            pair=pre[2*j:2*j+2]
            yield 'cold',ret,[(t,t,t) for t,_ in pair]
        else:
            i=j-65
            start=ctrl[i][0]
            assert start>=ret
            k=2*(i+int(i>=n))
            if i>=n:assert view[k-1][0]<start
            assert start<offers[k][0]
            out=[]
            for ch,key in enumerate(('grants','bedGrants')):
                read=offers[k+ch][0]
                mask=view[k+ch][0]
                end=d[key][i][0] if i<n else mask
                assert read<end<=mask and offers[k+ch][2]==ch
                out.append((read,end,mask))
            yield 'positive' if i<n else 'lateZero',start,out


def check(d,D):
    times,by=old.batches(d)
    pressure=old.audit(d,times,by)
    b=d['rows']['22']
    start=boot(d,b)
    cold,active=wraps(d,b,d['leaseMask'])
    ticks=b[390::391]
    assert all(f<=s<=f+3834 and s<w<=s+111 and e-s<=(992 if i%32==0 else 632)
               for i,(f,s,w,e) in enumerate(b,1))
    # Even the wider ADC restart bound is enough to complete before
    # the next selection in these histories, including the final batch.
    gap=min(u[1]-v[1] for v,u in pairwise(b))
    assert gap>1118+D.CONVERSION
    bounds=D.window(32,3834,4281)
    wide=D.window(64,3834,4281)
    assert bounds['senseBy']==385024 and wide['senseBy']==-8192
    slots=[[r[0] for r in rows] for rows in by]
    prev=None
    previous=[0,0]
    rows=[]
    invalid=[]
    for i,(tick,turn) in enumerate(zip(ticks,passes(d,ticks),strict=True),1):
        f,s,_,ret=tick
        mode,begin,steps=turn
        assert ret-f<=4281 and ret<=begin<=steps[0][0]<=steps[0][-1]<steps[1][0]
        assert steps[1][-1]-f<=D.RENEW<D.TICK*D.GRID
        assert f==b[0][0]+(391*i-1)*4096
        if i==1:assert steps[1][-1]-f<=1584067
        for c,(read,consume,mask) in enumerate(steps):
            assert read<=consume<=mask and read-f<=wide['readBy']
            assert consume-begin<=wide['consumeAfterRead']
            first=right(slots[c],begin)-1
            last=right(slots[c],read)-1
            assert 0<=first<=last<=first+1
            t,a,ms=by[c][first]
            assert a<t<=begin and previous[c]<t
            previous[c]=mask
            # The earliest candidate is worst for both ages. An inactive
            # wrap can separately invalidate the Timer3 reservation bit.
            cut=next((x for x in cold if a<x<=mask),None)
            if cut is not None:
                assert mode=='cold' and by[c][last][1]<cut<begin
                invalid.append((i,c))
            age3=mask//256-a//256
            now=right(times,mask)*128//125
            assert age3<=6250 and 0<=now-ms<=100
            oldMs=None
            if c==0:
                if prev is not None:
                    oldMs=right(times,read)*128//125-prev
                    assert 0<=oldMs<=150 and read-f<=bounds['senseBy']
                prev=ms
            rows.append(dict(tick=i,B=391*i,flag=f,kind=mode,channel=c,
                entryBound=begin,readBy=read,ageCheckBy=consume,mask=mask,
                published=t,latest=by[c][last][0],batchStartBound=a,stampMs=ms,
                ageMs=now-ms,ticks=age3,invalidated=cut is not None,priorMs=oldMs))
    assert invalid==[(21,0),(21,1),(42,0),(42,1),(63,1)]
    hot=[x for x in rows if x['kind']=='positive']
    assert len(hot)==2*pressure['pairs']
    limits=[]
    for channel in (0,1):
        group=[x for x in hot if x['channel']==channel]
        limits.append([max(x[k]-x['flag'] for x in group)
                       for k in ('readBy','ageCheckBy','mask')])
    low=[]
    for ch,(key,out) in enumerate((('grants','x4'),('bedGrants','x10'))):
        mask=d['leaseMask'][130+2*pressure['pairs']+ch][0]
        t,on=d[out][-1]
        assert not on and all(not bits&(2<<ch) for u,bits in d['leaseMask'] if u>=mask)
        left=old.deadline(d['timer3'],d[key][-1])-max(t,mask)
        assert left>0
        low.append(left)
    return rows,dict(ticks=len(ticks),pairs=pressure['pairs'],boot=start,
        flagToRETI=max(e-f for f,_,_,e in ticks),low=min(low),
        first=[x['mask']-x['flag'] for x in rows[:2]],minBGap=gap,wraps=len(active),
        maxEntry=max(x['entryBound']-x['flag'] for x in hot),positive=limits,
        maxCold=max(x['mask']-x['flag'] for x in rows if x['kind']=='cold'),
        age3=max(x['ticks'] for x in hot),currentMs=max(x['ageMs'] for x in rows),
        senseMs=max(x['priorMs'] or 0 for x in rows),guard=pressure['beforeGuard'])


def controls(d,D):
    # Deliberately break preheating, warm ADC, paired masks and shutdown.
    def bad(row,key,new):
        value=row[key]
        row[key]=new
        try:
            check(d,D)
        except AssertionError:
            return
        finally:
            row[key]=value
        raise AssertionError('mutation accepted')
    bad(d,'w1c',d['w1c']+1)
    bad(d,'wrap',d['wrap']-1)
    bad(d,'restarts',d['restarts']-1)
    f=d['rows']['22'][1][0]
    bad(d['rows']['22'],1,[f,f+2400,f+2483,f+2780])
    bad(d['leaseMask'][1],1,2)
    bad(d['offers'][-1],2,0)
    bad(d['x10'][-1],1,True)


def transferable(data,D):
    # Separate maxima, so combining them does not require the histories
    # to attain their worst values together. The maxima are hypotheses
    # when applying this result to another foreground history.
    hot=[x for x in data if x['kind']=='positive']
    late=max(x['entryBound']-x['flag'] for x in hot)
    after=[max(x[v]-x['entryBound'] for x in hot)
           for v in ('readBy','ageCheckBy','mask')]
    sense=max(x['readBy']-x['entryBound'] for x in hot if not x['channel'])
    window=lambda n:D.window(n,3834,4281)
    frontier=[D.enter(window(n),*after,to_sense=sense) for n in range(32,65)]
    largest=max(n for n,cap in enumerate(frontier,32) if cap and late<=cap)
    adc=D.enter(window(64),*after)
    assert (late,after,sense)==(119270,[68729,69083,69156],34530)
    assert (largest,frontier[0],frontier[18],frontier[19],adc)==(50,350494,129310,117022,750470)
    print('positive',late,after,sense,'caps 32 50 51',frontier[0],frontier[18],frontier[19],
          'without prior 64',adc)


def run(a):
    old.source(a.tree)
    D=load(a.heat_age)
    data=[]
    paths=old.six.files(a.pilot)
    other=old.six.files(a.native)
    assert not a.pilot.samefile(a.native)
    old.six.digest(paths)
    old.six.digest(other)
    for name in old.six.PROFILES:
        raw=paths[name].read_bytes()
        assert raw==other[name].read_bytes()
        d=json.loads(raw)
        assert d['focus']==name
        rows,stats=check(d,D)
        if name=='steady':controls(d,D)
        data.extend(dict(focus=name,**x) for x in rows)
        print(name,json.dumps(stats,sort_keys=True),flush=True)
    assert len(data)==2*793 and sum(x['kind']=='positive' for x in data)==804
    transferable(data,D)
    raw=''.join(json.dumps(x,sort_keys=True)+'\n' for x in data).encode()
    if a.events:a.events.write_bytes(raw)
    print('events',len(data),sha256(raw).hexdigest(),'controls 7 releaseProof=False')


if __name__=='__main__':
    if not __debug__:raise SystemExit('active assertions required')
    arg=ArgumentParser(description=__doc__)
    for key in ('tree','pilot','native','heat_age'):arg.add_argument(key,type=Path)
    arg.add_argument('--events',type=Path)
    run(arg.parse_args())
