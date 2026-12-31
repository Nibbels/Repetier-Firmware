"""X44 #2995. Allow both B33626 tasks without a later foreground observation."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkedge as edge, wait_rxforkfg as fg, wait_rxforkmovetime as mt

tr,v=edge.tr,edge.v
FIRST,END,COUNT=edge.FIRST,edge.END,edge.COUNT
POST=fg.DATE(33626)
PINS={**edge.PINS,'LASTFG':fg.PINS['LASTFG'],'FORKX':fg.PINS['FORKX']}
HEAD='1c3df50bed4d781344829dfed61c396aa3f352b79e022b0aab28995c372dec35'


def foreground(directory,cut,clock,history):
    # Pin only the preceding dispatcher, even if the file also has later samples.
    at=fg.HEADS[275]
    head=json.loads((directory/'275.json').read_bytes())[str(at)]
    raw=(directory/f'275-{at}').read_bytes()
    if (sha256((json.dumps(head,sort_keys=True)+'\n').encode()).hexdigest()!=HEAD
            or len(raw)!=8736 or sha256(raw).hexdigest()!=head['memory']):
        raise ValueError('Different pre-burst dispatcher')
    k=fg.state(head)
    assert head['at']==at<cut['at'] and head['samples']==cut['samples']==2
    assert head['targets']==cut['targets'] and head['cleared']==cut['cleared']
    assert head['wrap']==cut['wrap'] and not cut['ticks'] and cut['reads']==4974
    assert head['commands']==cut['commands']==230 and head['reads']==head['received']==4974
    assert not head['fifo'] and min(head['queue'][-1],history['low'])>0
    assert k==33612 and fg.DATE(k+1)<cut['at']<fg.DATE(k+2)==cut['nextB']
    assert [i for i in range(k+1,k+392) if i%391 in (0,196) and fg.DATE(i)<=END]==[33626]
    assert FIRST<POST<END<fg.DATE(k+392)
    return fg.gates(head,cut['at'],END,clock)


def intervals(ret8100,held,ret8106,flag8108,gate):
    """Closed intervals relative to FIRST. At most one Timer1 can intersect each."""
    if not (49000<=ret8100<=51200 and held<51840 and ret8106<=75520 and 81900<=flag8108<=82900):
        raise ValueError('Missing timing condition')
    low1=gate['times'][8101]['low']
    low8=gate['times'][8108]['low']
    lag=gate['lag']
    if (low1,low8,lag)!=(3471,3690,872):
        raise ValueError('Unexpected Timer1 separation')
    # No next flag before RETI. A flag at the selection limit still counts.
    return [[51200,49000+low1-1],[75520,81900-1],[82900+lag,81900+low8-1]]


def timing(data,cut,gate):
    base=v.C+FIRST
    timers=[tuple(t-base for t in r[:3]) for r in data['rows']['17'] if base<=r[0]<base+85000]
    if (len(timers)<22 or timers[0][0]!=cut['nextT']-FIRST or
            any(not f<=s<r<=g for (f,s,r),(g,_,_) in zip(timers,timers[1:]))):
        raise ValueError('Unbound Timer1 sequence')
    a=edge.observations(data,cut)
    observation=[timers[8100-8087][2],a['observed'][1],timers[8106-8087][2],timers[8108-8087][0]]
    spans=intervals(*observation,gate)
    a['before'][1]=51840
    return a,observation,spans


def reads(calendar,clock,classes,narrow,single,spans):
    """Never split the continuous stream at the post, a timer, or a packet boundary."""
    maxima={name:[0]*3 for name in classes}
    tight=[]
    for i in range(COUNT):
        t=FIRST+i*v.FRAME
        for k in range(min(3,COUNT-i)):
            limit=tr.prev.rank(k)
            until=t+limit-v.READ
            flags=calendar
            if i and not k:
                flags=tuple([r for r in seq if r[1]>=t-v.FRAME] for seq in calendar)
            extra=tr.eligible(t,until,flags,clock['service'])
            for name,(early,before,fee,curve) in classes.items():
                if early>until or before<=t:
                    continue
                m=k+int(bool(fee))+len(extra)
                fixed=tr.s.TX+k*v.RX+v.READ+fee+sum(p for _,p in extra)
                if name not in ('positive','turn'):
                    if until<POST:
                        curve=narrow
                    elif fixed+curve[m]>limit and any(lo<=t-FIRST and until-FIRST<=hi for lo,hi in spans):
                        tight.append([i,k,name])
                        curve=single
                price=fixed+curve[m]
                if price>limit:
                    raise ValueError('Unproved read',i,k,name,extra,price)
                maxima[name][k]=max(maxima[name][k],price)
    return dict(byRun=list(map(max,zip(*maxima.values()))),classes=maxima,singleNeeded=tight)


def run(traces,directory,*inputs):
    if not __debug__ or len(inputs)!=len(PINS):
        raise ValueError('Expected pinned reports and assertions')
    graph,cuts,grid,quiet,tx,front,x=edge.rank.prior.load(PINS,inputs)
    cut,shape,clock=cuts['cuts']['275'],graph['motion']['275'],grid['branches']['275']
    assert shape['firstByte']==cut['firstByte']==FIRST and shape['through']==END
    assert clock['windows'][0][:4]==[238,243,FIRST,END-1919] and quiet['bytes']['275']==COUNT
    assert (tr.s.TX,v.FRAME,v.RX,v.READ,edge.rx.GAP)==(84,640,82,33,2470)
    assert tx['graph']['prices']==[61,74,78,84] and front['arbitraryExtra']==6
    guards=foreground(directory,cut,clock,x['branches']['275'])
    assert front['narrow']==quiet['narrow']==list(fg.quiet.rev.CURVE)
    assert front['bedOff']==list(fg.quiet.front.CURVES['bedOff'])
    paths={q:graph['paths'][q] for step in shape['steps'] for q in step['kinds']}
    calendar,wide=tr.window(cut,END,paths,front['bedOff'])
    single=edge.rx.costs(paths,front['bedOff'],False)
    narrow=edge.rx.costs(paths,front['narrow'],True)
    gate=mt.bounds(275,shape,paths,cut,wide['service']['compa'],front['bedOff'][0])
    data=v.host.actual.load(traces/'pause-275.json',v.host.actual.PINS[275][0])
    anchors,observed,spans=timing(data,cut,gate)
    dates=edge.ranges(shape,paths,anchors)
    classes=edge.prices(shape['steps'],paths,dates,anchors,wide)
    result=reads(calendar,wide,classes,narrow,single,spans)
    measured=tr.review(data,FIRST,COUNT,result['byRun'])
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,first=FIRST,through=END,count=COUNT,post=POST,guards=guards,
                anchors=anchors,observed=observed,intervals=spans,clock=wide,single=single,
                margin=gate['margin'],measured=measured,**result)


if __name__=='__main__':
    print('WAIT_RXFORK33626',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
