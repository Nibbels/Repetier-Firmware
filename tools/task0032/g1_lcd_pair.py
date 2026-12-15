#!/usr/bin/env python3
"""Pair LCD service cost and physical DDRAM output in the joint captures.

Use both verified joint directories. Only completed workloads have a full
foreground trace. A partially transmitted second refresh is a prefix, never
counted as a completed page. Wall and foreground times are 16 MHz cycles.
"""
import argparse
from bisect import bisect_right
import hashlib
import json
from pathlib import Path
import zlib

from g1_combined_matrix import SHA, DIGEST, name, cases
from g1_service_pair import REFERENCE, REFERENCE_ZIP, ledger
from g1_rx_cost import ServiceClock


def measure(path,job,row,commit,digest):
    raw=(path/name(job)).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==row['captureSha256']
    doc=json.loads(zlib.decompress(raw))
    assert (doc['testedMerge'],doc['archiveSha256'])==(commit,digest)
    assert len(doc['rows'])==1+int('alternateOrder' in row)
    results=[display(r,job,row,commit) for r in doc['rows']]
    assert results[0]==results[-1]
    return results[0]


def display(r,job,row,commit):
    assert r['board']==job[0]==row['board'] and r['status']==row['status']=='completed'
    fg=r['actualForeground']
    clock=ServiceClock(fg['foregroundSlices'])
    calls,=[v for k,v in fg['completedCalls'].items() if k.startswith('UIDisplay::serviceDisplay(')]
    starts=[c['start'] for c in calls]
    assert all(x['end']<=y['start'] for x,y in zip(calls,calls[1:]))
    sent=r['actualPeripherals']['actualPanelLcd']['bytes']
    per_visit=[0]*len(calls)
    width=16 if r['board']=='RF1000' else 20
    page=4*(width+1)
    assert len(sent)>=page
    gaps=[]
    for i,b in enumerate(sent):
        hi,lo=b['nibbles']
        assert hi['value']*16+lo['value']==b['value']
        assert b['start']<hi['rise']<hi['fall']<lo['rise']<lo['fall']
        assert min(hi['fall']-hi['rise'],lo['fall']-lo['rise'])>=8
        k=bisect_right(starts,b['start'])-1
        assert k>=0 and lo['fall']<=calls[k]['end']
        per_visit[k]+=1
        line,pos=divmod(i%page,width+1)
        assert b['rs']==int(pos!=0)
        if not pos:
            assert b['value']==128+(0,64,width,64+width)[line]
        if i:
            gaps.append(hi['rise']-last)
        last=lo['fall']
    assert min(gaps)>=5120
    assert max(per_visit)==1
    assert sum(per_visit)==len(sent)
    wall=[c['end']-c['start'] for c in calls]
    own=[clock.elapsed(c['end'])-clock.elapsed(c['start']) for c in calls]
    assert all(0<x<=y for x,y in zip(own,wall,strict=True))
    end=sent[page-1]['nibbles'][-1]['fall']
    until=bisect_right(starts,end)
    assert sum(per_visit[:until])==page
    thermal=[clock.elapsed(c['end'])-clock.elapsed(c['start'])
             for c in fg['completedCalls']['Extruder::manageTemperatures()']]
    controllers=[(v['index'],v['tunedSensor'],v['raw'],v['currentC'],v['targetC'])
                 for v in fg['temperatureControllers']]
    assert all(v[2]==2048 for v in controllers)
    return dict(thermal=thermal,controllers=controllers,transfers=len(sent),pages=len(sent)//page,tail=len(sent)%page,
                minimumGap=min(gaps),maximumGap=max(gaps[:page-1]),
                pageStart=sent[0]['start'],pageEnd=end,pageOwn=sum(own[:until]),
                visits=len(calls),maxBytes=max(per_visit),maxWall=max(wall),maxOwn=max(own),
                totalOwn=sum(own),totalWall=sum(wall))


def pair(old,new):
    a=ledger(old,REFERENCE,REFERENCE_ZIP)
    b=ledger(new,SHA,DIGEST)
    pairs=[]
    for job,x,y in zip(cases(),a,b,strict=True):
        if x['status']!='completed' or y['status']!='completed':
            continue
        assert x['transport']['inputSha256']==y['transport']['inputSha256']
        lhs=measure(old,job,x,REFERENCE,REFERENCE_ZIP)
        rhs=measure(new,job,y,SHA,DIGEST)
        assert lhs['controllers']==rhs['controllers']
        assert lhs['thermal'] and all(a>=b for a,b in zip(lhs['thermal'],rhs['thermal'],strict=True))
        assert lhs['maxBytes']==rhs['maxBytes']==1
        assert min(lhs['pages'],rhs['pages'])>=1
        pairs.append(dict(job=name(job),before=lhs,after=rhs))
    assert len(pairs)==104
    assert max(r['after']['pageEnd'] for r in pairs)==4172037
    delays=[r['after']['pageEnd']-r['before']['pageEnd'] for r in pairs]
    assert sum(delta>0 for delta in delays)==98 and max(delays)==243907
    return dict(reference=REFERENCE,candidate=SHA,pairs=pairs,releaseProof=False)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--current',type=Path,required=True)
    args=p.parse_args()
    print(json.dumps(pair(args.reference,args.current),indent=2))
