#!/usr/bin/env python3
"""Regenerate finite coupled, heated X/E traces with measured service windows and fault injection."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import zlib

import g1_progress_stall as stall
from g1_queue_service import account, controls
from g1_combined_check import verify
from g1_ratio_matrix import BOARDS,DIGEST,SHA


HERE=Path(__file__).resolve().parent


def cases():
    standard=[('track',150,840),('track',75,840),('rx',10,440),('load',40,644),
              ('pure',30,644),('long',30,940),('control',30,940)]
    return ([(b,k,a,f,t,0) for k,f,t in standard for a in ('on','off') for b in BOARDS]+
            [('RF2000','track','on',f,840,d) for d in (0,640,4096,16000)
             for f in (75,100,125,150) if d or f not in (75,150)]+
            [('RF2000','sweep',a,f,940,0) for f in (30,32,34,36,38,40,50,60,75)
             for a in ('on','off')]+
            [('RF2000','track','on',150,840,d)
             for d in (128,512,1024,2048,8192,12000,24000,32000)]+
            [('RF2000','sweep',a,f,940,0) for f in (35,37,39,41,42,44)
             for a in ('on','off')])


def name(job):
    b,k,a,f,_,d=job
    return f'{b}.{k}.{a}.{f}'+(f'.p{d}' if d else '')+'.z'


def compare(rows):
    assert len(rows)==len(cases())==len(set(map(name,cases())))==108
    losses=[v for v in rows if v['status']=='rx-loss']
    # The loss sets are observations on these exact images. An RX
    # loss is never a successful print or a sustainable throughput.
    expected={'on': [42, 44, 60, 75], 'off': [60, 75]}
    for mode,feeds in expected.items():
        assert sorted(v['feed'] for v in losses if v['advance']==mode)==feeds
    assert all(v['board']=='RF2000' and v['kind']=='sweep' for v in losses)
    for mode in ('on','off'):
        selected=[v for v in rows if v['board']=='RF2000' and v['advance']==mode]
        original,=[v for v in selected if v['kind']=='long']
        repeat,=[v for v in selected if v['kind']=='sweep' and v['feed']==30]
        for k in ('transport','motion','shared','heater','stackBytes','maxIclear'):
            assert original[k]==repeat[k]
        for v in selected:
            if v['kind']=='sweep':
                data=v.get('transport',v.get('loss'))
                assert data['inputSha256']==original['transport']['inputSha256']
    cuts=[r for r in rows if r['status']=='progress-cut']
    assert not cuts
    for b in BOARDS:
        good=[r for r in rows if r['board']==b and r['status']=='completed']
        for variants in ({'track','long','control'},{'pure'},{'load'},{'rx'}):
            selected=[r for r in good if r['kind'] in variants]
            assert len({r['transport']['inputSha256'] for r in selected})==1
        for a in ('on','off'):
            same={r['kind']:r for r in good if r['advance']==a and r['kind'] in ('control','long')}
            for r in same.values():
                assert r['motion']['x']==3072 and r['motion']['e']['net']==384
                assert r['motion']['first']<122*16000<622*16000<r['motion']['last']
            assert same['long']['motion']['stops']==same['control']['motion']['stops']==[]
            assert same['long']['motion']['first']==same['control']['motion']['first']
            assert same['long']['shared']['rx']==[2000]*5
    return dict(testedMerge=SHA,archiveSha256=DIGEST,rows=rows,releaseProof=False,
                rejected=sum(r['rejected'] for r in rows),completed=len(rows)-len(cuts)-len(losses),
                checkedArms=sum(r.get('ledger',{}).get('internal',0) for r in rows),
                rejectedArmChanges=sum(r.get('rejectedInternal',0) for r in rows),
                observedRxLosses=len(losses),
                observedProgressFaults=len(cuts))


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archive',type=Path,required=True)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=2)
    ap.add_argument('--verify-only',action='store_true')
    args=ap.parse_args()
    archive=args.archive.resolve()
    work=args.work.resolve()
    assert args.jobs>0 and not work.is_relative_to(HERE.parents[1])
    work.mkdir(exist_ok=True,parents=True)
    out=work/'joint.json'
    out.unlink(missing_ok=True)
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==DIGEST
    with TemporaryDirectory(dir=work) as evidence:
        with ZipFile(archive) as z:
            assert len(z.namelist())==len(set(z.namelist()))
            summary=json.loads(z.read('summary.json'))
            assert summary['sha']==SHA
            if not args.verify_only:
                z.extractall(evidence)

        def run(job):
            b,k,a,f,t,d=job
            path=work/name(job)
            if not args.verify_only:
                script='g1_combined.py'
                extra=['--board',b,'--kind',k]
                if k=='sweep':
                    script='g1_combined_sweep.py'
                    extra=[]
                elif k in ('control','long'):
                    script='g1_combined_long.py'
                else:
                    extra+=['--power','--finish',str(t),'--start',str(65536+d)]
                subprocess.run([sys.executable,'-B',str(HERE/script),'--archive',str(archive),
                                '--evidence',evidence,'--out',str(path),
                                '--advance',a,'--feed',str(f)]+extra,check=True)
            result=verify(path,job,summary['targets'][b]['elf_sha256'])
            if result['status']=='completed':
                captured=json.loads(zlib.decompress(path.read_bytes()))['rows']
                results=[result]
                if 'alternateOrder' in result:
                    results.append(result['alternateOrder'])
                for detail,item in zip(captured,results,strict=True):
                    item['ledger']=account(detail,160)
                    item['rejectedInternal']=controls(detail,160)
                    centre=item['ledger']['middleWindow']
                    assert centre['steps']*16_000_000/centre['ticks']==item['motion']['middle']
                assert results[0]['ledger']==results[-1]['ledger']
            print(path.name,result['status'],flush=True)
            return result
        def inject(job):
            board,feed=job
            path=work/f'stall-{board}-{feed}.z'
            if not args.verify_only:
                subprocess.run([sys.executable,'-B',str(HERE/'g1_progress_stall.py'),
                                '--archive',str(archive),'--evidence',evidence,'--out',str(path),
                                '--board',board,'--feed',str(feed)],check=True)
            return stall.verify(path,board,feed,summary['targets'][board]['elf_sha256'])

        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            rows=list(pool.map(run,cases()))
            faults=list(pool.map(inject,[(b,f) for b in BOARDS for f in (75,150)]))
    report=compare(rows)
    extra=[r['alternateOrder'] for r in rows if 'alternateOrder' in r]
    assert len(extra)==1
    report.update(alternateOrders=len(extra),alternateRejected=sum(
        v['rejected']+v['rejectedInternal'] for v in extra))
    assert len(faults)==8 and sum(r['rejected'] for r in faults)==56
    report.update(injected=faults,forcedCuts=len(faults))
    out.write_text(json.dumps(report,indent=2)+'\n')
    print({k:v for k,v in report.items() if k not in ('rows','injected')})


if __name__=='__main__':
    main()
