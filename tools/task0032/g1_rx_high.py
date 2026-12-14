#!/usr/bin/env python3
"""Extra 60/75 mm/s phases. Run once with each pinned bench checkout.

Use a distinct process per archive. All six binary moves shift, but the
maintenance tick and the 20,000 comment bytes/s train keep their origin.
The zero-offset results remain in the joint matrix and its RX windows.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import zlib


IMAGES={
    '2155e96f95d84534af25153c3cd73039a177f984':'9148853604f161b6aff1a06ed261e1b0e80f0c1a0a187446576f2ad1bcbdc579',
    'a3012ab655563d7c92277cc458c73c30e3c80c88':'54da00f7698f0f23506a95504cdf0783e326df00a93cf33a93280785891382ab',
}


def run(job,*,archive,work,evidence,elf,verify_only):
    import g1_combined_matrix as matrix
    from g1_rx_window import analyze
    from g1_rx_uart import margin
    _,_,a,f,_,d=job
    path=work/matrix.name(job)
    if not verify_only:
        subprocess.run([sys.executable,'-B',matrix.HERE/'g1_combined_sweep.py',
                        '--archive',archive,'--evidence',evidence,'--out',path,
                        '--advance',a,'--feed',str(f),'--offset',str(d)],check=True)
    result=matrix.verify(path,job,elf)
    assert result['status'] in ('completed','rx-loss')
    detail,=json.loads(zlib.decompress(path.read_bytes()))['rows']
    uart=margin(detail,job,result)
    w=analyze(archive,evidence,work,job,result,elf)
    assert w['rejected']==3*(result['status']=='rx-loss')
    if result['status']=='completed':
        result['ledger']=matrix.account(detail,160)
        result['rejectedInternal']=matrix.controls(detail,160)
        assert result['ledger']['internal']==3066 and not result['motion']['stops']
    print(path.name,result['status'],w['depth'],w['consumed'],flush=True)
    return dict(result=result,uart=uart,window=w)


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=ArgumentParser(description=__doc__)
    for opt in ('bench','archive','work'):
        p.add_argument('--'+opt,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--verify-only',action='store_true')
    args=p.parse_args()
    src=(args.bench/'tools/task0032').resolve()
    sys.path.insert(0,str(src))
    from g1_combined_matrix import HERE,SHA,DIGEST
    assert HERE==src and args.jobs>0
    work=args.work.resolve()
    assert not work.is_relative_to(src.parents[1])
    assert not work.is_relative_to(Path(__file__).resolve().parents[2])
    archive=args.archive.resolve()
    assert sha256(archive.read_bytes()).hexdigest()==DIGEST==IMAGES[SHA]
    work.mkdir(exist_ok=args.verify_only,parents=True)
    out=work/'high.json'
    out.unlink(missing_ok=True)
    jobs=[('RF2000','sweep',a,f,940,d) for f in (60,75)
          for a in ('off','on') for d in (640,4096,16000)]
    with TemporaryDirectory(dir=work) as evidence:
        with ZipFile(archive) as z:
            assert len(z.namelist())==len(set(z.namelist()))
            s=json.loads(z.read('summary.json'))
            assert s['sha']==SHA and not s['failures']
            z.extractall(evidence)
        worker=partial(run,archive=archive,work=work,evidence=Path(evidence),
                       elf=s['targets']['RF2000']['elf_sha256'],verify_only=args.verify_only)
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            rows=list(pool.map(worker,jobs))
    assert len(rows)==12
    assert len({r['result'].get('loss',r['result'].get('transport'))['inputSha256']
                for r in rows})==1
    out.write_text(json.dumps(dict(testedMerge=SHA,archiveSha256=DIGEST,rows=rows,
                                   releaseProof=False),indent=2)+'\n')


if __name__=='__main__':
    main()
