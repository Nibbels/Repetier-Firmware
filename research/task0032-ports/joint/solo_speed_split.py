"""X44 #3000 / #1436. Split excess travel time by compare, entry and action."""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_group_long_check as long_run

PIN='1f4444f41828cddbf0c1b59d5fd3e0e9fb08e1d6283e1f770cf89f7d6497de0d'
PERIOD=1072    # reference at F5880, see solo_limits and solo_group_long


def classify(d):
    stats=long_run.inspect(d)
    core=stats['core']
    edges=[p[0] for p in d['pulses'] if p[0]>d['commands'][7] and p[1]==0 and p[3]]
    x=edges[1000:-1000]
    rows=d['rows']['17']
    selected=[r[1] for r in rows]
    first=bisect_right(selected,x[0])-1
    calls=rows[first:first+len(x)]
    assert len(x)==len(calls)==core['calls']==10191 and stats['group']==1
    assert all(f<=s<=t<e for (f,s,e),t in zip(calls,x))
    assert x[-1]-x[0]==core['time']==18303268
    # Half-open, from one rising edge to the next. The split is by time
    # relative to the nominal period, not by CPU owner for the entire call.
    to_flag=delay=entry=0
    for prior,t,(f,s,e) in zip(x[:-1],x[1:],calls[1:],strict=True):
        assert prior+PERIOD<=f<=s<=t
        to_flag+=f-prior-PERIOD
        delay+=s-f
        entry+=t-s
    children=Counter()
    for v,events in d['rows'].items():
        if v=='17':
            continue
        for _,s,*_,e in events:
            j=bisect_right(selected,s)-1-first
            if 0<j<len(x) and s<x[j]:
                assert calls[j][1]<=s<e<=x[j]
                children[v]+=e-s
    own=entry-sum(children.values())
    target=PERIOD*(len(x)-1)
    assert (to_flag,delay,entry,own)==(400480,182546,6796562,6110968)
    assert core['time']==target+to_flag+delay+entry
    assert core['time']==core['own']+core['free']+sum(core['services'].values())
    assert core['own']-target==1703582 and not core['services'].get(25,0)
    return dict(observed=stats,reference=target,extraToFlag=to_flag,selection=delay,
                beforeEdgeOwn=own,beforeEdgeNested=children)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('Supply the Arduino and native 80 mm traces with assertions enabled')
    a,b=(Path(p).read_bytes() for p in sys.argv[1:])
    assert a==b and sha256(a).hexdigest()==PIN
    print(json.dumps(classify(json.loads(a)),sort_keys=True))
