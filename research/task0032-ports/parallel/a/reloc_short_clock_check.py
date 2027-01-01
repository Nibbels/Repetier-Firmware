"""X44 V2. Check the joint clock from reloc_short_clock.py against four
native originals. Arguments: short native, V2 native, new folder. Use -B.
"""
from bisect import bisect_right
from hashlib import sha256
from itertools import pairwise
import json
from pathlib import Path
import sys

from joint import solo_focus_admit_check as admission
import reloc_age as old
import reloc_resume as resume

FRAME=4096
TICK=391*FRAME
POST=1024
CLOCK='4f605300c3836869aba903436864ab9548e6444b76d34620403f72f6c5076d9e'


def heat(d):
    times,by=old.batches(d)
    b=d['rows']['22']
    ticks=b[390::391]
    masks=d['leaseMask']
    grants=d['grants']
    count=len(grants)
    assert count in (23,24,26) and 65+count<=len(ticks)<=66+count
    assert len(masks)==2*len(ticks)+1
    assert all(t<u for (t,_),(u,_) in pairwise(masks))
    shutdown=2*(65+count)
    off=masks[shutdown][0]
    assert d['commands'][-1]<off<d['x4'][-1][0] and not d['x4'][-1][1]
    assert all(mask==(2 if 130<=k<shutdown else 0) for k,(t,mask) in enumerate(masks))
    periodic=masks[:shutdown]+masks[shutdown+1:]
    ranges=[]
    previous=0
    worst=[]
    margin=[]
    pub=[p[0] for p in by[0]]
    for i,(f,s,_,r) in enumerate(ticks):
        hot,second=periodic[2*i][0],periodic[2*i+1][0]
        assert f<=s<r<hot<second<min(d['states'][-1]['at'],f+TICK)
        ranges.append((f,hot,second))
        if i<65 or i>=65+count:continue
        pos=i-65
        grant=grants[pos]
        assert r<grant[0]<hot
        t,a,ms=by[0][bisect_right(pub,r)-1]
        assert previous<t<=r and hot-f<385024
        assert t>a and hot//256-a//256<=6250
        age=bisect_right(times,hot)*128//125-ms
        assert 0<=age<=100
        span=0 if not pos else bisect_right(times,hot)*128//125-previous_ms
        assert 0<=span<=150
        previous=hot
        previous_ms=bisect_right(times,r)*128//125
        worst.append((hot-f,hot//256-a//256,age,span))
        use=periodic[2*(i+1)][0] if pos+1<count else d['x4'][-1][0]
        margin.append(old.deadline(d['timer3'],grant)-use)
    assert min(margin)>0
    return ranges,dict(passes=len(ticks),hot=count,guard=min(margin),
                       worst=list(map(max,zip(*worst))),
                       flagToSecond=max(z-f for f,_,z in ranges))


def timer(d,extra,ranges):
    b=d['rows']['22']
    start=extra['epoch']
    stop=extra['stop']
    assert extra['phase']==0 and not extra['events']
    assert start<b[0][0] and b[-1][-1]<stop<=b[-1][0]+FRAME
    assert stop<ranges[-1][0]+TICK
    old=start
    reserve=[]
    latency=[]
    span=[]
    for i,((f,hot,second),r) in enumerate(zip(ranges,extra['renewals'],strict=True)):
        t,pc,word,counter,read,sample=r
        assert pc==0x2c84a and second<read==t-22 and f<hot<second
        assert counter==(t//256-start//256)%65536
        assert sample==(read//256-start//256)%65536
        assert word==(sample+12500)%65536
        reserve.append((old//256+12496)*256-t)
        latency.append(t-f)
        span.append(t-old)
        assert t+POST<=min(stop,f+(1597184 if i else 1584067))
        old=read
    reserve.append((old//256+12496)*256-stop)
    assert min(reserve)>0
    flips=extra['wdi']
    assert start<flips[0][0]<b[0][0] and flips[0][-1]==1
    changes=sorted(b[61::125]+b[124::125])
    for i,((_,s,w,e),(at,pc,value)) in enumerate(zip(changes,flips[1:],strict=True)):
        assert s<w<at<e and value==i%2 and pc==(0x2b6c0 if value else 0x2b6c4)
    falling=[start]+[t for t,_,level in flips if not level]+[stop]
    gap=max(t-s for s,t in pairwise(falling))
    assert gap<=126*4096
    return dict(epoch=start,first=latency[0],latency=max(latency),guard=min(reserve),
                longest=max(span)+POST,falls=len(falling)-2,gap=gap)


def windows(d,extra):
    g,r=extra['globalIrq'],extra['rxIrq']
    lo,hi=g['origin'],g['last'][0]
    assert (lo,hi)==(r['origin'],r['last'][0])
    assert lo==d['states'][0]['at']<d['reads'][0][0] and d['reads'][-1][1]<hi
    selected={t:int(v) for v,calls in d['rows'].items() for _,t,*_ in calls}
    assert len(selected)==sum(map(len,d['rows'].values()))
    reads=[t for _,t,_ in d['reads']]
    irq=admission.grid(g,selected,reads,False)
    rx=admission.grid(r,selected,reads,True)
    assert irq['count']-rx['count']==sum(v in admission.HIGH and lo<=t<=hi for t,v in selected.items())
    assert all(t-u==33 for (_,u,_),t in zip(d['rows']['25'],reads,strict=True))
    previous,current=d['packets'][222:224]
    ack,lf=d['acknowledgements'][218]
    assert (previous[0],current[0],ack)==(237,238,233)
    earliest=max(previous[2],lf+640)+640
    last=current[1]+640
    assert earliest==143645146 and last==earliest+16000*d['ms']
    before,first=d['rows']['25'][4973:4975]
    assert before[0]==previous[2] and before[-1]<earliest<=last==first[0]
    assert d['reads'][4974][0]==last and d['reads'][4974][2]==0xcd
    age=admission.upper(r,earliest,last)
    assert rx['wide']==0 and reads[4974]-last<=age==rx['peak'][0]+32<1280
    return dict(irq=irq['peak'][0],rx=rx['peak'][0],positions=last-earliest+1,age=age,
                b=max(row[2]-row[0] for row in d['rows']['22']),
                ovf=max(row[-1]-row[0] for row in d['rows']['23']))


def controls(d,info,ranges):
    def reject(check):
        try:
            check()
        except AssertionError:
            return
        raise AssertionError('mutant accepted')
    for row,column in ((info['wdi'][1],2),(info['renewals'][-1],2)):
        row[column]^=1
        reject(lambda:timer(d,info,ranges))
        row[column]^=1
    d['grants'][0][1]^=32
    reject(lambda:heat(d))
    d['grants'][0][1]^=32
    hist=info['rxIrq']['hist']
    hist['1']+=1
    reject(lambda:windows(d,info))
    hist['1']-=1


def run(a,b,out,profiles):
    bundle=sha256()
    for ms in profiles:
        name=str(ms)+'.json'
        raw=((a if ms<275 else b)/name).read_bytes()
        assert raw.count(resume.NATIVE.encode())==1 and raw==(out/name).read_bytes()
        assert sha256(raw.replace(resume.NATIVE.encode(),resume.PILOT.encode())).hexdigest()==resume.PINS[ms]
        d=json.loads(raw)
        ranges,h=heat(d)
        source=(out/(str(ms)+'.clock')).read_bytes()
        bundle.update(sha256(source).digest())
        info=json.loads(source)
        assert ms==d['ms']
        print(ms,h,timer(d,info,ranges),windows(d,info),flush=True)
        controls(d,info,ranges)
    assert bundle.hexdigest()==CLOCK
    print('clock',bundle.hexdigest(), 'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:4]),list(resume.PINS))
