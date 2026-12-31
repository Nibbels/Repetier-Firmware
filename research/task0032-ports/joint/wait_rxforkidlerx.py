"""X44 #2995. N238..244 after 500 ms, including the ADC pair and partial warm-up."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkidle as idle, wait_rxforkrank as rank

v,s,rx=rank.v,rank.s,rank.rx
FIRST,END=idle.FIRST,idle.END
PINS={'FORKIDLE':'958b9d5d11b1d08468364e3d71ff426d6f90fa92a136d2e114d6c531a8043742',
      **idle.PINS,
      'FORKFGQUIET':'59756aba792611dfbbef889660a255a6290f0b04210636a5876c1739ef5e1ae5',
      'BRAKETX':rank.PINS['BRAKETX']}


def service(paths,front,b,o):
    """Until any first breach of the flag or ADC timing bounds, allow both timers."""
    if len(front)!=7 or front!=sorted(front) or not 0<front[0]<=249:
        raise ValueError('Different foreground bounds')
    wide=rx.costs(paths,front,True)
    heavy=max(p for _,_,p in b)
    overflow=max(p for _,_,p in o)
    if heavy>498 or overflow>s.TX or s.TX<v.RX:
        raise ValueError('Different device prices')
    compb=s.TX+wide[0]+heavy
    wrap=s.TX+wide[1]+heavy+overflow
    if (compb>rank.SERVICE[0] or wrap>rank.SERVICE[1] or compb>=s.poll.WRITE or
            s.poll.GRID-compb<=s.poll.WARM or wrap+rx.p.TAIL-v.READ>=s.poll.GRID-64):
        raise ValueError('Timer0 recurrence or second flag')
    return dict(compb=compb,overflow=wrap,wide=wide)


def separate(paths,front,clock,compare,b,o):
    """From any idle flag f, end before f+3001. Count the initial partial
    UART and even charge both B jobs in full on top of all eleven UART jobs.
    If the first byte arrives inside Timer1 it need not wait for a fresh one.
    """
    cap=3001
    if (cap+clock['compb']>=2*s.poll.GRID or cap+clock['overflow']>=s.poll.WRAP or
            len(b)<2 or any(y-x!=s.poll.GRID for (_,x,_),(_,y,_) in zip(b,b[1:])) or
            any(y-x!=s.poll.WRAP for (_,x,_),(_,y,_) in zip(o,o[1:]))):
        raise ValueError('Unverified idle multiplicities')
    pwm=sum(sorted(p for _,_,p in b)[-2:])
    overflow=max(p for _,_,p in o)
    p=paths['idle']
    wall=p['full']+(p['minimum']+1)*s.TX+front[0]+6+pwm+overflow
    # Until selection (not the read). All earlier B/O work is charged
    # above, including the possible pair after RETI.
    selection=wall+front[2]
    if wall+p['guard']>=cap-1 or selection>=cap:
        raise ValueError('Cannot separate the old idle service and a fresh timer')
    for key in ('retire','resume'):
        top,finish=compare['periods'][key]
        if finish+rank.prev.rank(0)-v.READ>=top+1:
            raise ValueError('Long timer not separated')
    # A short retry *can* overlap. Include the whole range of new timers.
    single=rx.costs(paths,front,False)
    first=[max(single[m],max(rx.charge(m,front,paths['retry'],q)
                             for q in paths.values())) for m in range(3)]
    return dict(idleWall=wall,selection=selection,idlePeriod=cap,first=first)


def earliest(next_t,front,clock,timing,b,o):
    """Before any publication the only period is the unclamped idle one.
    Even a candidate selected just after N238 cannot appear earlier."""
    last=FIRST+21*v.FRAME
    t=next_t
    skipped=[]
    while t<=last:
        possible=rank.prev.eligibility(b,t,t,clock['compb'])+rank.prev.eligibility(o,t,t,clock['overflow'])
        latest=t+max([s.TX]+[p for _,p in possible])+front[0]+6
        if latest>=last:
            break
        skipped.append([t,latest])
        t+=timing['idlePeriod']
    return dict(before=skipped,firstPossible=t,second=t+100001,margin=t+100001-END)


def reads(first,length,calendar,clock,initial=None):
    """Price up to three reads together, including runs across packet boundaries."""
    if type(length) is not int or length<1:
        raise ValueError('Missing UART bytes')
    by=[0,0,0]
    cases=0
    critical=[]
    for i in range(length):
        t=first+i*v.FRAME
        for k in range(min(3,length-i)):
            deadline=rank.prev.rank(k)
            end=t+deadline-v.READ
            b,o=calendar
            extra=rank.prev.eligibility(b,t,end,clock['compb'])+rank.prev.eligibility(o,t,end,clock['overflow'])
            curve=initial if k==0 and initial is not None else clock['wide']
            price=s.TX+v.READ+k*v.RX+curve[k+len(extra)]+sum(fee for _,fee in extra)
            if price>deadline:
                raise ValueError('Late conditional read',i,k,price)
            if k==0 and len(extra)==2 and sum(c for _,c in extra)>418:
                critical.append(i)
            by[k]=max(by[k],price)
            cases+=1
    return dict(byRun=by,cases=cases,heavyPair=critical)


def plan(paths,curve,entry,compare,calendar):
    front=[p+6 for p in curve]
    clock=service(paths,front,*calendar)
    timing=separate(paths,front,clock,compare,*calendar)
    first=earliest(entry['nextT'],front,clock,timing,*calendar)
    assert first['firstPossible']==31163408 and len(first['before'])==5
    prices=reads(FIRST,154,calendar,clock,timing['first'])
    return dict(foreground=front,clock=clock,opening=timing,warmup=first,**prices)


def observe(traces,first,count,limits,offset):
    data=v.host.actual.load(traces/'pause-500.json',v.host.actual.PINS[500][0])
    peak,joined,cross=rank.observed(first,count,data,offset)
    maxima=[0]*3
    previous=None
    for end,read,_ in data['reads'][offset:offset+count]:
        if previous is None or previous<end:
            start,k=end,0
        else:
            k+=1
        if read-start>limits[k]:
            raise ValueError('Measured time above bound')
        maxima[k]=max(maxima[k],read-start)
        previous=read
    return dict(peak=peak,joined=joined,cross=cross,byRun=maxima)


def run(traces,*inputs):
    graph,cuts,grid,quiet,tx=rank.prior.load(PINS,inputs)
    assert len(inputs)==len(PINS) and (s.TX,v.FRAME,v.READ,v.RX)==(84,640,33,82)
    assert tx['graph']['prices']==[61,74,78,84]
    entry=cuts['cuts']['500']
    assert entry['firstByte']==graph['first']==FIRST and graph['through']==END
    assert not graph['compa'] and not graph['activeOnReturn'] and graph['warmup']==cuts['warmup']
    assert quiet['bytes']['500']==154 and END==FIRST+153*v.FRAME+rx.p.TAIL
    assert grid['branches']['500']['windows'][0]==[238,244,FIRST,END-rx.p.TAIL,495,[34496,9253,575]]
    calendar=rank.grid.calendar(entry['at'],END)
    assert [g[0][1] for g in calendar]==[entry['nextB'],entry['nextO']]
    assert entry['flags']&entry['mask']==0 and entry['fifo']==0
    paths=graph['paths']
    assert graph['compare']==idle.compare(paths,495,249)
    answers={k:plan(paths,quiet[k],entry,graph['compare'],calendar) for k in ('narrow','zeroE')}
    check=observe(traces,FIRST,154,answers['narrow']['byRun'],4974)
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                first=FIRST,through=END,packets=[238,244],bytes=154,observed=check,**answers)


if __name__=='__main__':
    print('WAIT_RXFORKIDLERX',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
