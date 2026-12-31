"""X44 #2995. Bind the 124 later RX starts, keeping pending Timer0 flags."""
from bisect import bisect_left, bisect_right
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxforkfg as f

C=f.tc.p.C
actual=f.quiet.tick.host.actual
PINS={
    'FORKFG':'98141bc17f85c3d8e34e7e1e2d40e875f0b8eddd30e6c57a9a7a556b37962626',
    'FORKGRID':f.PINS['FORKGRID'],
    'FORKX':f.PINS['FORKX'],
}
TAIL=1919


def wire(trace):
    end=f.quiet.commands(238,33,trace)
    suffix=bytes(b for _,b in trace['received'][end:])
    if end!=5700 or len(suffix)!=34:
        raise ValueError('Missing end commands')
    f.quiet.d.suffix([None]*256+[suffix[:10],suffix[10:20],suffix[20:]])


def choose(rows,previous,first,offset):
    """Last sampled foreground before the new RX flag, never inside Timer1."""
    t=max(t for t,r in rows.items() if not r['irq'] and t<first)
    row=rows[t]
    if (not previous<t<first or t!=row['at'] or not row['enabled'] or row['skip']
            or row['fifo'] or row['reads']!=offset or row['received']!=offset
            or row['sticky'] or t>=row['nextT']):
        raise ValueError('Missing empty RX or Timer1 input')
    return row


def timer0(row):
    """Retain old A/B/O requests. Do not shift them to the next period."""
    t=row['at']
    if (row['mask'] not in (0x205,0x207) or row['flags']&~7
            or bool(row['mask']&2)!=(row['nextA'] is not None)
            or row['nextB']-row['last22'][0]!=4096 or row['nextO']-row['last23'][0]!=16384):
        raise ValueError('Different Timer0 source')
    active=[]
    for k,bit in zip('ABO',(2,4,1),strict=True):
        flag=row['next'+k]
        if flag is None:
            continue
        if bool(row['flags']&bit)!=(flag<=t):
            raise ValueError('Missing or spurious Timer0 flag')
        if flag<=t:
            active.append([k,flag])
    return active


def prices(head,row,end,history,clock):
    k=f.state(head)
    t=row['at']
    if not head['at']<=t<end<f.DATE(k+392):
        raise ValueError('Unknown foreground epoch')
    posts=[i for i in range(k+1,k+392) if i%391 in (0,196) and f.DATE(i)<=end]
    if (row['samples']!=head['samples'] or row['temperature']!=head['temperature']
            or row['targets']!=head['targets'] or row['high']!=128 or row['unused']
            or row['tool']!=head['tool'] or row['bed']!=head['bed'] or row['drive'][-2:]!='00'):
        raise ValueError('Foreground profile changed')
    curve='narrow'
    later=None
    if posts:
        if len(posts)!=1 or posts[0]%391 or t<f.DATE(posts[0]) or row['ticks']!=257:
            raise ValueError('Unexpected post')
        after=next(r for at,r in history.items() if at>end and not r['irq'])
        if after['ticks']==257:
            later=f.pending(head,posts[0],end,after)
        else:
            curve='bedOff'
    elif row['ticks']:
        raise ValueError('Stale tick')
    if head['flags3']&1:
        # The quiet graph has no path to either SNAP call or SYNC.
        # TOV3 was acknowledged by the B32768 publication before entry.
        if (posts or head['flags3']&2 or head['mask3']!=2 or head['mask5']
                or not head['wrap']==row['wrap']==24074778
                or not head['at']<f.DATE(32768)<row['cleared']<=f.DATE(32768)+f.grid.t.B_MAX<t):
            raise ValueError('Missing TOV3 handoff')
        limits=f.gates(row,t,end,clock)
    else:
        limits=f.gates(head,t,end,clock)
    return dict(curve=curve,dispatcher=head['at'],posts=posts,later=later,guards=limits)


def project(trace,motion):
    """Independent queue accounting, pulse sums, upcoming and completed vectors."""
    index,q=motion['head'] or 236,motion['depth']
    at=motion['at']
    states=[(at,index,q)]
    for stamp,a,b,pc in trace['depths']:
        if stamp-C>at:
            q=f.cut.x.shift(q,a,b,pc)
            index+=int(b<a)
            states.append((stamp-C,index,q))
    times=[t for t,_,_ in states]
    xs=[t-C for t,axis,sign,up,*_ in trace['pulses'] if t>C and axis==0 and sign and up]
    extruder=[(t-C,s) for t,s,up,_ in trace['extruder'] if up]
    timers={v:[[t-C for t in r] for r in trace['rows'][str(v)]] for v in (17,21,22,23)}
    selected={v:[s for _,s,*_ in rs] for v,rs in timers.items()}
    def check(row,first,end,frame):
        t=row['at']
        pos=bisect_right(times,t)
        _,n,depth=states[pos-1]
        low=min([depth]+[d for _,_,d in states[pos:bisect_right(times,end)]])
        assert low>0 and n==row['n']
        assert row['queue'][1:]==[(n+5)%40,(n+5+depth)%40,depth]
        step=1402+bisect_right(xs,t)
        assert row['xyz'][0]+1372==step and row['netE']==sum(s for a,s in extruder if a<=t)
        _,m,size=states[bisect_right(times,first-640)-1]
        assert frame[1:4]==[m,size,1402+bisect_right(xs,first-640)]
        for v,key in ((17,'nextT'),(21,'nextA'),(22,'nextB'),(23,'nextO')):
            j=bisect_left(selected[v],t)
            prev=row['compa'][-1] if v==21 else row['last'+str(v)]
            assert timers[v][j-1][:3]==prev and timers[v][j-1][-1]<t
            if row[key] is not None:
                assert timers[v][j][0]==row[key]
        return dict(step=step,minimum=low,active0=timer0(row))
    return check


def branch(directory,traces,ms,prior,clock,motion):
    history=f.boot.read(directory,ms,f.HISTORY[ms])
    trace=actual.load(traces/f'pause-{ms}.json',actual.PINS[ms][0])
    wire(trace)
    check=project(trace,motion)
    heads=[r for r in history.values() if r['pc']==f.boot.HEAD and not r['irq'] and not r['ticks']]
    first=clock['windows'][0]
    assert first[1]==prior['lastPacket'] and first[3]+TAIL==prior['through']
    assert len(trace['commands'])==266 and trace['commands'][263]-C>f.grid.ENDS[ms]
    offset=4974+motion['bytes']
    end=prior['through']
    cuts={}
    for n,z,first,last,*_ in clock['windows'][1:]:
        assert n==z and n==prior['lastPacket']+len(cuts)+1
        row=choose(history,end,first,offset)
        t=row['at']
        assert trace['reads'][offset-1][1]-C<t<first==trace['received'][offset][0]-C
        assert trace['commands'][row['commands']-1]-C<t<=trace['commands'][row['commands']]-C
        raw=(directory/f'{ms}-{t}').read_bytes()
        f.cut.retire(row,raw)
        end=last+TAIL
        head=max((r for r in heads if r['at']<=t),key=lambda r:r['at'])
        frame=motion['frames'][n-238]
        assert frame[0]==n
        costs=prices(head,row,end,history,clock)
        context=check(row,first,end,frame)
        cuts[n]=row|costs|context|dict(packet=n,firstByte=first,through=end)
        offset+=(last-first)//640+1
    assert offset==5734 and end==f.grid.ENDS[ms]
    return dict(cuts=cuts,curves=dict(Counter(r['curve'] for r in cuts.values())),
                pending0=[n for n,r in cuts.items() if r['active0']])


def run(directory,traces,*inputs):
    if not __debug__ or len(inputs)!=len(PINS):
        raise ValueError('Expected FORKFG, FORKGRID and FORKX with assertions enabled')
    prices,clocks,graph=f.cut.rank.prior.load(PINS,inputs)
    branches={}
    for ms in f.HEADS:
        key=str(ms)
        branches[ms]=branch(directory,traces,ms,prices['branches'][key],
                            clocks['branches'][key],graph['branches'][key])
    assert sum(len(b['cuts']) for b in branches.values())==124
    assert prices['arbitraryExtra']==6 and not any(r['releaseProof'] for r in (prices,clocks,graph))
    return dict(build=2995,conditional=True,releaseProof=False,physicalAcceptance=False,
                rxProof=False,branches=branches,arbitraryExtra=6,
                narrow=prices['narrow'],bedOff=prices['bedOff'])


if __name__=='__main__':
    print('WAIT_RXFORKFGSPAN',json.dumps(run(*(Path(f).resolve() for f in sys.argv[1:])),sort_keys=True))
