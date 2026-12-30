"""X44 #2995. RX deadlines from the first regular compare through E0 settlement."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwakecut as cut, wait_rxwakefg as fg

wake,cal,v = cut.wake,cut.calendar,cut.v
poll = v.poll
TX,MAX_B,MAX_O = 84,498,80
PINS = {
    'WAKEUP':'fe24ec9d23ffabf4fb8395c11c38e6f99b82e53c00dde99632d71321d2890490',
    'WAKEHEAD':'1de4703119e968d57212538b767f0b1701f6a6bc6a7ac84a97179d674a5ff34a',
    'WAKEPATH':'9c9c33a7966e4a333ac6a8b33140caa7dfb583d30debfe3e818bcbd51374bb1a',
    'THERMAL20':'add3115d3048e53a3b42d680634ac2b0fd660474e1c5b00a0a95756e763eebfe',
    'WAKEFG':'bc4dffbad48d3dcda7975bc1568e0a36e7c56e82cb282cca7375bb6e78fd9f41',
}


def load(name,raw,pin=None):
    if sha256(raw).hexdigest()!=(pin or PINS[name]) or not raw.startswith(('WAIT_RX'+name+' ').encode()):
        raise ValueError('Expected the checked '+name+' line including LF')
    result = json.loads(raw.split(b' ',1)[1])
    assert result['build']==2995 and result['releaseProof'] is False
    return result


def charge(m,front,old,fresh):
    """Own clocks to selection. Displacements can lie on either side of RETI."""
    if type(m) is not int or not 0<=m<=4 or len(front)<m+1:
        raise ValueError('Expected at most four displacements')
    if fresh and fresh['minimum']<=m:
        raise ValueError('Another timer might fit before service')
    best = old['old'][m] if old else 0
    for i in range(m+1 if old else 1):
        for j in range(m-i+1):
            t = (old['ret'][i] if old else 0)+front[j]
            best = max(best,t+(fresh['fresh'][m-i-j] if fresh else 0))
    return best


def envelope(prices,bmax,both):
    """One old UART remainder or cut, at most one COMPB and one overflow."""
    if len(prices)!=5 or not 0<bmax<=MAX_B or not MAX_O<=both<=bmax+MAX_O:
        raise ValueError('Unexpected timer prices')
    assert TX>=max(v.RX,MAX_O,6)
    b = TX+prices[0]+bmax
    o = TX+max(prices[0]+MAX_O,prices[1]+both)
    assert b<=cal.B_MAX and o<=cal.O_MAX
    span = max(b,o)+3*v.FRAME-1-v.READ
    assert span<poll.GRID-64 and poll.WRAP==4*poll.GRID
    reads = []
    for k in range(3):
        work = max(prices[k],prices[k+1]+max(bmax,MAX_O),prices[k+2]+both)
        result = TX+work+k*v.RX+v.READ
        assert result<=min(poll.LIMIT+k*v.FRAME,3*v.FRAME-1),result
        reads.append(result)
    return dict(compb=b,overflow=o,span=span,byRun=reads,prices=prices)


def jobs(length,b=MAX_B):
    """From Timer1 selection. The foreground cannot refill or re-enable TX."""
    if type(length) is not int or length<0 or type(b) is not int or not 0<b<=MAX_B:
        raise ValueError('Expected a nonnegative horizon and a valid COMPB price')
    return ((4+length//v.FRAME)*(TX+v.RX)+(2+length//poll.GRID)*b+
            (2+length//poll.WRAP)*MAX_O)


def wall(own,cap):
    """Strict first-overrun test. Price even an unfinished interrupt in full."""
    if type(own) is not int or own<1 or own+jobs(cap)>=cap:
        raise ValueError('Unproved Timer1 completion horizon')
    return own+jobs(cap)


def timers(paths):
    a,p = paths['wake'],paths['retry']
    assert all(a[k]==p[k] for k in ('old','fresh','ret','minimum','head','slots'))
    assert a['full']==770>=p['full'] and a['ret'][0]==141<160
    lag = MAX_B+fg.front.CURVES['zeroE'][0]+6
    assert lag+a['head']<2000
    rough = lag+a['full']+a['slots']*MAX_B
    assert rough+160<61000
    bound = wall(a['full'],3421)
    assert lag+bound<475802-wake.FLAG
    return dict(lag=lag,crude=rough,wall=bound,interval=[2001,lag+bound+161])


def packets(traces,limit,number):
    snapshots = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times = [t-v.C for t,b in data['received'][68:] if t-v.C<=limit]
        batches = [(n,f-v.C,t-v.C) for n,f,t in data['packets'][:number-14]]
        assert [n for n,_,_ in batches]==list(range(15,number+1))
        assert times==[f+j*640 for _,f,t in batches for j in range(1,23)]
        assert all(t-f==22*v.FRAME for n,f,t in batches)
        assert all(z-t>=v.FRAME for t,z in zip(times,times[1:]))
        following = data['received'][68+len(times)][0]-v.C
        assert following>limit and times[315]==471014
        snapshots.append((len(times),times[-1],following))
    assert len(snapshots)==4 and len(set(snapshots))==1
    return snapshots[0]


def run(traces,waiting,*reports):
    if not __debug__:
        raise ValueError('Enable assertions')
    raw = waiting.read_bytes()
    assert cal.prior(raw)==wake.FLAG-1
    prior = json.loads(next(r for r in raw.splitlines() if r.startswith(b'WAIT_RXWAITING ')).split(b' ',1)[1])
    up,head,info,heat,price = [load(k,f.read_bytes()) for k,f in zip(PINS,reports,strict=True)]
    assert up['earliestReady']==wake.horizon()['earliestReady']==901786
    assert head['outer']==cut.AT and head['earliestPost']>cal.END==heat['through']
    start,end = prior['lastEnd']+1,up['earliestReady']-1
    assert start==470655 and cut.AT<prior['suffix']['clear']<start
    # At the first end s in this interval a covered predecessor
    # ended by s-640. Even +583 drains it before the new byte.
    tail = prior['suffix']
    assert tail['empty']+tail['one']<=start and tail['zero']<v.FRAME
    assert tail['clear']+poll.LIMIT==tail['empty']
    assert prior['timing']['flags'][-1]==wake.FLAG
    a = info['paths']['wake']
    timer = timers(info['paths'])
    curve = tuple(t for t,_ in price['queued'])
    assert curve==fg.QUEUED
    prices = [charge(m,curve,a,a) for m in range(5)]
    b,o = cal.calendar(end=end)
    assert max(t for _,_,t in b)==MAX_B and {t for _,_,t in o}=={MAX_O}
    assert [i for i,f,t in b if i%32==0]==[27008,27040,27072,27104]
    assert [f-64 for i,f,t in b if f%poll.WRAP==v.BP]==[f for i,f,t in o]
    result = envelope(prices,MAX_B,MAX_B+MAX_O)
    early = [charge(m,fg.front.CURVES['zeroE'],a,a) for m in range(5)]
    until = next(f for i,f,t in o if i==7381)-1
    assert max(t for i,f,t in b if f<=until)==339
    assert [(i,t) for i,f,t in b if f<=until and f%poll.WRAP==v.BP]==[(27004,270)]
    wide = envelope(early,339,350)
    endByte = end-(3*v.FRAME-1)
    observed = packets(traces,endByte,34)
    assert observed==(440,856541,918458)
    return dict(build=2995,start=start,through=end,lastEnd=endByte,withoutThermalCut=wide,
                wideThrough=until,window=result,timer=timer,compares=len(b),wraps=len(o),
                observed=observed,conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXSETTLE',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
