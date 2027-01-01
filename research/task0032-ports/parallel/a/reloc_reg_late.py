"""Regulator entries from N59 dispatch in C's paired traces.
Same inputs as reloc_reg_head.py; no claim about unrecorded suffixes.
"""
from bisect import bisect_right
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import reloc_reg_head as head
import reloc_reg_queue as reg


def entries(d):
    result=[]
    dispatch=d['commands'][59-8]
    for r in d['samples']:
        t=r['t']
        if r['event']!='regulator' or t<dispatch:continue
        assert r['pc']==reg.R and not r['irq'] and not r['loss']
        count=bisect_right(d['retired'],[t+1])
        assert count in (43,45) and r['motion']>0
        # The static graph has no new TX publication before watchdog.
        assert r['ctrl']==0x98 and not r['tx'] and r['udrEnd']<t
        h=[s for s in d['samples'] if s['event']=='heater' and t<s['t']<t+100000]
        assert len(h)<=2 and all(s['pc']==0x2bcb0 for s in h)
        complete=len(h)==2
        stop=h[-1]['t'] if complete else d['stop']
        assert t<stop<t+100000
        # Actual recorded intervals: distinguish an unobserved heater
        # from a missing heater; do not extend the trace to its RETI.
        assert not any(t<b[0]<=stop for b in d['txSelections'])
        assert not any(t<b[1]<=stop for b in d['reads'])
        assert not any(t<b[0]<=stop for b in d['book'])
        assert not any(t<b[0]<=stop for b in d['extruder'])
        p,lead=struct.unpack_from('<hh',bytes.fromhex(r['e']))
        assert p==0
        assert all(s['ctrl']==0x98 and not s['tx'] and not s['loss'] for s in h)
        assert all(struct.unpack_from('<hh',bytes.fromhex(s['e']))==(p,lead) for s in h)
        if count==43:
            assert r['xyz'][:2]==[5054,194] and r['xyz'][2]<715 and lead==0
            assert r['timsk0']==5 and complete and all(s['motion']==r['motion'] for s in h)
            assert all(s['xyz'][:2]==r['xyz'][:2] for s in h)
            assert not any(t<b[0]<=stop and b[1]==0 for b in d['pulses'])
            mode='Z'
        else:
            assert r['xyz'][2]==717 and 0<lead<=6
            assert all(s['xyz'][2]==717 for s in h)
            mode='X'
        rows=d['rows']
        a=[b for b in rows['21'] if t<b[1]<=stop]
        assert len(a)<=1 and (bool(a)==(r['timsk0']==7))
        result.append((t,mode,len(h),stop-t,lead,len(a)))
    return result


def run(dump,oa,on,fa,fn,a,n,audit):
    head.archive_pair(dump,(oa,on),(fa,fn))
    raw=audit.read_bytes()
    assert sha256(raw).hexdigest()==head.AUDIT
    checks={r['start']:r for r in map(json.loads,raw.splitlines())}
    keys={int(f.name) for f in a.iterdir() if f.name.isdigit()}
    assert keys=={int(f.name) for f in n.iterdir() if f.name.isdigit()}==checks.keys()
    digest=sha256();allrows=[]
    for s in sorted(keys):
        data=(a/str(s)).read_bytes()
        assert data==(n/str(s)).read_bytes() and sha256(data).hexdigest()==checks[s]['sha256']
        digest.update(data)
        d=json.loads(data)
        assert d['done'] and d['releaseProof'] is False
        for row in entries(d):
            allrows.append((s,*row))
        if s==145966040:
            idx=next(i for i,v in enumerate(d['samples']) if v['t']==146479138 and v['event']=='regulator')
            for update in (dict(ctrl=0xb8),dict(timsk0=5),dict(e='0100'+d['samples'][idx]['e'][4:])):
                q=deepcopy(d);q['samples'][idx].update(update)
                try:entries(q)
                except AssertionError:pass
                else:raise AssertionError(('accepted mutation',update))
    assert digest.hexdigest()==head.TRACE
    assert len(allrows)==13
    print('later entries',len(allrows),'classes',Counter((row[2],row[3]) for row in allrows))
    print('actual COMPA selections',sum(row[-1] for row in allrows),'negative controls 3')
    for r in allrows:print(*r)
    print('releaseProof=False')

if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=9:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
