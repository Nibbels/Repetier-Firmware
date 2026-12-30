"""X44 #2995. Bound the temperature tick and remaining wait before the first nominal activation."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxperiods as p, wait_rxfront as front, wait_rxcomp as comp

v,poll = p.v,p.poll
BEGIN,END = 367000,471153
PIN = '06b9bc3c80d09618ad9f38f4e1159577d52baaf1053d7b6d316c2046aa5a46d5'


def prior(raw):
    rows = [r for r in raw.splitlines(keepends=True) if r.startswith(b'WAIT_RXPERIODS ')]
    if len(rows)!=1 or sha256(rows[0]).hexdigest()!=PIN:
        raise ValueError('Expected the checked three ADC windows')
    row = json.loads(rows[0].split(b' ',1)[1])
    assert row['through']==p.END and row['build']==2995 and row['releaseProof'] is False
    return row['timer']


def calendar():
    b,o = [],[]
    for i,f in enumerate(range(v.BP,END+1,poll.GRID),v.B+1):
        if f<=BEGIN:
            assert f+1398<BEGIN
            continue
        assert i%32 and i%128!=1
        cost = poll.QUIET[int(bool((2*i)&4))]
        if i%125 in (0,62):
            assert (i,f,cost,comp.phase(i))==(27000,459482,286,238)
            cost = 354
        b.append((i,f,cost))
    for i,f in enumerate(range(v.OP,END+1,poll.WRAP),v.O+1):
        if f<=BEGIN:
            assert f+1479<BEGIN
            continue
        o.append((i,f,80+5*int((i-1)*3%125>=122)))
    assert [f for i,f,t in b if i%391 in (0,196)]==[p.END+1]
    assert [f for i,f,t in o if t==85]==[393882]
    assert b[-1][1]+poll.GRID>END and o[-1][1]+poll.WRAP>END
    return b,o


def service(paths,fg,m):
    """At most one Timer1, either already active or still to come."""
    if type(m) is not int or not 0<=m<=4:
        raise ValueError('Unexpected displacements')
    best = fg[m]
    for key in ('retire','resume'):
        timer = paths[key]
        assert timer['minimum']>m
        best = max(best,timer['old'][m])
        for i in range(m+1):
            best = max(best,timer['ret'][i]+fg[m-i],fg[m-i]+timer['fresh'][i])
    return best


def bounds(timer,paths,slots,fg):
    assert fg==front.CURVES['zeroE'] and slots==36
    b,o = calendar()
    assert timer['retirementFlags'][-1]==371153 and timer['wall']==10778
    assert timer['retirementFlags'][-2]+2*32769+timer['wall']<BEGIN
    assert BEGIN+1919<p.END
    periods = (32769,32769,34463)
    # First outstanding compare is known. Induct one interval at a time.
    own = max(row['full'] for row in paths.values())
    wall = own+slots*85+3*(355-85)
    assert wall<6144 and 2+6144//poll.GRID==3
    lag = 355+fg[0]+6
    assert lag+wall+1919<min(periods)
    at = timer['retirementFlags'][-1]
    flags = [at]
    for length in periods:
        at += length
        flags.append(at)
    assert at==END+1
    # Previous deadline, ADC spacing and overflow. At most one B can
    # interfere with O. The old one is done 4032 clocks after its flag.
    prices = [service(paths,fg,k) for k in range(5)]
    bmax = 85+prices[0]+355
    omax = 85+max(prices[0],prices[1]+355)+85
    assert bmax+poll.WARM<poll.GRID and bmax<poll.WRITE
    assert max(bmax,omax)+1919<poll.GRID-64
    assert max(t for _,_,t in b)<=355 and max(t for _,_,t in o)==85
    rows = []
    for k in range(3):
        other = max(prices[k],prices[k+1]+355,prices[k+2]+355+85)
        bound = 74+other+k*v.RX+v.READ
        assert bound<=min(poll.LIMIT+k*v.FRAME,1919)
        rows.append(bound)
    return dict(flags=flags,wall=wall,lag=lag,compb=bmax,overflow=omax,prices=prices,
                byRun=rows,compares=len(b),wraps=len(o))


def suffix(result,fg):
    """Last interval with no Timer1, compare B or overflow remaining."""
    b,o = calendar()
    clear = 1+max(b[-1][1]+result['compb'],o[-1][1]+result['overflow'],
                  result['flags'][-2]+result['wall']+result['lag'])
    assert result['flags'][-1]==END+1 and clear<END-poll.LIMIT
    # At s the second predecessor was read by s-1. Allow one whole RX
    # besides a post-read RX or earlier TX tail.
    assert poll.LIMIT==2*v.FRAME-1 and v.RX-v.READ<=p.n.h.TX==74
    one = p.n.h.TX+fg[1]+v.RX+v.READ
    zero = p.n.h.TX+fg[0]+v.READ
    assert zero<one<v.FRAME
    # Older ends <clear are drained by the ordinary deadline. For
    # later ends, the one-predecessor bound itself is below one frame.
    empty = clear+poll.LIMIT
    assert empty<=END-one and END-zero-v.FRAME<=END-one
    return dict(clear=clear,one=one,empty=empty,zero=zero,last=END-zero)


def run(root,archive,sources,traces,report):
    if not __debug__:
        raise ValueError('Enable assertions')
    timer = prior(report.read_bytes())
    proof = front.run(root,archive,traces)
    assert proof['wraps'][-1]>v.C+END+1567
    fg = tuple(cost for cost,_ in proof['curves']['zeroE'])
    paths,slots = p.late.timer(root,archive,sources)
    result = bounds(timer,paths,slots,fg)
    tail = suffix(result,fg)
    last = tail['last']
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times = [t-v.C for t,b in data['received'][68:] if t-v.C<=last]
        packets = [(i,f-v.C,t-v.C) for i,f,t in data['packets'][:15]]
        assert [i for i,f,t in packets]==list(range(15,30))
        assert times==[f+j*640 for _,f,t in packets for j in range(1,23) if f+j*640<=last]
        assert len(times)==315 and times[-1]==470374 and times[-1]+640>last
        assert data['received'][68+len(times)][0]-v.C==471014
    return dict(build=2995,through=END,lastEnd=last,timing=result,suffix=tail,observedBytes=len(times),
                conditional=True,activeMotion=False,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXWAITING',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
