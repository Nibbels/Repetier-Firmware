#!/usr/bin/env python3
"""Finite diagnostic of one vs two E owner arming requests, no timer-cycle proof."""
import hashlib,json,sys,zipfile
from itertools import product

def eligible(p, direction, advance, draining):
    return p != 0 and ((1 if p>0 else -1)==direction or not advance or abs(p)>=2 or draining)

def main(archive):
    z=zipfile.ZipFile(archive)
    root='RF2000/build/sketch/'
    src=z.read(root+'ExtrusionOutput.h').decode();hal=z.read(root+'HAL.cpp').decode()
    assert 'return !advanceEnabled_ || pending >= 2 || pending <= -2 || draining_;' in src
    assert 'if (!(mask & _BV(EXTRUDER_OCIE)))\n            startTimer(pending, mask);' in src
    assert 'const int8_t direction = pending > 0 ? 1 : -1;\n    if (direction_ != direction && !canChangeDirection(pending))\n        return;' in hal
    result=dict(testedMerge=json.loads(z.read('summary.json'))['sha'], sourceHashes={k:hashlib.sha256(z.read(root+k)).hexdigest() for k in ('ExtrusionOutput.h','HAL.cpp','StepExecutor.cpp','ExtrusionCompensation.h')},scope='Only arming eligibility and net signed count under healthy stable closed transaction. No clock phase, pulse deadline or reachability claim.',allAdmittedCases=0,healthyCases=0,healthyDisabledCases=0,healthyDifferences=0,outsideInvariantDifferences=0,counterexamples=[],releaseProof=False)
    # p is the full signed16 pending domain. In Advance mode test whether
    # there exists a valid lead 0..16383 whose q=p-lead satisfies the
    # admitted signed q range AND the reservation for both base pulses.
    # The existence filter is exact: intersection of the lead intervals.
    for p in range(-32768,32768):
        for d in (-1,1):
            loq,hiq=(-32765,16384) if d<0 else (-32767,16382)
            advance_admitted=max(0,p-hiq)<=min(16383,p-loq)
            for advance in (False,True):
                if not (advance_admitted if advance else p==0):continue
                p1,p2=p+d,p+2*d
                assert -32768<=p1<=32767 and -32768<=p2<=32767
                for direction,draining,armed in product((-1,0,1),(False,True),(False,True)):
                    old=armed or eligible(p1,direction,advance,draining) or eligible(p2,direction,advance,draining)
                    new=armed or eligible(p2,direction,advance,draining)
                    healthy=armed or not eligible(p,direction,advance,draining)
                    result['allAdmittedCases']+=1
                    result['healthyCases']+=healthy
                    result['healthyDisabledCases']+=healthy and not armed
                    if old!=new:
                        if healthy:result['healthyDifferences']+=1
                        else:
                            result['outsideInvariantDifferences']+=1
                            if len(result['counterexamples'])<8:result['counterexamples'].append(dict(p=p,d=d,direction=direction,advance=advance,draining=draining,armed=armed,p1=p1,p2=p2,old=old,new=new))
    assert result['healthyDifferences']==0
    assert result['outsideInvariantDifferences']>0
    return result
if __name__=='__main__':
    print(json.dumps(main(sys.argv[1]),indent=2))
