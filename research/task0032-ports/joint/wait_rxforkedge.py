"""X44 #2995. Bound the 275 ms reversal without a cut in the receive stream."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforktrain as tr, wait_rxforkmove as move, wait_reverse as reverse

rank,pulse,v,rx=tr.rank,tr.pulse,tr.v,tr.rx
PINS={'FORKMOVE':'f6cc1087b2e7b66e6a029605530ad5927f293387886bea7f2089bb4a81a8a51b',
      'FORKCUT':move.PINS['FORKCUT'],'FORKGRID':rank.PINS['FORKGRID'],
      'FORKFGQUIET':'59756aba792611dfbbef889660a255a6290f0b04210636a5876c1739ef5e1ae5',
      'BRAKETX':rank.PINS['BRAKETX']}
FIRST=27547637
COUNT=132
END=FIRST+(COUNT-1)*v.FRAME+rx.p.TAIL


def observations(data,cut):
    """Only two latest return bounds and one lower flag bound enter pricing.
    No observations of RX, B, O, or the subsequent reversal are needed.
    """
    t=v.C+FIRST
    timers=[tuple(x-t for x in r[:3]) for r in data['rows']['17'] if t<=r[0]<t+61000]
    a=[tuple(x-t for x in r[:3]) for r in data['rows']['21'] if t<=r[1]<t+59520]
    if (len(timers)!=17 or timers[0][0]!=cut['nextT']-FIRST or cut['xyz'][0]+1372!=8086 or
            any(not f<=s<r<=g for (f,s,r),(g,_,_) in zip(timers,timers[1:])) or
            timers[16][0]<59691 or len(a)!=4 or
            [r-s for _,s,r in a]!=[231,145,231,168]):
        raise ValueError('Different Timer1 or COMPA history')
    for i,k,limit in ((0,6,26240),(2,13,59520)):
        if not (timers[k][1]<=a[i][1]<a[i][2]<=timers[k][2] and
                a[i][1]+rx.GAP<=a[i+1][1]<a[i+1][2]<limit):
            raise ValueError('Early pulse not inside owner or late stop')
    return dict(observed=[a[1][2],a[3][2],timers[16][0]],
                before=[26240,59520],notBefore=59691)


def ranges(motion,paths,anchors):
    """Earlier service proof must ensure the 2470 gap, path and booking order."""
    steps=motion['steps']
    assert [r['x'] for r in steps]==list(range(8087,8112))
    assert motion['positive']==[8093,8100] and motion['reverse']==8107
    dates={}
    flag=motion['nextT']
    for row in steps:
        x=row['x']
        if x==8103:
            flag=max(flag,FIRST+anchors['notBefore'])
        seq=[paths[q] for q in row['kinds']]
        if x in (8093,8100,8107):
            dates[x]=flag+min(q['read'][0] for q in seq)
        flag+=min(q['anchor'][0] for q in seq)+row['period']-4
    if flag<=END or any(dates[k]+rx.GAP>=FIRST+end for k,end in
                        zip((8093,8100),anchors['before'],strict=True)):
        raise ValueError('Incomplete timer range')
    return dates


def prices(steps,paths,dates,anchors,clock):
    """Each tuple describes first possible selection and excluded end of activity."""
    def inside(xs):
        return pulse.inside({q:paths[q] for step in steps if step['x'] in xs for q in step['kinds']})
    wide=clock['wide']
    cost=reverse.COST
    assert (cost['empty'],cost['held'],cost['turn'],cost['reverse'])==(145,168,183,231)
    first,second=(FIRST+f for f in anchors['before'])
    return dict(plain=(FIRST,END,0,wide),
                positive=(dates[8093],second,231,inside((8093,8100))),
                off=(dates[8093]+rx.GAP,first,145,wide),
                held=(dates[8100]+rx.GAP,second,168,wide),
                turn=(dates[8107],END,183,inside((8107,))),
                after=(dates[8107]+rx.GAP,END,231,wide))


def check(calendar,clock,classes):
    maxima={name:[0]*3 for name in classes}
    trimmed=[]
    for i in range(COUNT):
        t=FIRST+i*v.FRAME
        for k in range(min(3,COUNT-i)):
            until=t+tr.prev.rank(k)-v.READ
            extra=tr.eligible(t,until,calendar,clock['service'])
            if k==0 and i:
                # The preceding byte must already have been read. Preserve
                # a tie at the previous byte end exactly as in FORKEARLY.
                keep=tuple([r for r in seq if r[1]>=t-v.FRAME] for seq in calendar)
                current=tr.eligible(t,until,keep,clock['service'])
                if current!=extra:
                    trimmed.append(i)
                extra=current
            for name,(early,before,fee,curve) in classes.items():
                if early>until or before<=t:
                    continue
                m=k+int(fee>0)+len(extra)
                price=tr.s.TX+k*v.RX+v.READ+fee+curve[m]+sum(p for _,p in extra)
                if price>tr.prev.rank(k):
                    raise ValueError('Unproved read',i,k,name,extra,price)
                maxima[name][k]=max(maxima[name][k],price)
    return dict(classes=maxima,byRun=list(map(max,zip(*maxima.values()))),trimmed=trimmed)


def run(traces,*inputs):
    graph,cuts,calendar,fg,tx=rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS) and tx['graph']['prices']==[61,74,78,84]
    assert (tr.s.TX,v.FRAME,v.RX,v.READ,rx.GAP)==(84,640,82,33,2470)
    cut=cuts['cuts']['275']
    motion=graph['motion']['275']
    assert motion['firstByte']==cut['firstByte']==FIRST and motion['through']==END
    assert calendar['branches']['275']['windows'][0][:4]==[238,243,FIRST,END-1919]
    assert fg['bytes']['275']==COUNT
    paths={q:graph['paths'][q] for step in motion['steps'] for q in step['kinds']}
    flags,clock=tr.window(cut,END,paths,fg['narrow'])
    data=v.host.actual.load(traces/'pause-275.json',v.host.actual.PINS[275][0])
    anchors=observations(data,cut)
    dates=ranges(motion,paths,anchors)
    classes=prices(motion['steps'],paths,dates,anchors,clock)
    result=check(flags,clock,classes)
    measured=tr.review(data,FIRST,COUNT,result['byRun'])
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,curve='narrow',first=FIRST,through=END,count=COUNT,
                anchors=anchors,earliest=dates,clock=clock,measured=measured,**result)


if __name__=='__main__':
    print('WAIT_RXFORKEDGE',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
