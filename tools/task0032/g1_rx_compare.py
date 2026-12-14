#!/usr/bin/env python3
"""Pair all RF2000 sweep outcomes by actual feed, advance and start phase."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path

from g1_combined_matrix import SHA,DIGEST
from g1_service_pair import REFERENCE,REFERENCE_ZIP,ledger


def sweep(folder,extra,sha,digest):
    zero=ledger(folder,sha,digest)
    doc=json.loads((extra/'phase.json').read_bytes())
    assert doc['testedMerge']==sha and doc['archiveSha256']==digest and not doc['releaseProof']
    assert len(doc['rows'])==36
    results={}
    for r in [x for x in zero if x['kind']=='sweep']+doc['rows']:
        assert r['board']=='RF2000' and r['kind']=='sweep'
        key=r['advance'],r['feed'],r['offset']
        assert key not in results and r['status'] in ('completed','rx-loss')
        x=r.get('transport',r.get('loss'))
        if r['status']=='completed':
            assert x['binary']==108 and x['comments']==10000
            assert r['motion']['x']==3072 and r['motion']['e']['net']==384 and not r['motion']['stops']
            result=dict(complete=True,backlog=x['udrToCommitBacklog'],firstLoss=None)
        else:
            assert x['offered']==x['consumed']+128
            result=dict(complete=False,backlog=128,firstLoss=x['elapsed'])
        results[key]=dict(result,sha=x['inputSha256'],rejected=r['rejected']+r.get('rejectedInternal',0))
    assert len(results)==66 and len({x['sha'] for x in results.values()})==1
    return results


def paired(a,b):
    assert set(a)==set(b)
    rows=[]
    for key in sorted(a):
        left,right=a[key],b[key]
        assert left['sha']==right['sha']
        delta=None
        if not (left['complete'] or right['complete']):
            delta=right['firstLoss']-left['firstLoss']
        rows.append(dict(mode=key[0],feed=key[1],offset=key[2],before=left,after=right,
                         lossShift=delta))
    def status(x):
        return 'ok' if x['complete'] else 'loss'
    totals=Counter(status(row['before'])+' -> '+status(row['after']) for row in rows)
    # Do not let a successful average hide an individual regression.
    assert totals=={'ok -> ok':22,'loss -> ok':27,'loss -> loss':17}
    earlier=[(v['mode'],v['feed'],v['offset'],v['lossShift']) for v in rows
             if v['lossShift'] is not None and v['lossShift']<0]
    assert earlier==[('on',41,0,-99125),('on',41,640,-99129)]
    failed=[(v['mode'],v['feed'],v['offset']) for v in rows if not v['after']['complete']]
    assert [(f,o) for m,f,o in failed if m=='off']==[(44,16000),(60,0),(75,0)]
    assert [(f,o) for m,f,o in failed if m=='on']==[
        (f,o) for f in (41,42,44) for o in (0,640,4096,16000)]+[(60,0),(75,0)]
    return dict(reference=REFERENCE,candidate=SHA,totals=totals,rows=rows,releaseProof=False)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=ArgumentParser(description=__doc__)
    for key in ('reference','reference-extra','current','current-extra'):
        p.add_argument('--'+key,type=Path,required=True)
    opt=p.parse_args()
    a=sweep(opt.reference,opt.reference_extra,REFERENCE,REFERENCE_ZIP)
    b=sweep(opt.current,opt.current_extra,SHA,DIGEST)
    print(json.dumps(paired(a,b),indent=2))
