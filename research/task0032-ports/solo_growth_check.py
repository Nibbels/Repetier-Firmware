"""Check the full V2 feed stream, then reconcile the observed supply update."""
from bisect import bisect_right
from pathlib import Path
import json
import sys
from solo_growth_probe import CAP
from solo_primary_check import sites, inspect, read
from solo_primary_phase import measure


def check(name,objdump,folder,zero,pause,observed):
    linked=sites(objdump,folder,name)
    ref=read(zero)
    probe=read(observed)
    hits=probe.pop('windows')
    assert probe==ref
    expected={'growth':[123983896,44,22,7,29,8522,1701,1065],
              'xygrowth':[121806209,44,22,7,29,8811,1747,1101]}
    assert hits==[expected[name]] and hits[0][0]<ref['before']
    for at,n,start,count,queued,rate,fall,limit in hits:
        assert n==bisect_right(ref['commands'],at)+7
        assert queued==start+count and 14<=queued<32
        assert fall>limit==rate//8
    print('HITS',name,hits)
    for ms,d in ((0,ref),(275,read(pause))):
        assert all(not (s['lines'] or s['queued'] or s['terminal'] or s['loss'] or s['e']) for s in d['states'])
        report=inspect(d,ms,ref,**linked)
        print('FEED',json.dumps(report),flush=True)
        phase=measure(d,ms)
        assert phase['cv']==report['cv'] and not phase['near45']
        assert not report['empty'] and report['reverse']==(18 if ms else 7)
        print('PHASE',json.dumps(phase),flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7 or sys.argv[1] not in CAP:
        raise SystemExit('Supply growth|xygrowth OBJDUMP build-dir 0-dir 275-dir observed-0-dir')
    check(sys.argv[1],*(Path(x).resolve() for x in sys.argv[2:]))
