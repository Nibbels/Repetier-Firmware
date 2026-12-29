"""X44. Carry the five-packet host bound across consecutive X lines."""
from hashlib import sha256
from pathlib import Path
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_creditflow as flow, wait_preheat as plan

FRAME,SPAN,GAP = flow.FRAME,flow.SPAN,flow.GAP
FIRST,LAST = flow.FIRST,flow.STOP-5
PIN = 'cfd1cdc14f89a8db6f8949293bef3dc095d25734355e34f0bfb460e230c3cf8e'


def digest(data):
    return sha256((json.dumps(data,sort_keys=True)+'\n').encode()).hexdigest()


def strict(start,size):
    """Bytes completed strictly before the edge, including a possible partial packet."""
    if type(start) is not int or type(size) is not int or size<=0:
        raise ValueError('Bad packet boundary')
    return min(size,max(0,(start-1)//FRAME))


def step(n,edges,extra,previous,*,spacing=GAP):
    """Previous is the lower bound on last X minus the previous packet end."""
    if (any(type(i) is not int for i in (n,edges,extra,previous))
            or not FIRST<=n<=LAST or edges<2 or extra<0
            or type(spacing) is not int or not 666<=spacing<=GAP):
        raise ValueError('Expected consecutive V2 credits and integer bounds')
    # An arbitrary first backlog. Thereafter LF(n-1) has already left the
    # ring. Count only bytes through LF(n), even if later replies are queued.
    depth = 63 if n==FIRST else len(flow.ACK[n])+extra
    window = flow.drain.windows(depth)-1
    if window>=edges:
        raise ValueError('Cannot carry LF to the next line')
    packet = n+5
    gap = 666 if n==FIRST else spacing
    def before(k):
        # For N15 the first five inputs are contiguous. N15 was received
        # before the first X. No positive time is charged at a handoff.
        tail = previous+(k-1)*gap
        credit = (k-window)*gap-SPAN-3*FRAME
        return min(tail,credit)
    start = before(edges)
    size = len(flow.PACKETS[packet])
    # Negative margins still propagate as upper bounds for the old wire tail.
    end = start-flow.CLOCK[packet]
    def by(count):
        return next((k for k in range(window+1,edges+1) if before(k)>count*FRAME),None)
    return dict(line=n,edges=edges,packet=packet,depth=depth,window=window,
                handoff=previous,start=start,end=end,bytes=strict(start,size),
                fiveBy=by(5),allBy=by(size))


def chain(extra):
    sizes = flow.geometry()
    previous = -sum(flow.CLOCK[n] for n in range(FIRST+1,FIRST+5))
    rows = []
    for n in range(FIRST,LAST+1):
        row = step(n,sizes[n],extra,previous)
        rows.append(row)
        previous = row['end']
    return rows


def summary(rows):
    return dict(lines=len(rows),hash=digest(rows),minimumBytes=min(r['bytes'] for r in rows),
                minimumStart=min(r['start'] for r in rows),minimumEnd=min(r['end'] for r in rows),
                whole=sum(r['end']>0 for r in rows),first=rows[:3],tail=rows[-3:])


def profiles():
    assert (FIRST,LAST,FRAME,SPAN,GAP)==(15,268,640,22,1570)
    assert flow.drain.separation(666,SPAN)['separated']
    assert plan.BUSY==b'busy: processing\r\n' and len(plan.BUSY)==18
    base,ten,eleven,busy = (chain(k) for k in (0,10,11,18))
    assert base[0]['end']==862666 and base[0]['allBy']==107
    weak = step(16,31,18,base[0]['end'],spacing=1072)
    assert weak['bytes']==5 and weak['start']-5*FRAME==218
    assert step(16,31,18,base[0]['end'],spacing=1029)['bytes']==5
    assert step(16,31,18,base[0]['end'],spacing=1028)['bytes']==4
    assert base[1]['allBy']==19 and base[1]['fiveBy']==12
    assert busy[1]['fiveBy']==30 and busy[1]['bytes']==9 and busy[2]['bytes']==6
    assert busy[1]['start']-5*FRAME==2708 and busy[1]['allBy'] is None
    assert min(r['end'] for r in base)==16948
    assert min(r['end'] for r in ten)==1248 and min(r['end'] for r in eleven)==-322
    assert min(r['bytes'] for r in busy)==4 and min(r['start'] for r in busy)==2768
    assert all(r['packet']==r['line']+5 for r in busy)
    return {str(k):summary(rows) for k,rows in ((0,base),(10,ten),(11,eleven),(18,busy))}


def check(root,observer,*paths):
    if not __debug__ or len(paths)!=4:
        raise ValueError('Use active assertions and four images')
    result = flow.check(root,observer,*paths)
    assert digest(result)==PIN
    files = flow.job.sense.sources(Path(root).resolve())
    flow.job.mesh.ordered(files,'StepExecutor.cpp','uint32_t StepExecutor::finishQueuedSegment(',
        'if ((move.flags & (FLAG_REPEAT|FLAG_REPEAT_DONE))==FLAG_REPEAT &&',
        '!move.stepsRemaining && !move.isNoMove()', 'move.flags |= FLAG_REPEAT_DONE;',
        'move.stepsRemaining=move.delta[move.primaryAxis];','initializeQueuedPath(move);',
        'if (queuedExitEnergy && queuedRate && move.stepsRemaining==0)',
        'finishMove(move,true);','PrintLine::queue.activateFront();','initializeQueuedPath(*next);')
    return dict(builds=result['builds'],source=result['source'],creditflow=PIN,
                profiles=profiles(),conditional=True,wireOnly=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
