"""X44 #2995. Bind the first long wait at the end of N19, then allow host gaps."""
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxlate as late, wait_rxmove as move, wait_rxcomp as comp

n,v,poll = late.n,late.v,late.poll
CUT = n.END-poll.LIMIT
END = v.BP+(26944-v.B-1)*poll.GRID-1


def first(data,wall):
    """Use only Timer1 entries completed by N19. No later flags, RX or ACK."""
    cut = move.relaxed(data)
    assert cut['relax']==0 and cut['regular']>=70 and v.C-cut['last']==874
    return departure([(f-v.C,s-v.C,e-v.C) for f,s,e in data['rows']['17']
                      if v.C<=f and e<=v.C+CUT],wall)


def departure(rows,wall):
    if type(wall) is not int or wall<=0 or len(rows)!=24:
        raise ValueError('Expected 24 completed services after the host grant')
    assert [f for f,s,e in rows]==list(range(2127,71151,3001))
    # No clamp or pending flag at these durations even on a retry.
    assert all(f<=s<e<=CUT and e-f+160<2000 for f,s,e in rows)
    f,s,e = rows[-1]
    assert (f,s,e)==(71150,71150,71976)
    # If idle/retrying: TOP <=3000. No previous Timer1 would remain.
    # A running non-Timer1 IRQ or a foreground gap can delay selection.
    delay = max(v.RX,80,n.h.TX,355)+n.null.CURVE[0]+6
    nextReturn = f+3001+delay+wall
    assert nextReturn<=CUT<late.OFLAG
    # Long transaction. Every following charged interval starts no
    # earlier than the compare it funds. Further subdivisions only add time.
    ticks = n.batch.WARM+1
    rest = n.batch.remaining(ticks,32768,False)
    following = f+32769
    paid = following+rest
    assert n.batch.retirements(END-paid)==2
    return dict(flag=f,retiredBy=e,otherwiseBy=nextReturn,nextFlag=following,
                debt=rest,earliestSecond=paid)


def clocks(seed,limits,shift,prices,compensation):
    assert prices==[799,800,803,1070,1072] and seed['lastPublication']==26880
    assert seed['upper']<v.tick.EVERY and v.C+END+1567<seed['wrap']
    assert compensation==354 and END==230105 and late.PRICE==495
    b = []
    for i,t in enumerate(range(v.BP,END+1,poll.GRID),v.B+1):
        old = 2*(i-1)%256
        assert old and (i%125 in (0,62))==(i==26937) and (i%32==0)==(i==late.NUMBER)
        fee = late.PRICE if i==late.NUMBER else poll.QUIET[int(bool((old+2)&4))]
        if i==26937:
            assert t==201434 and (t-v.BP)%poll.WRAP and fee==286
            fee = compensation
        if (t-v.BP)%poll.WRAP==0:
            assert fee==(late.PRICE if t==late.FLAG else 286)
        b.append(fee)
    o = list(range(v.OP,END+1,poll.WRAP))
    assert len(b)==56 and len(o)==15 and all((i-1)*3%125<122 for i,_ in enumerate(o,v.O+1))
    assert limits['b']==v.RX+prices[0]+late.PRICE
    assert limits['o']==v.RX+prices[1]+late.PRICE+80
    assert limits['b']+poll.WARM<poll.GRID
    carry = max(limits['b'],limits['o'])
    # Even a late timer at the beginning and an early one at the end
    # cannot give two B jobs, or B followed by the next overflow.
    cap = 3*v.FRAME-1
    assert carry+cap-v.READ<poll.GRID-64
    # If the exceptional B can affect the group it must be completely
    # between the first warmup return and the next Timer1 flag.
    left = late.FLAG-(cap-v.READ)
    right = late.FLAG+limits['b']+cap
    assert shift['retiredBy']<left and right<shift['nextFlag']
    assert v.RX-v.READ<=n.h.TX
    quiet,adc = [],[]
    for k in range(3):
        base = n.h.TX+k*v.RX+v.READ
        quiet.append(base+max(prices[k],prices[k+1]+355,prices[k+2]+286+80))
        adc.append(base+max(n.null.CURVE[:k+3])+late.PRICE+80)
        assert max(quiet[-1],adc[-1])<=min(k*v.FRAME+poll.LIMIT,cap)
    return dict(compb=len(b),overflow=len(o),start=left,stop=right,
                ordinary=quiet,publication=adc,lastEnd=END-poll.LIMIT)


def observed(data,limit):
    """Compare the wire positions only after completing the bounds."""
    starts = [(i,f-v.C,t-v.C) for i,f,t in data['packets'][:10]]
    assert [i for i,f,t in starts]==list(range(15,25))
    assert all(t-f==22*v.FRAME for _,f,t in starts)
    assert all(a[2]<=z[1] for a,z in zip(starts,starts[1:]))
    assert starts[-1][1]+10*v.FRAME<=limit<starts[-1][1]+11*v.FRAME
    times = [t-v.C for t,b in data['received'][68:] if t-v.C<=limit]
    assert times==[f+j*v.FRAME for _,f,t in starts for j in range(1,23) if f+j*v.FRAME<=limit]
    return dict(last=starts[-2][0],partial=starts[-1][0],lastAt=times[-1],count=len(times),nextAt=starts[-1][1]+11*v.FRAME)


def run(root,archive,sources,traces,extra):
    if not __debug__:
        raise ValueError('Enable assertions')
    timer,prices = late.timer,[]
    def collect(*args):
        paths,slots = timer(*args)
        prices.extend(n.latency(paths,k) for k in range(5))
        return paths,slots
    publication,charges = late.price,[]
    def share(*args):
        charges.append(comp.price(*args))
        return publication(*args)
    with patch.object(late,'timer',collect),patch.object(late,'price',share):
        result = late.run(root,archive,sources,traces,extra)
    assert result['prices']==[517,501,495] and result['steps'][0]==[100001,32768]
    limits = result['limits']
    rows,cuts,starts,histories = [],[],[],[]
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(traces/f'pause-{ms}.json',pin)
        with patch.object(v,'END',END):
            cuts.append(v.seed(data,v.host.actual.load(extra/f't5-{ms}.json',v.tick.lease.PINS[ms])))
        rows.append(first(data,limits['wall']))
        histories.append(data)
    assert len(rows)==4 and all(r==rows[0] for r in rows) and all(c==cuts[0] for c in cuts)
    fee, = charges
    profile = clocks(cuts[0],limits,rows[0],prices,fee)
    for data in histories:
        starts.append(observed(data,profile['lastEnd']))
    assert all(r==starts[0] for r in starts)
    return dict(build=2995,cut=CUT,through=END,upper=cuts[0]['upper'],departure=rows[0],
                traces=len(rows),observed=starts[0],clocks=profile,conditional=True,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXCREDIT',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
