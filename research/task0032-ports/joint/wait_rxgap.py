"""X44 #2995. Variable RX spacing through the first credit after the initial five."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxnext as n

v = n.v
END = v.BP+24*v.poll.GRID-1
LIMIT = END-v.poll.LIMIT
PIN = '2d4f17093c18ddf9fdcdac90959e8df28b317f96e90175e960d0c96a8a6461ec'


def timer(prices,rows):
    """Bound timer services before using them as carry-in. No RX witness."""
    b = [row for row in rows if row[0]%v.poll.GRID==v.BP]
    o = [row for row in rows if row[0]%v.poll.WRAP==v.OP]
    assert len(b)==24 and len(o)==7 and len(b)+len(o)==len(rows)
    assert [t for t,_,_ in b]==list(range(v.BP,END+1,v.poll.GRID))
    assert [t for t,_,_ in o]==list(range(v.OP,END+1,v.poll.WRAP))
    assert v.BP-v.OP==64 and v.poll.WRAP==4*v.poll.GRID
    assert {t for t,_,_ in b[::4]}=={t+64 for t,_,_ in o[:-1]}
    assert all(t==80 for _,_,t in o) and max(t for _,_,t in b[::4])==286
    # B has priority. Even an already selected RX, TX or O costs <=82.
    latestB = v.RX+prices[0]+max(t for _,_,t in b)
    assert latestB<v.poll.WRITE and latestB+v.poll.WARM<v.poll.GRID
    assert latestB<v.poll.GRID-64
    # Previous B is done. O can be displaced by only the paired B.
    latestO = v.RX+max(prices[0],prices[1]+286)+80
    assert latestO<v.poll.GRID and latestO<64+v.poll.GRID
    return latestB,latestO


def envelope(prices,rows):
    """Any first unread end s, and any one, two or three continuous demands."""
    if len(prices)!=5 or any(type(t) is not int or t<=0 for t in prices):
        raise ValueError('Bad displacement prices')
    b,o = timer(prices,rows)
    # Count even partially served timers at full price. If two can
    # occur in one window they are O and the B due 64 clocks later.
    span = max(b,o)+3*v.FRAME-1-v.READ
    assert span<v.poll.GRID-64
    assert v.RX-v.READ<=n.h.TX==74
    assert v.FIRST>v.OP+o and n.batch.retirements(END-n.FIRST_MOVE)==3<n.batch.slots.WARM
    levels = []
    for k in range(3):
        costs = (prices[k],prices[k+1]+355,prices[k+2]+286+80)
        assert max(t for _,_,t in rows)<=355
        total = n.h.TX+max(costs)+k*v.RX+v.READ
        assert total<=min(v.poll.LIMIT+k*v.FRAME,3*v.FRAME-1)
        levels.append(total)
    return dict(compb=b,overflow=o,span=span,latency=levels)


def credits(first,second):
    """The host credits on ACK LF shift completion. Times relative to C."""
    if any(type(t) is not int or t<0 for t in (first,second)) or second<first:
        raise ValueError('Bad ACK order')
    start = n.END-v.poll.LIMIT
    def packet(after,lf):
        base = max(after,lf+v.FRAME)
        count = max(0,min(v.COUNT,(LIMIT-base)//v.FRAME))
        return base+v.COUNT*v.FRAME,count
    tail,twenty = packet(start,first)
    end,twentyone = packet(tail,second)
    return [tail,twenty,end,twentyone]


def host():
    assert (END,LIMIT)==(99033,97754)
    h = v.host.credit.host()
    assert [len(a) for a in h.packets[:7]]==[v.COUNT]*7
    gate = LIMIT-(v.COUNT+1)*v.FRAME
    assert credits(gate,gate)[1]==22 and credits(gate+1,gate+1)[1]==21
    threshold = LIMIT-6*v.FRAME
    assert credits(79760,threshold)==[94480,22,108634,5]
    assert credits(79760,threshold+1)[-1]==4
    return dict(lastEligible=LIMIT,ack15=gate,ack16ForFive=threshold,
                earliest=credits(79760,93840))


def run(root,archive,sources,traces,extra):
    if not __debug__:
        raise ValueError('Enable assertions')
    result = n.run(root,archive,sources,traces,extra)
    line = 'WAIT_RXNEXT '+json.dumps(result,sort_keys=True)+'\n'
    assert sha256(line.encode()).hexdigest()==PIN
    with patch.object(v,'END',END):
        rows = v.flags()
        upper = result['seed']['tick']+n.h.q.quota(END)[0][1]
        assert upper<v.tick.EVERY and v.C+END+1567<result['seed']['wrap']
    clocks = envelope(result['direct']['prices'],rows)
    observed = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        times = [t-v.C for t,_ in data['received'][68:] if t-v.C<=LIMIT]
        assert times==list(range(v.FIRST,LIMIT+1,v.FRAME))
        observed.append(len(times))
    return dict(build=2995,clocks=clocks,host=host(),observedEnds=observed,tickUpper=upper,
                conditional=True,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXGAP',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
