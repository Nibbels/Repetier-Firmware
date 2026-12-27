"""Audit the 80 mm comparison. Supply one wet.json for each successful image."""
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path
import sys
from unittest.mock import patch
from solo_group_check import account, Clock, printed, solo_first
from solo_group_long import packets
from solo_group_stop_check import deadline


def timeline(d,start,end):
    clock=Clock(d['rows'])
    spans=[(max(s,start),min(e,end)) for due,s,e in clock.calls if s<end and start<e]
    gross=sum(e-s for s,e in spans)
    services=Counter()
    nested=0
    for s,e,v in clock.extra:
        if s<end and start<e:
            assert start<=s<e<=end
            services[v]+=e-s
            if clock.calls[bisect_right(clock.begin,s)-1][-1]>s:
                nested+=e-s
    own=gross-nested
    free=end-start-own-sum(services.values())
    assert min(free,nested,own)>=0
    return dict(time=end-start,free=free,own=own,services=services,
                calls=len(spans),maxCallInside=max(e-s for s,e in spans))


def renew(d,first,last):
    def measure(epoch,rows):
        # Actual write-to-write separation is not the time left on the
        # counter. Respect the shared prescaler phase and modulo wrap.
        pairs=[(l,r) for l,r in zip(rows,rows[1:]) if l[0]<last and r[0]>first]
        assert pairs[0][0][0]<first and pairs[-1][1]==rows[-1] and rows[-1][0]<last
        margins=[deadline(epoch,l)-5*256-r[0] for l,r in pairs]
        tail=deadline(epoch,rows[-1])-5*256-last
        assert min(margins)>0 and tail>0
        return dict(n=len(pairs),maxGap=max(r[0]-l[0] for l,r in pairs),minToGuard=min(margins),tailToGuard=tail)
    assert all(v==2 for t,v in d['leaseMask'] if first<=t<=last)
    assert [v for t,v in d['leaseMask'] if t<first][-1]==2
    return dict(t5=measure(d['timer5'],d['renewals']),t3=measure(d['timer3'],d['grants']))


def inspect(d):
    assert d['case']=='wet' and 'failed' not in d and not d['adcLost'] and d['adc13']==107
    assert not d['progressEvents'] and not d['progressFlags']&2 and not d['lease']
    assert all(not v for t,p,a,v,owner in d['marks'] if a in (0x809,0x8bf))
    assert len(d['packets'])==len(d['acknowledgements'])==5
    with patch.object(solo_first,'packets',packets):
        rx=solo_first.wire(d,'wet')
    overflow=printed.base.clocks(d)
    et,net,width=printed.motor(d)
    assert width==31
    cmd=d['commands']
    assert len(cmd)==12 and all(a<b for a,b in zip(cmd,cmd[1:]))
    assert d['checkpoints'][7][2:]==[1432,0,256,0,0]
    assert d['checkpoints'][-2][2:]==[13623,0,255,896,1812]
    assert all(not (s['lines'] or s['queued'] or s['terminal'] or s['loss'] or s['e']) for s in d['states'])
    assert d['states'][-1]['z']==[255,256,0,-1,-1] and d['states'][-1]['active']==1
    edges=[p for p in d['pulses'] if p[0]>cmd[7]]
    assert all(cmd[9]<p[0]<cmd[10] and p[-1]==10 for p in edges)
    high={}
    last={}
    x=[]
    count=Counter()
    for t,a,s,r,p,n in edges:
        assert (a not in high)==r
        if a in last:
            assert t-last[a]>=31
        if r:
            high[a]=s
            count[a,s]+=1
            if a==0:
                x.append(t)
        else:
            assert high.pop(a)==s
        last[a]=t
    assert not high and count=={(0,True):12191,(2,False):9,(2,True):8}
    clock=Clock(d['rows'])
    where=Counter(clock.irq(t) for t in x)
    assert max(where.values())<=2
    ledger=account(d,x,clock,896)
    # Fixed central window. No inference about the exact acceleration
    # boundary, and no reuse of the short route's period proof.
    a,b=x[1000],x[-1001]
    core=timeline(d,a,b)
    core.update(speed=round(16000000*10190/152.38/(b-a),3))
    return dict(core=core,full=x[-1]-x[0],rx=rx,ovf=overflow,ledger=ledger,
                group=max(where.values()),minStep=min(r-l for l,r in zip(x,x[1:])),
                settled=cmd[10]-max(et[-1],edges[-1][0]),**renew(d,x[0],x[-1]))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2:
        raise SystemExit(__doc__)
    for name in sys.argv[1:]:
        print(name,json.dumps(inspect(json.loads(Path(name).read_bytes()))),flush=True)
