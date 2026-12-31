"""X44 #2995. Five packet reads at 275 ms entirely before the next Timer1."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforktrain as train, wait_rxforkz as z

s,v,rx,rank=train.s,train.v,train.rx,train.rank
PINS={'FORKFGSPAN':z.PINS['FORKFGSPAN'],'FORKGRID':z.PINS['FORKGRID'],
      'FORKZ':'4ce910ede834a464573fc03abe748e2cc3328473b6758f3adf309144b9f50c82',
      'BRAKETX':rank.PINS['BRAKETX']}
PACKETS=(248,249,250,256,257)


def idle(row):
    t=row['at']
    if (row['irq'] or not row['enabled'] or row['skip'] or row['sticky'] or row['fifo']
            or row['received']!=row['reads'] or row['curve']!='narrow' or row['active0']
            or row['mask']!=517 or row['flags']&row['mask'] or row['nextA'] is not None
            or row['pending'] or not t<min(row[k] for k in ('nextT','nextB','nextO','firstByte'))):
        raise ValueError('Old service, RX backlog or active COMPA')
    return row['nextT']


def service(calendar,front):
    # Price the initial UART remainder even where the release was at RETI.
    # No A or motion is admitted until the independently checked nextT.
    b,o=calendar
    heavy=max(p for _,_,p in b)
    wrap=max(p for _,_,p in o)
    if heavy>498 or wrap>85 or len(front)!=7 or front!=sorted(front) or front[0]!=176:
        raise ValueError('Different Timer0 or foreground price')
    bmax=max(s.TX,v.RX,wrap)+front[0]+heavy
    omax=max(s.TX,v.RX)+front[1]+heavy+wrap
    if (bmax>rank.SERVICE[0] or omax>rank.SERVICE[1] or bmax>=s.poll.WRITE
            or s.poll.GRID-bmax<=s.poll.WARM or max(bmax,omax)+rx.p.TAIL-v.READ>=4032):
        raise ValueError('Missing Timer0 service or possible extra pair')
    return dict(compb=bmax,overflow=omax)


def reads(first,calendar,front,clock,next_t):
    """Bound each possible run origin, leaving two fewer origins for rank 3."""
    limits=[0]*3
    latest=0
    peak=0
    for i in range(22):
        t=first+i*v.FRAME
        for k in range(min(3,22-i)):
            deadline=rank.prev.rank(k)
            fees=train.eligible(t,t+deadline-v.READ,calendar,clock)
            price=sum(p for _,p in fees)
            peak=max(peak,price)
            selection=max(s.TX,v.RX)+k*v.RX+price+front[k+len(fees)]
            if selection+v.READ>deadline or t+selection>=next_t:
                raise ValueError('Unproved RX selection before next Timer1')
            limits[k]=max(limits[k],selection+v.READ)
            latest=max(latest,t+selection)
    # The RX ISR is not preemptible, but here even its RETI precedes nextT.
    if latest+v.RX>=next_t:
        raise ValueError('Last RX return might reach the next Timer1')
    return dict(byRun=limits,peakPair=peak,latestSelection=latest,
                selectionMargin=next_t-latest,returnMargin=next_t-latest-v.RX)


def run(traces,*inputs):
    if not __debug__ or len(inputs)!=len(PINS):
        raise ValueError('Expected FORKFGSPAN, FORKGRID, FORKZ and BRAKETX')
    starts,grid,plateau,tx=rank.prior.load(PINS,inputs)
    assert (s.TX,v.RX,v.READ,v.FRAME,rx.p.TAIL)==(84,82,33,640,1919)
    assert tx['graph']['prices']==[61,74,78,84] and starts['arbitraryExtra']==6
    front=[p+6 for p in starts['narrow']]
    z275=plateau['branches']['275']
    assert z275['windows']==30 and [q['packet'] for q in z275['changes']]==[264]
    windows={w[0]:w for w in grid['branches']['275']['windows']}
    packets={}
    for n in PACKETS:
        row=starts['branches']['275']['cuts'][str(n)]
        next_t=idle(row)
        first=row['firstByte']
        last=first+21*v.FRAME
        assert windows[n][:4]==[n,n,first,last] and row['through']==last+rx.p.TAIL
        assert row['reads']==68+22*(n-15) and row['packet']==n and row['z'][-1]==-5
        calendar=rank.grid.calendar(row['at'],row['through'])
        assert [x[0][1] for x in calendar]==[row['nextB'],row['nextO']]
        clock=service(calendar,front)
        proof=reads(first,calendar,front,clock,next_t)
        packets[n]=dict(first=first,last=last,nextT=next_t,clock=clock,**proof)
    # Raw RX reads are a regression check only.
    data=v.host.actual.load(traces/'pause-275.json',v.host.actual.PINS[275][0])
    measured={n:train.review(data,r['first'],22,r['byRun'],68+22*(n-15)) for n,r in packets.items()}
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                pause=275,packets=packets,bytes=22*len(packets),observed=measured,front=front)


if __name__=='__main__':
    print('WAIT_RXFORKCLEAR',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
