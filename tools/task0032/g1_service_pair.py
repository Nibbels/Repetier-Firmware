#!/usr/bin/env python3
"""Pair verified service captures by workload, never by successful status alone."""
from argparse import ArgumentParser
from collections import Counter
import hashlib
import json
from pathlib import Path
import zlib

from g1_combined_matrix import BOARDS, DIGEST, SHA, cases, name

REFERENCE = 'a3012ab655563d7c92277cc458c73c30e3c80c88'
REFERENCE_ZIP = '54da00f7698f0f23506a95504cdf0783e326df00a93cf33a93280785891382ab'


def ledger(path, commit, digest):
    doc=json.loads((path/'joint.json').read_bytes())
    assert doc['testedMerge']==commit and doc['archiveSha256']==digest
    assert len(doc['rows'])==108 and not doc['releaseProof']
    assert doc['forcedCuts']==8 and len(doc['injected'])==8
    for b in BOARDS:
        assert {r['feed'] for r in doc['injected'] if r['board']==b}=={75,150}
    return doc['rows']


def profile(work, job, record, commit, digest):
    b,k,a,f,_,offset=job
    assert [record[key] for key in ('board','kind','advance','feed','offset')]==[b,k,a,f,offset]
    raw=(work/name(job)).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==record['captureSha256']
    doc=json.loads(zlib.decompress(raw))
    assert doc['testedMerge']==commit and doc['archiveSha256']==digest
    assert len(doc['rows'])==1+int('alternateOrder' in record)
    r=doc['rows'][0]
    for other in doc['rows'][1:]:
        assert other['actualPlanner']['activations']==r['actualPlanner']['activations']
        assert other['newGenerationEnergyBoundaries']==r['newGenerationEnergyBoundaries']
        from g1_queue_service import scales
        assert list(scales(r))==list(scales(other))
    assert r['status']==record['status']
    assert (doc['board'],doc['kind'],doc['advance'])==(b,k,a)
    assert doc['work']['start']==65536+offset and doc['work']['feed']==f
    if r['status']!='completed':
        return doc['work'],None
    p=r['actualPlanner']
    plans=[tuple(line[x] for x in ('generation','deltaSigned','primaryAxis','maximumRate',
                                    'acceleration','startRate','endRate','leadGain'))
           for line in p['activations'][3:]]
    samples=[(s['consumedGeneration'],s['consumedPeriod'],s['before']['clock']['ticks'],
              s['before']['queuedRate'],s['before']['queuedExitEnergy'])
             for s in r['newGenerationEnergyBoundaries']['records'] if s['consumedSlots']]
    assert len(samples)==sum(line['remaining'] for line in p['activations'][3:])
    # The pressure value becomes visible between Timer1 executions.
    # Record which committed scale was visible on each fresh arm.
    from g1_queue_service import scales
    scale=0
    updates=iter(scales(r))
    next_update=next(updates,None)
    by_slot=[]
    for step in r['newGenerationEnergyBoundaries']['records']:
        if step['after']['generation'] is None:
            continue
        if step['after']['profile']['remaining']==0:
            # E drain can retain an exhausted owner for another IRQ.
            assert not step['timerCommit']['periodPublications']
            continue
        if not step['consumedSlots'] and step['before']['generation']==step['after']['generation']:
            assert not step['timerCommit']['periodPublications']
            continue
        while next_update and next_update[0]<=step['start']:
            _,scale=next_update
            next_update=next(updates,None)
        assert not next_update or step['end']<=next_update[0]
        by_slot.append((step['after']['generation'],step['after']['stepIntervalTicks'],scale))
    assert [(g,p) for g,p,_ in by_slot]==[v[:2] for v in samples]
    return doc['work'],(plans,samples,[s for _,_,s in by_slot])


def compare(old,new):
    a=ledger(old,REFERENCE,REFERENCE_ZIP)
    b=ledger(new,SHA,DIGEST)
    assert len(cases())==len(a)==len(b)
    outcomes=Counter()
    changed=[]
    lead_changes={}
    count=slots=equal=unchanged=periods=0
    for job,x,y in zip(cases(),a,b):
        work,p=profile(old,job,x,REFERENCE,REFERENCE_ZIP)
        again,q=profile(new,job,y,SHA,DIGEST)
        assert work==again,job
        outcomes[x['status']+' -> '+y['status']]+=1
        if not p or not q:
            continue
        assert x['transport']['inputSha256']==y['transport']['inputSha256']
        left,right=x['motion'],y['motion']
        assert (left['x'],left['y'],left['e']['net'])==(right['x'],right['y'],right['e']['net'])
        assert left['stops']==right['stops']
        for field in ('negative','maxPending','minimumHigh','finalLead','finalPending'):
            assert left['e'][field]==right['e'][field]
        if left['e']['maxLead']!=right['e']['maxLead']:
            lead_changes[name(job)]=(left['e']['maxLead'],right['e']['maxLead'])
        assert len(p[1])==len(q[1])
        # Only the planned rates may move with the arrival of short lines.
        # Geometry, generation, primary axis, acceleration and planned lead stay fixed.
        assert len(p[0])==len(q[0])
        for before,after in zip(p[0],q[0]):
            assert before[:3]+before[4:5]+before[7:]==after[:3]+after[4:5]+after[7:],job
        count+=1
        slots+=len(p[1])
        equal+=sum(i==j for i,j in zip(p[1],q[1]))
        periods+=sum(i[1]==j[1] for i,j in zip(p[1],q[1]))
        assert all(i[0]==j[0] for i,j in zip(p[1],q[1]))
        if p[:2]==q[:2]:
            unchanged+=1
        else:
            assert p[0]!=q[0] or p[2]!=q[2],name(job)
            changed.append(dict(name=name(job),plan=p[0]!=q[0],slots=p[1]!=q[1],
                                scale=p[2]!=q[2],
                                differentPeriods=sum(i[1]!=j[1] for i,j in zip(p[1],q[1]))))
    # Observations on the two pinned images. Losses stay visible, including
    # any shift to an earlier loss within the same nominal workload.
    # This peak is transient. Equal final lead and pulse counts alone
    # cannot detect an extra step in the middle of a short-command load.
    assert lead_changes=={'RF1000.load.on.40.z':(10,11),'RF2000.load.on.40.z':(10,11)}
    assert outcomes=={'completed -> completed':104,
                      'rx-loss -> completed':1,'rx-loss -> rx-loss':3}
    assert slots==263904 and count==104 and unchanged+len(changed)==count
    assert (unchanged,equal,periods)==(54,236904,236954)
    assert Counter((r['name'].split('.')[1],r['plan'],r['scale']) for r in changed)=={
        ('load',True,False):8,('long',False,True):8,('control',False,True):8,
        ('sweep',False,True):26}
    return dict(pairedWorkloads=len(a),observed=dict(outcomes),completedPairs=count,
                peakLeadChanges=lead_changes,
                samePlanAndEnergy=unchanged,changes=changed,steps=slots,sameSteps=equal,samePeriods=periods,
                releaseProof=False)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('--reference',type=Path,required=True)
    ap.add_argument('--current',type=Path,required=True)
    args=ap.parse_args()
    print(json.dumps(compare(args.reference,args.current),indent=2))
