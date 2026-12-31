"""X44 #2995. Attribute host credit around every full Motion Queue interval."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_margins as margins

actual=margins.actual
FRAME=640


def window(packets,acks):
    """Charge whole frames from first start bit until completed ACK LF."""
    if not packets or len(packets)!=len(acks):
        raise ValueError('Missing reply')
    released=used=peak=lines=0
    limits=[]
    for i,((n,start,end),(label,lf)) in enumerate(zip(packets,acks,strict=True)):
        length,rest=divmod(end-start,FRAME)
        if (n!=label or n!=15+i or rest or length<=0 or lf<=end or
                (i and (start<packets[i-1][2] or lf<=acks[i-1][1]))):
            raise ValueError('Invalid wire order',n)
        while released<i and acks[released][1]<=start:
            used-=limits[released]
            released+=1
        used+=length
        limits.append(length)
        if used>127 or i+1-released>5:
            raise ValueError('Host credit exceeded',n)
        if i>=5 and start<acks[i-5][1]+FRAME:
            raise ValueError('Early reaction to ACK',n)
        peak=max(peak,used)
        lines=max(lines,i+1-released)
    return dict(maxBytes=peak,maxFrames=lines,frames=len(packets),bytes=sum(limits))


def dispatch(ends,heads,calls):
    """Require one dispatcher visit between consecutive numbered publications."""
    if not len(ends)==len(heads)==len(calls) or not heads:
        raise ValueError('Missing dispatch or ACK')
    for i,(end,head,call) in enumerate(zip(ends,heads,calls,strict=True)):
        if not end<head<call or (i and calls[i-1]>=head):
            raise ValueError('Broken dispatch order',i+15)


def pressure(changes,starts,ends,heads,lf,calls):
    """Count traffic allowed in [queue reaches 40, first retirement)."""
    margins.queue(changes)
    full=[(t,u) for (t,_,level,_),(u,_,_,_) in zip(changes,changes[1:]) if level==40]
    if not full:
        raise ValueError('No saturation')
    sent=issued=wire=0
    blocked=[]
    for begin,free in full:
        def inside(events):
            a=margins.strictly_before(events,begin)
            b=margins.strictly_before(events,free)
            if b-a>1:
                raise ValueError('Different full-queue history',begin)
            return range(a,b)
        issued+=len(inside(heads))
        wire+=len(inside(lf))
        sent+=len(inside(starts))
        for i in inside(calls):
            # N already owns an ACK. N+5 may still be sent.
            # N+6 needs N+1, whose ACK is not issued before the slot opens.
            if (i+6>=len(starts) or i+15>270 or not
                    free<heads[i+1]<lf[i+1]<=starts[i+6]-FRAME):
                raise ValueError('No observed credit barrier',i+15)
            ready=margins.strictly_before(ends,free)-i-1
            if not 0<=ready<=5:
                raise ValueError('Unexpected completed packets',i+15)
            blocked.append((i+15,free-calls[i],heads[i+1]-free,starts[i+6]-free,ready))
    if not blocked:
        raise ValueError('No dispatch at capacity')
    return dict(intervals=len(full),maxDuration=max(u-t for t,u in full),
                published=issued,completed=wire,starts=sent,dispatches=len(blocked),
                fiveFollowing=sum(r[4]==5 for r in blocked),
                longest=max(blocked,key=lambda r:r[1]),minNextAck=min(r[2] for r in blocked),
                minNextStart=min(r[3] for r in blocked))


def notices(lines):
    expected=[f'ok {n}' for n in range(15,274)]
    if [s for s in lines if s.startswith('ok')]!=expected:
        raise ValueError('Different ACK sequence')
    extra=[s for s in lines if not s.startswith('ok')]
    if (extra!=['busy: processing','X:51.20 Y:0.00 Z:0.20 E:3.20','TargetExtr0:0']
            or lines[63:66]!=['ok 78','busy: processing','ok 79']):
        raise ValueError('Different status sequence')
    return dict(busy=extra.count('busy: processing'),wait=extra.count('wait'))


def run(root,ms):
    if not __debug__ or ms not in (275,500):
        raise ValueError('Expected 275 or 500 ms with assertions')
    data,obs=(actual.load(root/f'pause-{ms}.{ext}',pin)
              for ext,pin in zip(('json','obs'),actual.PINS[ms],strict=True))
    assert data['ms']==ms and not data['states'][-1]['loss'] and not data['states'][-1]['terminal']
    packets,acks=data['packets'],data['acknowledgements']
    credit=window(packets,acks)
    # Verify Fletcher, payload, wire ends and each UDR read. Reconstruct LF
    # completion from UDR writes, independently of the sender's ACK list.
    actual.check.print_check.wire(data,True,pause=ms*16000)
    pub,_,_=actual.replies(data,obs)
    entry=data['states'][-3]
    assert entry['commands']==7 and not entry['queued']
    lines=data['tx'][entry['tx']:].splitlines()
    status=notices(lines)
    _,starts,ends=zip(*packets)
    heads,calls=list(pub.values()),data['commands'][7:]
    dispatch(ends,heads,calls)
    full=pressure(data['depths'],starts,ends,heads,[t for _,t in acks],calls)
    return dict(**credit,**status,visits=len(calls),full=full)


if __name__=='__main__':
    root,=sys.argv[1:]
    print('SOLO_CREDIT',json.dumps(dict(build=2995,releaseProof=False,physicalAcceptance=False,
          branches={ms:run(Path(root),ms) for ms in (275,500)}),sort_keys=True))
