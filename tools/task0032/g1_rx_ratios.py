#!/usr/bin/env python3
"""Pair mixed-extrusion captures after g1_ratio_matrix verification."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
from g1_combined_matrix import BOARDS,SHA,DIGEST
from g1_service_pair import REFERENCE,REFERENCE_ZIP


def cases(path,commit,digest):
    doc=json.loads((path/'summary.json').read_bytes())
    assert (doc['testedMerge'],doc['archiveSha256'])==(commit,digest) and not doc['releaseProof']
    result={}
    for row in doc['cases']:
        board,mode,timing=key=tuple(row[k] for k in ('board','mode','timing'))
        assert key not in result
        data=path/(board+'-'+timing+'-'+mode+'.json')
        assert hashlib.sha256(data.read_bytes()).hexdigest()==row['captureSha256']
        assert row['transport']['bytes']==2304 and row['transport']['acks']==128
        assert row['verification']['maximumCount']==40
        assert row['extrusion']['net']==288
        assert row['extrusion']['finalLead']==row['extrusion']['finalPending']==0
        # Only the historical #2883 image had a second order here. Check
        # the bound independent reader as well as the matrix summary.
        checked=json.loads(data.with_suffix('.check').read_bytes())
        assert (checked['testedMerge'],checked['archiveSha256'])==(commit,digest)
        assert checked['captureSha256']==row['captureSha256']
        assert checked['consumerSha256']==row['reader']
        assert row['orders']==len(checked['executions'])==1
        execution=checked['executions'][0]
        assert execution['tie'] is None
        assert (execution['board'],execution['case'])==(board,'xe-eight-128-'+timing+'-'+mode)
        assert row['rejected']==len(set(execution['negativeControls']))==24
        for field in ('transport','verification','resources','extrusion'):
            assert row[field]==execution[field]
        result[key]=row
    assert set(result)=={(b,m,t) for b in BOARDS for m in ('on','off') for t in ('bursts','ratios')}
    return result


def compare(reference,current):
    before=cases(reference,REFERENCE,REFERENCE_ZIP)
    after=cases(current,SHA,DIGEST)
    assert set(before)==set(after)
    results=[]
    for key in sorted(before):
        x,y=before[key],after[key]
        assert x['inputSha256']==y['inputSha256']
        assert x['resources']['stops']==y['resources']['stops']
        def view(r):
            t=r['resources']
            return dict(reverse=r['extrusion']['negative'],pending=r['extrusion']['maxPending'],
                        queue=t['queueAt73'],irqShare=t['irqCycles']/t['motionCycles'],
                        ackWindow=r['transport']['ackWindowCycles'],high=r['extrusion']['minimumHigh'])
        results.append(dict(case=key,before=view(x),after=view(y)))
    return dict(reference=REFERENCE,candidate=SHA,paired=results,releaseProof=False)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=ArgumentParser(description=__doc__)
    for key in ('reference','current'):
        p.add_argument('--'+key,type=Path,required=True)
    opt=p.parse_args()
    print(json.dumps(compare(opt.reference,opt.current),indent=2))
