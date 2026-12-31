"""X44 #2995. Compare complete sides and layer changes at the same physical turns."""
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_host_check as host,solo_layers as layers


def sections(data):
    rows=data['retired']
    corners=layers.xyz.check(dict(data,case='mesh'))
    duration=layers.elapsed(rows,corners)
    origin=next(r for r in rows if r[3]==layers.xyz.xy(127))
    by_time={r[0]:i for i,r in enumerate(rows)}
    # The next retirement after every fourth corner is a checked Z rise.
    marks=[origin]
    for i,corner in enumerate(corners,1):
        marks.append(corner)
        if i%4==0 and i<64:
            marks.append(rows[by_time[corner[0]]+1])
    intervals=[b[0]-a[0] for a,b in zip(marks,marks[1:])]
    if (len(intervals)!=79 or min(intervals)<=0 or sum(intervals)!=duration['clocks'] or
            sum(intervals[4::5])!=duration['riseClocks']):
        raise ValueError('Different layer timing')
    return intervals


def late_turn(data):
    # N36..38 approach corner 7 along -X. The next packet N39 would turn to -Y.
    # No more publications can originate with the host during its pause.
    path=list(layers.job.path(3317))
    if path[21:25]!=[('X',3421,19),('X',3369,20),('X',3317,21),('Y',209,22)]:
        raise ValueError('Different design at N39')
    n,start,end=data['packets'][24]
    before=[r for r in data['retired'] if data['gap']<=r[0]<start]
    second,last=before[-2:]
    turn=layers.xyz.check(data)[6]
    dispatch=data['checkpoints'][7+24]
    if (n!=39 or second[1:4]!=[2,5213,381] or last[1:4]!=[1,5134,381]
            or turn[1:4]!=[3,5054,381] or not last[0]<start<end<dispatch[1]<turn[0]
            or dispatch[0]!=32 or dispatch[3]!=381 or not 5054<dispatch[2]<5134):
        raise ValueError('Different late N39 history')
    return dict(firstBitAfterTwo=start-second[0],lastBitAfterTwo=end-second[0],
                firstBitAfterOne=start-last[0],remainingAtTurn=turn[1])


def compare(root,server):
    results={}
    for name in ('mesh','mesh-pause','mesh-drain','mesh-z','mesh-overlap',*host.frames.MODES):
        v1=name in host.frames.MODES
        data=json.loads(((server if v1 else root)/name).read_bytes())
        if data['case']!=name:
            raise ValueError('Mislabeled trial')
        (host.check if v1 else layers.check)(data)
        intervals=sections(data)
        if name=='mesh':
            base=intervals
            continue
        diff=[t-r for t,r in zip(intervals,base,strict=True)]
        results[name]=dict(total=sum(diff),shortestDelta=min(diff),longestExtra=max(diff),
                           section=1+diff.index(max(diff)))
        if name=='mesh-drain':
            results[name].update(late_turn(data),approach=diff[7],departure=diff[8])
        if name=='resend':
            done=data['retry'][-1]
            first=next(t for t,_,rise,_ in data['extruder'] if rise)
            if not done<first:
                raise ValueError('Retry outside approach')
            results[name]['retryBeforeE']=first-done
    return results


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Assertions required')
    print('SOLO_HOST_SECTIONS',json.dumps(compare(*map(Path,sys.argv[1:])),sort_keys=True))
