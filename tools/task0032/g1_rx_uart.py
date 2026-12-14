#!/usr/bin/env python3
"""Measure UDR read completion to the second *actual* following frame.

A 20 kB/s train has groups of four bytes. Subtracting the worst latency
from twice the minimum character duration would conflate different events.
No extrapolation across the final two frames of each trace.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
from pathlib import Path
import zlib
from g1_combined_matrix import SHA,DIGEST,name
from g1_service_pair import REFERENCE,REFERENCE_ZIP


def one(args):
    folder,meta,r=args
    job=tuple(r[k] for k in ('board','kind','advance','feed'))+(0,r['offset'])
    data=(folder/name(job)).read_bytes()
    assert hashlib.sha256(data).hexdigest()==r['captureSha256']
    raw=json.loads(zlib.decompress(data))
    assert (raw['testedMerge'],raw['archiveSha256'])==meta
    assert len(raw['rows'])==1+int('alternateOrder' in r)
    measurements=[margin(x,job,r) for x in raw['rows']]
    worst=min(measurements,key=lambda x:x['gap'])
    return dict(worst,orderGaps=[v['gap'] for v in measurements])


def margin(x,job,r):
    assert x['status']==r['status']
    if r['status']=='completed':
        reads=x['actualRx']['byteReads']
        assert len(reads)==r['transport']['binary']+r['transport']['comments']
    else:
        assert r['status']=='rx-loss' and not x['loss']['drops']
        reads=x['loss']['reads']
        assert len(reads)==108+r['loss']['offered']
    for i,v in enumerate(reads):
        assert v['id']==i and not v['status']
        assert v['complete']<=v['readAccess']<v['readComplete']
        if i:
            assert v['complete']-reads[i-1]['complete']>=640
    gap,idx=min((b['complete']-a['readComplete'],i)
                for i,(a,b) in enumerate(zip(reads,reads[2:])))
    assert gap>0
    return dict(job=name(job),board=r['board'],status=r['status'],index=idx,
                gap=gap,read=reads[idx]['readComplete'],third=reads[idx+2]['complete'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=ArgumentParser(description=__doc__)
    for key in ('reference','reference-extra','current','current-extra'):
        p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=2)
    a=p.parse_args()
    outputs={}
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:
        for folder,file,meta in ((a.reference,'joint',(REFERENCE,REFERENCE_ZIP)),
                                 (a.reference_extra,'phase',(REFERENCE,REFERENCE_ZIP)),
                                 (a.current,'joint',(SHA,DIGEST)),
                                 (a.current_extra,'phase',(SHA,DIGEST))):
            doc=json.loads((folder/(file+'.json')).read_bytes())
            assert (doc['testedMerge'],doc['archiveSha256'])==meta
            assert not doc['releaseProof'] and len(doc['rows'])==(108 if file=='joint' else 36)
            results=list(pool.map(one,[(folder,meta,r) for r in doc['rows']]))
            assert len({r['job'] for r in results})==len(results)
            outputs[meta[0]+'.'+file]=results
    print(json.dumps(dict(results=outputs,releaseProof=False),indent=2))
