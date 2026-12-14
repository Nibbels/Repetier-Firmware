#!/usr/bin/env python3
"""Replay the discarded LCD-only candidate at 44 mm/s without Advance.

Canonical 2888 failed in a separate DMS observer. Retain the two RX losses
as controls. Pin that exact archive before importing the common replay code.
Use --archive ZIP --work DIRECTORY [--verify-only] in a separate process.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile
from zipfile import ZipFile

import g1_ratio_matrix as image


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--archive',type=Path,required=True)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--verify-only',action='store_true')
    a=p.parse_args()
    archive=a.archive.resolve()
    work=a.work.resolve()
    assert not work.is_relative_to(Path(__file__).resolve().parents[2])
    image.SHA='f28abe478a8709515e84a6982381ecc7e42c25b9'
    image.DIGEST='34389cc244e32f42525d4637e3d3bc001717ab562bdadd34aa70a1fa77c21d60'
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==image.DIGEST
    import g1_combined_sweep as sweep
    from g1_combined_matrix import name,verify
    work.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as evidence, ZipFile(archive) as z:
        assert len(z.namelist())==len(set(z.namelist()))
        summary=json.loads(z.read('summary.json'))
        assert summary['sha']==image.SHA and not summary['failures']
        if not a.verify_only:
            z.extractall(evidence)
        ids=set()
        for d,expected in ((0,7859872),(640,7851064),(4096,125),(16000,127)):
            job=('RF2000','sweep','off',44,940,d)
            path=work/name(job)
            if not a.verify_only:
                sys.argv=[sweep.__file__,'--archive',str(archive),'--evidence',evidence,
                          '--advance','off','--feed','44','--offset',str(d),'--out',str(path)]
                sweep.main()
            r=verify(path,job,summary['targets']['RF2000']['elf_sha256'])
            if d in (0,640):
                assert r['status']=='rx-loss' and r['loss']['elapsed']==expected
            else:
                assert r['status']=='completed' and r['transport']['udrToCommitBacklog']==expected
            ids.add(r.get('transport',r.get('loss'))['inputSha256'])
            print(d,r['status'],expected)
        assert len(ids)==1


if __name__=='__main__':
    main()
