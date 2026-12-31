"""Locate local timing changes on the 64 sides and 15 rises after an RX fault or delay."""
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import solo_focus_check as audit,solo_focus_cpu as cpu,solo_host_sections as turns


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
        if name=='steady':
            base=sections
            continue
        diff=[t-r for t,r in zip(sections,base,strict=True)]
        result=dict(total=sum(diff),earliest=min(diff),longestExtra=max(diff),
                    section=1+diff.index(max(diff)))
        if name=='fault':
            lo,hi=d['packets'][76][2],d['retry'][-1]
            assert [r[1] for r in d['retired'] if lo<=r[0]<=hi]==[39]*5
            assert max(diff)==1715 and min(diff)==-3874
        else:
            corners=turns.layers.xyz.check(dict(job,case='mesh'))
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
