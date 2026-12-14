#!/usr/bin/env python3
"""Move the six G1s relative to fixed maintenance and the comment train.

The main 108-case set supplies zero delay. This supplement covers three
additional start phases around the old and new losses, including the
nonmonotone result at 50 mm/s. Use the
matching pinned reference or candidate checkout, with assertions enabled.
"""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import zlib

from g1_combined_matrix import SHA, DIGEST, HERE, name, verify, account, controls


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--jobs',type=int,default=2)
    p.add_argument('--verify-only',action='store_true')
    args=p.parse_args()
    archive=args.archive.resolve()
    out=args.work.resolve()
    assert not out.is_relative_to(HERE.parents[1]) and args.jobs>0
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==DIGEST
    out.mkdir(exist_ok=True,parents=True)
    report=out/'phase.json'
    report.unlink(missing_ok=True)
    jobs=[('RF2000','sweep',mode,feed,940,d) for d in (640,4096,16000)
          for mode,feeds in (('on',(37,38,40,41,42,44,50)),('off',(39,40,42,44,50)))
          for feed in feeds]
    with TemporaryDirectory(dir=out) as evidence:
        with ZipFile(archive) as z:
            assert len(z.namelist())==len(set(z.namelist()))
            summary=json.loads(z.read('summary.json'))
            assert summary['sha']==SHA and not summary['failures']
            if not args.verify_only:
                z.extractall(evidence)
        def run(job):
            b,k,a,f,t,d=job
            path=out/name(job)
            if not args.verify_only:
                subprocess.run([sys.executable,'-B',HERE/'g1_combined_sweep.py',
                                '--archive',archive,'--evidence',evidence,'--out',path,
                                '--advance',a,'--feed',str(f),'--offset',str(d)],check=True)
            result=verify(path,job,summary['targets'][b]['elf_sha256'])
            assert result['status'] in ('completed','rx-loss')
            if result['status']=='completed':
                r=json.loads(zlib.decompress(path.read_bytes()))['rows'][0]
                result['ledger']=account(r,160)
                result['rejectedInternal']=controls(r,160)
                assert result['ledger']['internal']==3066
            print(path.name,result['status'],flush=True)
            return result
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            rows=list(pool.map(run,jobs))
    assert len(rows)==len(set(map(name,jobs)))==36
    assert len({r.get('transport',r.get('loss'))['inputSha256'] for r in rows})==1
    report.write_text(json.dumps(dict(testedMerge=SHA,archiveSha256=DIGEST,
                                      rows=rows,releaseProof=False),indent=2)+'\n')


if __name__=='__main__':
    main()
