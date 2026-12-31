"""X44 #2995. Bound N245..252 while the four 500 ms warm-up waits are funded."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkidlerx as prefix, wait_rxperiods as periods
from joint import wait_rxforkfgquiet as quiet

idle,rank,v=prefix.idle,prefix.rank,prefix.v
PINS={'FORKIDLERX':'ad87798b3276ea18cce36ba80192504abc344188edb93c2a07baf150b0610608',
      'FORKX':idle.split.PINS['FORKX'],**idle.PINS,'FORKIDLE':prefix.PINS['FORKIDLE']}
END=31599255


def funded(first,delay,issued=0):
    """First possible motion flag from four waits. Never require timely publication."""
    if (type(first) is not int or first<idle.FIRST or type(delay) is not int or
            not 0<=delay<2000 or type(issued) is not int or issued<0):
        raise ValueError('Different warm-up horizon')
    step=sum(idle.split.x.chunks())
    return max(first,issued-delay)+4*step


def price(groups,calendar,paths,fg,first,lag,issued):
    front=[p+6 for p in fg]
    service=prefix.service(paths,front,*calendar)
    base=funded(first,lag)
    later=funded(first,lag,issued)
    rows=[]
    previous=idle.END
    for i,(number,z,start,last,*_) in enumerate(groups,245):
        if (number!=i or number!=z or start-v.FRAME<=previous or
                last-start!=21*v.FRAME or last+rank.rx.p.TAIL>=later):
            raise ValueError('Different packet boundary or motion possible')
        previous=last+rank.rx.p.TAIL
        proof=prefix.reads(start,22,calendar,service)
        rows.append(dict(packet=i,through=previous,needPublication=previous>=base,
                         **proof))
    return dict(clock=service,packets=rows,earliest=base,withPublication=later,
                margin=later-previous,byRun=list(map(max,zip(*(r['byRun'] for r in rows)))))


def calendar(entry):
    b,o=rank.grid.calendar(entry['at'],END)
    assert (b[0][1],o[0][1])==(entry['nextB'],entry['nextO'])
    assert len(b)==111 and b[-1][0]==34602 and entry['counter']+len(b)==194
    assert max(fee for n,f,fee in b)==496 and max(fee for n,f,fee in o)==80
    assert not entry['ticks'] and all(i%391 not in (0,196) for i,_,_ in b)
    # Both possible correction posts are on the same fixed X/Y/Z plateau.
    ticks=[(i,f) for i,f,_ in b if i%125 in (0,62)]
    assert ticks==[(34500,31179482),(34562,31433434)]
    assert entry['plateau']['compare']==ticks[0][0] and entry['plateau']['level']==-5
    return b,o


def guards(entry,branch):
    """Retain the two existing authorizations, crediting no further write."""
    if (entry['mask3']!=2 or entry['mask5'] or entry['flags3']&3 or
            not entry['wrap']<=entry['cleared']<=entry['at']<END<entry['wrap']+rank.grid.t.poll.T3):
        raise ValueError('Different Timer3 epoch or active gate')
    ends=[]
    for group,word in zip(branch['guards'],entry['targets'],strict=True):
        _,value,renew,margin=max(r for r in group if r[0]<entry['at'])
        if word!=value or not margin>0 or renew+margin<=END+rank.grid.t.B_MAX:
            raise ValueError('Missing heater service deadline')
        ends.append(renew+margin)
    return ends


def run(archive,sources,traces,*inputs):
    result,motion,cuts,grid,graph=rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS)
    entry=cuts['cuts']['500']
    branch=grid['branches']['500']
    bounds=guards(entry,branch)
    groups=branch['windows'][1:9]
    assert len(groups)==8 and groups[-1][3]+rank.rx.p.TAIL==END
    assert result['packets']==[238,244] and result['through']==idle.END
    start=result['narrow']['warmup']['firstPossible']
    assert start==result['zeroE']['warmup']['firstPossible']==31163408
    issued=motion['branches']['500']['warmup']['firstFive'][0]
    assert issued==31204442
    assert graph['warmup']==cuts['warmup'] and not graph['compa'] and not graph['activeOnReturn']
    paths=graph['paths']
    data=calendar(entry)
    timer=idle.compare(paths,496,249)
    # Linked queue decisions for each of the four slots at every possible occupancy.
    decisions=periods.warmup(archive,sources)
    assert decisions==6160
    assert periods.late.samples(archive)==[[100001,32768],[67232,32768],[34463,34462]]
    answers={}
    for k in ('narrow','zeroE'):
        fg=[c-6 for c in result[k]['foreground']]
        answer=price(groups,data,paths,fg,start,timer['lag'],issued)
        assert [r['packet'] for r in answer['packets'] if r['needPublication']]==[252]
        assert answer['margin']>0
        answers[k]=answer
    trace=v.host.actual.load(traces/'pause-500.json',v.host.actual.PINS[500][0])
    assert quiet.commands(238,15,trace)==4974+330
    measured=[]
    for group,row in zip(groups,answers['narrow']['packets'],strict=True):
        number,_,t,*_=group
        peak,joined,cross=rank.observed(t,22,trace,4974+(number-238)*22)
        assert peak<=row['byRun'][0] and not joined and not cross
        measured.append([number,peak,joined])
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                packets=[245,252],guards=bounds,bytes=176,through=END,timer=timer,decisions=decisions,
                firstPublished=issued,observed=measured,**answers)


if __name__=='__main__':
    print('WAIT_RXFORKIDLEWAIT',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
