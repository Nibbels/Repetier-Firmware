"""Locate local timing changes on the 64 sides and 15 rises after an RX fault or delay."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_focus_check as audit,solo_focus_cpu as cpu,solo_host_sections as turns


def layers(d,corners):
    """Settle each completed layer before comparing signed E with the next one."""
    rows=d['retired']
    idx={r[0]:i for i,r in enumerate(rows)}
    # After the first 15 rises. At the end use N230 M114 after M400.
    ends=[rows[idx[c[0]]+1] for c in corners[3:-1:4]]
    assert all(r[6:8]==[0,0] for r in ends)
    ends.append([d['commands'][-3],0,0,0,0,d['finalE']])
    rises=[(t,k) for t,k,high,_ in d['extruder'] if high]
    assert all(t<ends[-1][0] and k in (-1,1) for t,k in rises)
    total=0
    prev=0
    counts=[]
    lag=[]
    for corner,row in zip(corners[3::4],ends,strict=True):
        end=row[0]
        assert prev<corner[0]<end and corner[6:8]==[-1,0]
        pulses=[k for t,k in rises if prev<=t<end]
        counts.append([pulses.count(1),pulses.count(-1)])
        total+=sum(pulses)
        assert total==row[5]==sum(t<end for t,*_ in d['book'])
        (delay,sign),=[(t-corner[0],k) for t,k in rises if corner[0]<=t<end]
        assert sign==-1
        lag.append(delay)
        prev=end
    return counts,max(lag)


def compare(root):
    results={}
    for name in ('steady','pause','aligned','fault'):
        raw=(root/name).read_bytes()
        assert sha256(raw).hexdigest()==cpu.PINS[name]
        d=json.loads(raw)
        assert d['focus']==name
        stats=audit.check(d)
        start=d['states'][4]['at']
        job=dict(d,pulses=[p for p in d['pulses'] if p[0]>start],checkpoints=d['checkpoints'][:-1])
        sections=turns.sections(job)
        corners=turns.layers.xyz.check(dict(job,case='mesh'))
        counts,lag=layers(d,corners)
        if name=='steady':
            base=sections
            normal=counts
            results[name]=dict(layerCounts=normal,settled=lag)
            continue
        diff=[t-r for t,r in zip(sections,base,strict=True)]
        result=dict(total=sum(diff),earliest=min(diff),longestExtra=max(diff),
                    section=1+diff.index(max(diff)))
        extra=[[i,a-c,b-dn] for i,((a,b),(c,dn)) in enumerate(zip(counts,normal,strict=True),1)
               if (a,b)!=(c,dn)]
        result.update(extraByLayer=extra,settled=lag)
        if name=='fault':
            assert not extra
            lo,hi=d['packets'][76][2],d['retry'][-1]
            assert [r[1] for r in d['retired'] if lo<=r[0]<=hi]==[39]*5
            assert max(diff)==1715 and min(diff)==-3874
        else:
            assert extra==[[4,4,4]]
            stop=stats['emptyAt']
            # Section 16 is the first side after the third Z rise.
            assert corners[11][0]<stop<d['packets'][43][1]<corners[12][0]
            assert result['section']==16
            result['otherMax']=max(diff[:15]+diff[16:])
            assert result['otherMax']<=8555
        results[name]=result
    return results


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=2:
        raise SystemExit('Supply the trace directory with assertions enabled')
    print(json.dumps(compare(Path(sys.argv[1])),sort_keys=True))
