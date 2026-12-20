"""Classify every reverse rise on the all75 V1 trace at 280 steps/mm.

Require a real negative change in Advance ahead of each reverse run,
and a negative physical balance at every reverse rising edge. Separate
end settlement from changes during extrusion. No motor response model.
"""
from bisect import bisect_right
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import g1_stream_linked as stream


def inspect(row):
    assert row['inputFrameSha256']=='5099457754f6dcf076016d4302b2875794c3ed37436b1a0df6ba0bcb56ecbff7'
    x=[p for p in row['actualPlanner']['physicalXYZEdges'] if p['axis']=='X' and p['value']]
    xs=[p['cycle'] for p in x]
    assert xs==sorted(set(xs)) and x[-1]['generation']==270
    assert sum(r['generation']>15 for r in x)==2428
    e=row['extrusion']
    # The rate script independently validates the full signed balance.
    assert e['nominalSteps']==e['signedPhysicalSteps']==280 and e['finalLead']==e['finalPending']==0
    pub=e['publications']
    pulses=e['pulses']
    assert all(a['cycle']<b['cycle'] for a,b in zip(pub,pub[1:]))
    assert all(a['cycle']<a['fall']<b['cycle'] for a,b in zip(pulses,pulses[1:]))
    assert all(p['fall']-p['cycle']>=31 for p in pulses)
    prior=pos=base=lead=physical=0
    drop=None
    reverse=[]
    for i,p in enumerate(pulses):
        t=p['cycle']
        while pos<len(pub) and pub[pos]['cycle']<t:
            ev=pub[pos]
            pos+=1
            if ev['kind']=='base':
                assert ev['delta']==1
                base+=1
            else:
                assert ev['kind']=='lead'
                lead+=ev['delta']
                assert lead>=0
                if ev['delta']<0:
                    drop=(ev['cycle'],ev['delta'])
        assert pos==len(pub) or pub[pos]['cycle']>t
        debt=base+lead-physical
        assert p['sign'] in (-1,1) and p['sign']*debt>0
        if p['sign']<0:
            assert i and drop and (prior<0 or drop[0]>pulses[i-1]['cycle'])
            j=bisect_right(xs,t)-1
            assert j>=0 and xs[j]<t
            before=t-pulses[i-1]['cycle']
            after=pulses[i+1]['cycle']-t if i+1<len(pulses) else None
            # 16 MHz, configured 25 mm/s and 280 steps/mm. This is
            # only the observed spacing in these traces.
            assert before*25*280>=16000000 and (not after or after*25*280>=16000000)
            reverse.append(dict(line=x[j]['generation'],x=j,afterX=t>xs[-1],time=t,
                prior=before,next=after,new=prior>0,pending=debt,lead=lead,
                delta=drop[1],sinceDrop=t-drop[0]))
        prior=p['sign']
        physical+=prior
    assert pos==len(pub) and base==physical==280 and lead==0
    return dict(board=row['board'],sha=os.environ['TARGET_SHA'],reverse=reverse,
        signs=sha256(bytes(p['sign']&255 for p in pulses)).hexdigest(),releaseProof=False)


if __name__=='__main__':
    if not __debug__ or sys.argv[-1]!='all75' or sys.argv[-2] not in ('RF1000','RF2000','RF2000-X44'):
        raise SystemExit('require 280 steps/mm all75 and assertions')
    original=stream.trial
    checked=[]
    def measure(*args,**kwargs):
        row=original(*args,**kwargs)
        checked.append(inspect(row))
        return row
    with patch.object(stream,'trial',measure):
        runpy.run_path(str(Path(__file__).with_name('task0032-v1-rate.py')),run_name='__main__')
    assert checked
    for result in checked:
        print('DIRECTIONS',json.dumps(result,sort_keys=True,separators=(',',':')))
