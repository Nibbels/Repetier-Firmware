"""One-sided offline N20 bound on captured local group traces.

Supply any number of dry.json, wet.json, split.json files after checking
the parent traces. Assume continuously enabled B and OVF with priority
over RX, no polling of UDR or RXC and the observed UART timings.
"""
from bisect import bisect_left,bisect_right
import json
from pathlib import Path
import sys
from unittest.mock import patch
from solo_ramp_check import printed,solo_first,packets


def inspect(d):
    rows=d['rows']
    with patch.object(solo_first,'packets',packets):
        old=solo_first.wire(d,d['case'])
    printed.base.clocks(d)
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r]
    assert len(x)==3048 and d['commands'][9]<x[0]<x[-1]<d['commands'][10]
    end=0
    sent=[]
    for _,s,e in rows['26']:
        assert e-s in (61,74,78,84)
        if e-s!=61:
            end=max(s+42,end)+640
            sent.append(end)
    assert len(sent)==len(d['tx'])
    for n,ack in d['acknowledgements']:
        line=f'ok {n}\r\n'
        assert d['tx'].count(line)==1 and ack==sent[d['tx'].index(line)+len(line)-1]
    assert [n for n,t in d['acknowledgements'] if t+1280<=x[0]]==[15,16,17]
    assert d['reads'][-1][0]+640<x[0] and d['reads'][-1][1]<x[0]
    assert all(t<x[0] or t>x[-1] for t in sent)
    assert all(e<=x[0] or s>=x[-1] for v in ('25','26') for _,s,e in rows[v])
    assert all(e-s==82 for _,s,e in rows['25'])
    # B and OVF retain priority from the flag to RETI. A can be
    # re-enabled on an old target, so only count it from selection.
    # Include RETI itself: the interrupted context must resume first.
    slots=[]
    selected=[]
    for v in ('21','22','23'):
        for due,s,*_,e in rows[v]:
            if x[0]<e and s<x[-1]:
                assert x[0]<s<e<=x[-1]
                slots.append((max(x[0],s if v=='21' else due),e))
                selected.append(s)
    selected.sort()
    merged=[]
    for a,b in sorted(slots):
        if merged and a<=merged[-1][1]+1:
            merged[-1]=(merged[-1][0],max(merged[-1][1],b))
        else:
            merged.append((a,b))
    # If t is in [a,b], the first selection is at b+1 or later.
    # Next RX selection cannot precede a full 82-clock RX and one
    # resumed instruction. The follow-up result is a floor, not a replay.
    age,at=max((b-a+34,a) for a,b in merged)
    overlaps=sum(max(0,b-a+34-590) for a,b in merged)
    calls=[s for _,s,e in rows['17']]
    grouped=opened=flags=both=0
    bflags=[due for due,*_ in rows['22']]
    for a,b in zip(x,x[1:]):
        if bisect_right(calls,a)!=bisect_right(calls,b):
            continue
        grouped+=1
        inside=bisect_right(selected,a)<bisect_left(selected,b)
        pending=bisect_right(bflags,a)<bisect_left(bflags,b)
        opened+=inside
        flags+=pending
        both+=inside and pending
    return dict(originalRX=old,firstAtLeast=age,at=at,secondAtLeast=max(33,age+83-640),
                overlapsAtLeast=overlaps,grouped=grouped,timer0Inside=opened,
                bFlagInside=flags,both=both)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2:
        raise SystemExit(__doc__)
    for name in sys.argv[1:]:
        d=json.loads(Path(name).read_bytes())
        assert Path(name).stem==d['case']
        print(name,json.dumps(inspect(d)),flush=True)
