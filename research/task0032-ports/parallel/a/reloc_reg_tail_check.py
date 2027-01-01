"""Audit the seven real suffixes after the watchdog-call boundary.
Inputs: original phase A/N dirs, tail A/N dirs. Original complete
paired phase data must already have been validated by phase_check.
"""
from pathlib import Path
from hashlib import sha256
import json
import sys
import reloc_reg_phase_check as phase

PIN='5bda5673d8d16c710ed460f31601da00d127a23429779f29618fe9da30c316d8'


def run(pa,pn,ta,tn):
    h=sha256();future=[];count=0
    for s in range(phase.R0,phase.R0+640):
        a=(pa/str(s)).read_bytes();n=(pn/str(s)).read_bytes()
        assert a==n
        h.update(a)
        d=json.loads(a)
        if d['pending']:future.append((s,a,d))
    assert h.hexdigest()==PIN and [s-phase.R0 for s,_,_ in future]==list(range(404,411))
    result=[];h=sha256()
    for s,a,d in future:
        assert (ta/str(s)).read_bytes()==(tn/str(s)).read_bytes()==a
        x=(ta/(str(s)+'.tail')).read_bytes();y=(tn/(str(s)+'.tail')).read_bytes()
        assert x==y
        h.update(x)
        row=json.loads(x)
        assert row['start']==s and row['watch']==d['stop']['t'] and row['releaseProof'] is False
        reads=row['reads'];r=row['rows'];stop=row['stop']
        assert [[p,v] for p,t,v in reads]==d['pending']+row['incoming']
        assert len(reads)==len(r)<=2 and len(reads)>0
        # These 7 partial groups are newly continued. The complete
        # 1280-horizon graph price in the main sweep remains unchanged.
        start=r[0][0]
        assert all(f==x and u+33==y and v-u==82 for (f,u,v),(x,y,z) in zip(r,reads,strict=True))
        assert start<row['watch']<=r[0][1] and r[-1][-1]==stop['t']<start+1280
        assert not stop['fifo'] and not stop['irq'] and not stop['loss']
        assert stop['rx']==d['stop']['rx']+bytes(v for _,_,v in reads).hex()
        assert row['incoming']==[] # before next scheduled byte end
        # Timer1 RETI at the former cut is followed by the CALL
        # before the next interrupt selection. Check the actual I-bit
        # and instruction boundary, not just the predicted delay.
        assert d['rows']['17'][-1][-1]==row['watch']
        old=d['stop']
        assert old['ctrl']==0x98 and old['timsk0']==5
        assert (old['timer']-row['watch'],old['b']-row['watch'],
                old['o']-row['watch'])==(3198,2991,11119)
        assert row['watchI'] is True and row['watchSkip'] is False
        assert r[0][1]==row['watch']+5 and stop['pc']==0x2c794
        count+=len(reads)
        result.append((s-phase.R0,reads[0][1]-start,stop['t']-start,stop['t']-row['watch']))
    assert count==7
    print('paired tails',len(result),'new reads',count,'sha256',h.hexdigest())
    for row in result:print(*row)
    print('max UDR age',max(r[1] for r in result),'max RETI age',max(r[2] for r in result))
    print('releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=5:raise SystemExit(__doc__)
    run(*map(Path,sys.argv[1:]))
