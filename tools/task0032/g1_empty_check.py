#!/usr/bin/env python3
"""Check raw publications, warm-up, retirement, signed pin counts and reuse.

Requires all eight empty-ring captures. Use the same Canonical 2880 archive
as for the reference matrix. No warm-ring rate proof is imported here.
"""
import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from g1_ratio_matrix import BOARDS,DIGEST,SHA
from g1_eight_step import RATIO_E

RESUME=1070*16000


def verify(r,advance):
    assert r['received']==2304
    first,draft,depth,line=r['first']
    assert r['retired72']<1060*16000<RESUME<first
    assert RESUME<r['ack73']
    assert r['slot']==4 and draft==(r['slot']+4)%40 and depth==0 and line==73
    assert r['start']==[[2008,1000,1000]]*2 and r['end']==[[2456,1000,1000]]*2
    waiting=deque()
    pubs=[]
    retired=[]
    t=first
    for event in r['events']:
        a=event['snap']
        assert t<event['cycle']
        t=event['cycle']
        if event['irq'] is None:
            assert a['slot']==(r['slot']+len(pubs))%40
            waiting.append(a['slot'])
            pubs.append(event)
        else:
            assert waiting and event['irq']==17 and a['slot']==waiting.popleft()
            retired.append(event)
        assert len(waiting)==event['count']<=40
    assert not waiting and (r['slot']+len(pubs))%40==r['endSlot']
    assert len(pubs)==len(retired)==len(r['select']) and len(pubs)>4
    assert [pub['line'] for pub in pubs[:5]]==[73]*5
    assert [pub['snap']['slot'] for pub in pubs[:5]]==[4,5,6,7,8]
    assert not r['events'][-1]['count'] and all(s['count'] for s in r['events'][:-1])
    edges=r['edges']
    assert len(edges)==56*8*2
    assert all(a[0]<b[0] for a,b in zip(edges,edges[1:]))
    assert len(r['e'])>=192 and all(a[0]<b[0] for a,b in zip(r['e'],r['e'][1:]))
    assert all(s in (-1,1) for _,s in r['e']) and sum(s for _,s in r['e'])==sum(RATIO_E[72:])==112
    if not advance:
        assert len(r['e'])==192
    assert r['e'][0][0]>edges[0][0]
    assert edges[0][0]>retired[3]['cycle']
    offset=0
    prev=first
    g=73
    base=int(pubs[0]['snap']['address'],16)-65*r['slot']
    for i,(pub,selection,ret) in enumerate(zip(pubs,r['select'],retired,strict=True)):
        start,a=selection
        end=ret['cycle']
        assert prev<start<end and pub['cycle']<start
        prev=end
        slot=(r['slot']+i)%40
        addr=base+slot*65
        for snap in (pub['snap'],a,ret['snap']):
            assert snap['slot']==slot and int(snap['address'],16)==addr and snap['task']==0
            if i<4:
                # A warm-up has no geometry. Old data in untouched bytes is
                # immaterial only when the marker and all edge checks agree.
                assert snap['flags']==1 and snap['joinFlags']==7 and snap['direction']==0
                assert snap['primaryAxis']==3-i
            else:
                assert not snap['flags']&1 and snap['primaryAxis']==0
        if i<4:
            continue
        assert pub['line']==g
        n=2 if a['flags']&32 else 1
        assert a['remaining']==8 and pub['snap']['remaining']==8
        for j in range(n):
            assert 73<=g+j<=128
            for snap in (pub['snap'],a):
                assert snap['deltaSigned']==[8,0,0,RATIO_E[g+j-1]]
        for k in range(16*n):
            cycle,level,owner=edges[offset+k]
            assert start<cycle<end and level==1-k%2 and owner==addr
        offset+=16*n
        g+=n
    assert offset==len(edges) and g==129
    return dict(waitCycles=RESUME-r['retired72'],toFirstStep=edges[0][0]-RESUME,
                warmCycles=r['select'][4][0]-r['select'][0][0],physicalMoves=len(pubs)-4,
                steps=offset//2,forward=sum(s>0 for _,s in r['e']),reverse=sum(s<0 for _,s in r['e']))


def controls(r,advance):
    checks=0
    def reject(obj,key,value):
        nonlocal checks
        old=obj[key]
        assert old!=value
        obj[key]=value
        try:
            verify(r,advance)
        except (AssertionError,IndexError):
            checks+=1
        else:
            raise RuntimeError('invalid restart accepted')
        finally:
            obj[key]=old
    reject(r['first'],1,4)
    reject(r['select'][0][1],'primaryAxis',0)
    reject(r['events'][0]['snap'],'flags',0)
    reject(r['edges'][0],0,r['select'][0][0]+2)
    reject(r['edges'][-1],2,0)
    reject(r['e'][0],1,-r['e'][0][1])
    reject(r['end'][1],0,2455)
    reject(r['events'][3],'count',0)
    assert checks==8
    return checks


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--work',type=Path,required=True)
    args=parser.parse_args()
    out=args.work/'restart-summary.json'
    out.unlink(missing_ok=True)
    assert hashlib.sha256(args.archive.read_bytes()).hexdigest()==DIGEST
    with ZipFile(args.archive) as z:
        summary=json.loads(z.read('summary.json'))
        assert summary['sha']==SHA
    source=hashlib.sha256(Path(__file__).with_name('g1_empty_restart.py').read_bytes()).hexdigest()
    results=[]
    for board in BOARDS:
        for mode in ('off','on'):
            raw=(args.work/(board+'-'+mode+'.json')).read_bytes()
            doc=json.loads(raw)
            assert (doc['board'],doc['advance'])==(board,mode)
            assert not doc['releaseProof'] and doc['testedMerge']==SHA and doc['archiveSha256']==DIGEST
            assert doc['captureSource']==source and doc['elf']==summary['targets'][board]['elf_sha256']
            assert len(doc['rows']) in (1,2)
            for i,r in enumerate(doc['rows']):
                result=verify(r,mode=='on')
                rejected=controls(r,mode=='on')
                assert verify(r,mode=='on')==result
                results.append(dict(result,board=board,mode=mode,order=i,rejected=rejected,
                                    digest=hashlib.sha256(raw).hexdigest()))
                print(board,mode,i,result,flush=True)
    out.write_text(json.dumps(dict(testedMerge=SHA,releaseProof=False,rows=results),indent=2)+'\n')


if __name__=='__main__':
    main()
