"""Cross-check the additional E stores against independently pinned X44 runs."""
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch
from solo_feed_debt_check import trace, controls, endpoint
from solo_rate_check import EXTRA, group, bind, read


def reversal(d,log,result):
    # The longest later wait is a positive booking in N238, with E still
    # pointing backwards. Time the second booking and the DIR and STEP pins.
    age,t,rise,sign,_,kind=result['longestSubsequent']
    assert (age,t,rise,sign,kind)==(59988,148677087,148737075,1,'step')
    x=[at for at,a,s,r,p,n in d['pulses'] if at>d['commands'][7] and a==0 and r]
    assert x[8168]<t<rise<x[8199]
    writes=[(a-t,k,v,i) for a,p,k,v,_,i in log['writes'] if t<=a<=t+62552 and 0xa35<=k<=0xa38 and k%2]
    assert writes==[(0,0xa35,1,17),(56841,0xa35,2,17),(59992,0xa35,1,21),(62552,0xa35,0,21)]
    assert next(bits for a,bits,_ in reversed(d['controls']) if a<t)&0x50==0
    pins=[(a-t,bits&0x50) for a,bits,_ in d['controls'] if t<=a<=t+62552]
    assert pins==[(57232,64),(59988,80),(60019,64),(62548,80)]
    assert not any(t<=s<t+56841 for _,s,_ in d['rows']['21'])
    return dict(waitSecond=56841,secondToDirection=391,directionToRise=2756)


def check(booking,root,logs,feed,*other):
    endpoint.terms(booking)
    timing=json.loads(booking.read_bytes())['timing']
    with patch.dict(group.HEX,{key:v[0] for key,v in EXTRA.items()}):
        name=group.identify(root)
    assert name in EXTRA and len(other)==(2 if name in ('cruise','triple') else 0)
    bind(name,[feed]+list(other))
    board=root/group.joint_auto.BOARD
    entry,=re.findall(r'^([0-9a-f]+) 00000040 [tT] ExtrusionOutput::drain\(\).*$',(board/'symbols.txt').read_text(),re.M)
    pc=int(entry,16)+32
    assert re.search(rf'^\s*{pc-4:x}:\s+80 93 43 0a\s+sts\s+0x0A43, r24', (board/'disassembly.txt').read_text(),re.M)
    for ms in (0,275):
        d=read(logs,'pause275' if ms else 'wet')
        prev=read(feed,'pause275' if ms else ('wet' if other else 'feed'))
        log=d.pop('eLog')
        prev.pop('rateTrace')
        assert d==prev and d['ms']==ms
        result=trace(d,log,pc,timing)
        result['controls']=controls(d,log,pc,timing)
        if name=='pairlead' and ms==275:
            result['reversal']=reversal(d,log,result)
        print(name,ms,json.dumps(result),flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (5,7):
        raise SystemExit('Supply booking report, local build, E recordings, suite-or-feed-dir [ramp-dir long-dir]')
    check(*(Path(x).resolve() for x in sys.argv[1:]))
