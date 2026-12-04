"""Diagnose the paired images while publishing the original CI failures verbatim."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
from zipfile import ZipFile
p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('canonical',type=Path);p.add_argument('native',type=Path);args=p.parse_args()
methods=runpy.run_path(str(args.source/'tools/task0039-compare-builds.py'))
with ZipFile(args.canonical) as c,ZipFile(args.native) as n:
    previous,current=[json.loads(z.read('summary.json')) for z in (c,n)]
    assert previous['sha']==current['sha']
    report=dict(revision=previous['sha'],canonicalSha256=hashlib.sha256(args.canonical.read_bytes()).hexdigest(),nativeSha256=hashlib.sha256(args.native.read_bytes()).hexdigest(),canonicalFailures=previous['failures'],nativeFailures=current['failures'],diagnosisOnly=True,boards={})
    assert set(previous['targets'])==set(current['targets'])==set(methods['BOARDS'])
    for board in methods['BOARDS']:
        x,y=previous['targets'][board],current['targets'][board]
        assert x['flash_bytes']==y['flash_bytes'] and x['global_sram_bytes']==y['global_sram_bytes']
        left,right=methods['board_image'](c,board,x,False),methods['board_image'](n,board,y,True)
        assert left['deps']==right['deps']+1
        report['boards'][board]=dict(methods['compare'](left,right),flash=x['flash_bytes'],SRAM=x['global_sram_bytes'],canonicalELF=x['elf_sha256'],nativeELF=y['elf_sha256'])
        if board==methods['BOARDS'][0]:report['negativeControls']=methods['negative_checks'](c,n,board,x,y,left,right)
    print(json.dumps(report,indent=2))
