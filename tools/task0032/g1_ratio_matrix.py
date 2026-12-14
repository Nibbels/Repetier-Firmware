#!/usr/bin/env python3
"""Replay mixed E ratios and grouped arrivals with Canonical 2883 on POSIX Python 3.10+.

Use an unmodified evidence zip and a work directory outside the checkout.
Raw data and the compact comparison remain in that directory. The standard
XE matrix and the historical phases are separate controls.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
SHA = 'a568856091fd7784fdb15e00571e445b589553cc'
DIGEST = '86c64e725f350027effd638f84af3a3688796b9dbc0ebea7d4920fe201e525a1'
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--verify-only',action='store_true',help='recheck previous captures')
    args=parser.parse_args()
    archive, work=args.archive.resolve(), args.work.resolve()
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==DIGEST
    assert not work.is_relative_to(HERE.parents[1])
    if not args.verify_only:
        work.mkdir(parents=True,exist_ok=False)
    summary=work/'summary.json'
    summary.unlink(missing_ok=True)
    tasks=[(b,m,f) for b in BOARDS for m in ('off','on') for f in ('ratios','bursts')]

    def run(task):
        board, mode, timing=task
        suffix=timing+'-'+mode
        case='xe-eight-128-'+suffix
        raw=work/(board+'-'+suffix+'.json')
        checked=raw.with_suffix('.check')
        common=['--archive',archive,'--evidence',evidence]
        if not args.verify_only:
            subprocess.run([sys.executable,'-B',HERE/'g1_stream_linked.py',*common,
                            '--board',board,'--case',case,'--out',raw,
                            '--archive-sha256',DIGEST,'--tested-sha',SHA],check=True)
        subprocess.run([sys.executable,'-B',HERE/'g1_multistep_ring.py',*common,
                        '--report',raw,'--output',checked],check=True)
        report=json.loads(checked.read_bytes())
        assert (report['testedMerge'],report['archiveSha256'])==(SHA,DIGEST)
        assert report['releaseProof'] is False
        executions=report['executions']
        execution=executions[0]
        # The coincident UART events depend on the exact linked image.
        if (board,suffix)==('RF2000v2','ratios-on'):
            assert len(executions)==2
            for other,order in zip(executions,('complete-before-store','store-before-complete')):
                assert other['tie']==dict(cycle=9917056,completedFrameId=688,value=48,
                                         priorTxc=True,order=order)
                assert other['numerical']['timer']['logicalArmsChecked']==1024
                # Execution chronology can differ. The summary must agree.
                for field in execution.keys()-{'numerical','tie'}:
                    assert execution[field]==other[field]
        else:
            assert len(executions)==1 and execution['tie'] is None
        assert (execution['board'],execution['case'])==(board,case)
        failed=execution['negativeControls']
        assert len(failed)==len(set(failed))==24
        assert execution['numerical']['timer']['logicalArmsChecked']==1024
        v=execution['verification']
        assert v['logicalG1']==128 and v['physicalXSteps']==3*144+1024
        assert v['maximumCount']==40 and execution['extrusion']['net']==288
        return dict(board=board,mode=mode,timing=timing,elfSha256=report['image']['elfSha256'],
                    inputSha256=execution['inputFrameSha256'],captureSha256=report['captureSha256'],
                    orders=len(executions),rejected=len(failed)*len(executions),
                    verification=v,resources=execution['resources'],
                    flow=execution['flowChanges'],transport=execution['transport'],
                    extrusion=execution['extrusion'],reader=report['consumerSha256'])

    with TemporaryDirectory(dir=work) as evidence:
        with ZipFile(archive) as z:
            assert len(z.namelist())==len(set(z.namelist()))
            assert json.loads(z.read('summary.json'))['sha']==SHA
            z.extractall(evidence)
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            cases=list(pool.map(run,tasks))
    for board in BOARDS:
        rows=[r for r in cases if r['board']==board]
        # E steps/mm differ across models. Within a board every variant
        # must retain the identical binary G1 stream and linked image.
        assert len({(r['elfSha256'],r['inputSha256']) for r in rows})==1
        for mode in ('off','on'):
            steady,groups=[r for r in rows if r['mode']==mode]
            assert steady['timing']=='ratios' and groups['timing']=='bursts'
            assert steady['resources']['queueAt73']>groups['resources']['queueAt73']>0
            assert steady['resources']['stops']==groups['resources']['stops']
            for r in (steady,groups):
                assert r['flow'][-1][1]==0
                assert r['transport']['bytes']==2304
                assert r['transport']['acks']==128
    assert len({r['reader'] for r in cases})==1
    summary.write_text(json.dumps(dict(testedMerge=SHA,archiveSha256=DIGEST,
                                      cases=cases,releaseProof=False),indent=2)+'\n')
    print(summary)


if __name__=='__main__':
    main()
