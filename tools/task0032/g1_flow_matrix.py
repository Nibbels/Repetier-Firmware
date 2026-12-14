#!/usr/bin/env python3
"""Replay full-depth Digit Flow with Canonical 2883 on POSIX Python 3.10+.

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
    tasks=[(b,m,f) for b in BOARDS for m in ('off','on') for f in (10,5)]

    def run(task):
        board, mode, feed=task
        suffix=('flow5-' if feed==5 else 'flow-')+mode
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
        execution,=report['executions']
        assert (execution['board'],execution['case'])==(board,case)
        failed=execution['negativeControls']
        assert len(failed)==len(set(failed))==45
        assert execution['numerical']['timer']['logicalArmsChecked']==1024
        v=execution['verification']
        assert v['logicalG1']==128 and v['physicalXSteps']==3*144+1024
        assert v['maximumCount']==40 and v['flow']['e']['net']==512
        return dict(board=board,mode=mode,feed=feed,elfSha256=report['image']['elfSha256'],
                    inputSha256=execution['inputFrameSha256'],captureSha256=report['captureSha256'],
                    rejected=len(failed),verification=v)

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
            fast,slow=[r['verification']['flow'] for r in rows if r['mode']==mode]
            for f in (fast,slow):
                assert f['first'] and f['second'] and len(f['stops'])==2
                assert f['changes'][-1][1]==0
            # Single lines (half 0) are outside the repeat comparison.
            for f, halves in ((fast,{2}),(slow,{1,2})):
                assert {m['half'] for m in f['marks'] if m['depth']==40 and m['half']}==halves
    summary.write_text(json.dumps(dict(testedMerge=SHA,archiveSha256=DIGEST,
                                      cases=cases,releaseProof=False),indent=2)+'\n')
    print(summary)


if __name__=='__main__':
    main()
