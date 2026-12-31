"""X44 #2995. Conditional 500 ms RX from the sole pre-N238 cut up to B34604."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkwarmarm as arm

idle,prior=arm.idle,arm.prior
cut,rank,v,prefix=idle.split,prior.rank,prior.v,prior.prefix
FIRST,END=idle.FIRST-320,31605465
TAIL=rank.rx.p.TAIL
COUNT=15*22


def entry(directory):
    at,_=cut.x.CUTS[500]
    raw=(directory/f'500-{at}').read_bytes()
    meta=json.loads((directory/'500.json').read_text())
    row=cut.boot.checked(500,meta.get(str(at),meta),raw)
    cut.tc.same(row,dict(pc=0xf162,sp=8644,reads=4974,received=4974,commands=230,irq=0,enabled=1,skip=False,
                sticky=False,fifo=0,neutral=True,pending=0,mask=517,nextA=None,lead=0,netE=780,
                txenabled=0x98,mask3=2,mask5=0,targets=cut.TARGETS[500],temperature=[190.,210.],
                ticks=0,samples=1,tool=0x2a1,high=128,unused=0,bed=dict(channel=1,target=0,request=0),
                **cut.tc.settled(8168,-5,-5)))
    if row['flags']&row['mask'] or row['flags3']&3 or row['at']>=FIRST-v.FRAME:
        raise ValueError('Pending service or late cut')
    cut.tc.timer(row)
    cut.previous(row,22,4096,row['nextB'])
    cut.previous(row,23,16384,row['nextO'])
    fixed=dict(x=8168,lastX=8168,z=251,through=idle.END)
    level=cut.plateau(500,row,raw,fixed)
    row=dict(row,firstByte=idle.FIRST,plateau=level)
    idle.state(row,raw)
    return row,raw


def guards(row):
    """Charge only the two targets present at entry, with no later renewal."""
    lease=rank.grid.lease
    p=lease.prior
    if not row['wrap']<=row['cleared']<=row['at']<END<row['wrap']+rank.grid.t.poll.T3:
        raise ValueError('Different Timer3 epoch')
    dates=[]
    for start,word in zip(p.START,row['targets'],strict=True):
        base=p.origin(start)-v.C
        target=lease.lift((row['at']-base)//p.DIV,word)
        dates.append(base+(target-4)*p.DIV)
    if min(dates)<=END+rank.grid.t.B_MAX:
        raise ValueError('Short heater authorization')
    return dates


def calendar(row):
    """Until just before the next feature tick. Both Z posts see the same cell."""
    b,o=rank.grid.calendar(row['at'],END)
    assert (b[0][1],o[0][1])==(row['nextB'],row['nextO'])
    assert row['counter']==(b[0][0]-1)%391 and not row['ticks']
    assert [i for i,f,c in b if i%125 in (0,62)]==[34500,34562]
    assert row['plateau']['compare']==34500 and row['plateau']['level']==-5
    assert all(i%391 not in (0,196) for i,f,c in b) and 34604%391==196
    assert b[-1][0]==34603 and b[-1][1]+4096==END+1
    assert max(c for _,_,c in b)==496 and max(c for _,_,c in o)==80 and len(o)<=32
    return b,o


def motion(first,lag,paths,top):
    """Exclude the first X compare, not the first activation. Include stalled heads."""
    active,blocked=paths['activate'],paths['blocked']
    if (top!=47338 or lag+max(active['head'],blocked['head'])>=2000 or
            active['afterProbe']>=128 or blocked['afterProbe']>=160):
        raise ValueError('Different initial period or unprotected compare')
    stall=lag+blocked['full']+blocked['slots']*496
    finish=lag+prefix.s.wall(active['full'],13000)
    if stall+160>=61000 or finish+128>=top:
        raise ValueError('Premature compare or clamp')
    activation=prior.funded(first,lag)
    step=activation+top+1
    if step<=END:
        raise ValueError('First edge may enter the priced interval')
    return dict(blocked=stall,activationWall=finish,earliest=activation,
                firstStep=step,margin=step-END)


def charge(curve,k,b,o):
    """One old UART, at most one B and O each, and k complete earlier reads."""
    if type(k) is not int or not 0<=k<=2 or min(b,o)<=0 or len(curve)<3+k:
        raise ValueError('Invalid rank or missing costs')
    cost=max(curve[k],curve[k+1]+max(b,o),curve[k+2]+b+o)
    read=prefix.s.TX+cost+k*v.RX+v.READ
    if read>rank.prev.rank(k):
        raise ValueError('Insufficient RX margin',k,read)
    return read


def coverage(first,clock,opening,b,o):
    """Use the tighter first-read separation until activation can intervene."""
    # When a first selection may reach activation, include all B carry-in.
    boundary=first-(rank.prev.rank(0)-v.READ)
    carry=boundary-clock['compb']
    late=max(p for _,t,p in b if t>=carry)
    heavy=max(p for _,_,p in b)
    wrap=max(p for _,_,p in o)
    before=charge(opening['first'],0,heavy,wrap)
    after=charge(clock['wide'],0,late,wrap)
    limits=[max(before,after)]+[charge(clock['wide'],k,heavy,wrap) for k in (1,2)]
    return dict(firstWide=boundary,carry=carry,lateB=late,early=before,late=after,byRun=limits)


def skipped(first):
    # The five exclusions from the nominal plan must hold for the earliest phase too.
    if len(first['before'])!=5 or max(t for _,t in first['before'])>=FIRST+21*v.FRAME:
        raise ValueError('Early publication possible at one of the skipped flags')
    return first['firstPossible']


def calculate(row,paths,extra,dates):
    fg=[n+6 for n in prior.quiet.rev.CURVE]
    timed=idle.compare(paths,496,249)
    clock=prefix.service(paths|{k:extra[k] for k in ('activate','blocked')},fg,*dates)
    opening=prefix.separate(paths,fg,clock,timed,*dates)
    first=prefix.earliest(row['nextT'],fg,clock,opening,*dates)
    firstFlag=skipped(first)
    bound=motion(firstFlag,timed['lag'],extra,extra['planner']['top'])
    rx=coverage(bound['earliest'],clock,opening,*dates)
    return dict(clock=clock,opening=opening,timing=timed,excluded=first['before'],firstFlag=firstFlag,
                motion=bound,**rx)


def schedule(ends):
    """Only UART timing. Flow control and software ring capacity are separate premises."""
    if (len(ends)!=COUNT or any(type(t) is not int for t in ends) or
            ends[0]<FIRST or ends[-1]+TAIL>END or any(b-a<v.FRAME for a,b in zip(ends,ends[1:]))):
        raise ValueError('Unexpected packet train')
    return ends[-1]+TAIL


def observe(traces,limits):
    """Independent comparison after computing the bounds."""
    data=v.host.actual.load(traces/'pause-500.json',v.host.actual.PINS[500][0])
    stop=prior.quiet.commands(238,15,data)
    ends=[t-v.C for t,b in data['received'][4974:stop]]
    through=schedule(ends)
    previous=None
    peaks=[0,0,0]
    for i,t in enumerate(ends,4974):
        arrival,read,value=data['reads'][i]
        flag,select,ret=data['rows']['25'][i]
        if (arrival!=flag or flag!=t+v.C or select<flag or read!=select+v.READ or
                ret!=select+v.RX or value!=data['received'][i][1] or data['rows']['25'][i-1][2]>select):
            raise ValueError('Different service or byte')
        if previous is None or previous<arrival:
            start,k=arrival,0
        else:
            k+=1
        if k>=3 or read-start>limits[k]:
            raise ValueError('Observed deadline breach')
        peaks[k]=max(peaks[k],read-start)
        previous=read
    return dict(through=through,byRun=peaks)


def run(root,archive,directory,traces=None):
    if not __debug__:
        raise ValueError('Assertions required')
    assert (prefix.s.TX,v.FRAME,v.READ,v.RX,TAIL)==(84,640,33,82,1919)
    row,raw=entry(directory)
    deadlines=guards(row)
    dates=calendar(row)
    graph=idle.linked(root,archive,root,raw)
    cases=prior.periods.warmup(archive,root)
    assert cases==6160
    assert prior.periods.late.samples(archive)==[[100001,32768],[67232,32768],[34463,34462]]
    extra=arm.linked(root,archive,raw)
    answer=calculate(row,graph['paths'],extra,dates)
    result=dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                cut=row['at'],first=FIRST,last=END-TAIL,through=END,packets=[238,252],bytes=COUNT,
                guards=deadlines,decisions=cases,paths=graph,checks=extra,**answer)
    if traces:
        result['observed']=observe(traces,answer['byRun'])
    return result


if __name__=='__main__':
    print('WAIT_RXFORKWARM',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
