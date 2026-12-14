#!/usr/bin/env python3
"""Compare verified outputs for #2889 and #2891 outside EEPROM storage.

Arguments are two groups of four paths, reference first. Each group consists
of the matrix directory, phases directory, ratios directory and window JSON.
Run the individual verifiers on their own pinned image and captures first.
"""
from argparse import ArgumentParser
import hashlib
import json
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from pathlib import Path
from g1_combined_matrix import SHA,DIGEST
from g1_service_pair import REFERENCE,REFERENCE_ZIP
from g1_rx_ratios import cases as ratios


def read(path,sha,digest):
    doc=json.loads(path.read_bytes())
    assert doc.pop('testedMerge')==sha and doc.pop('archiveSha256')==digest
    assert doc['releaseProof'] is False
    return doc


def check_capture(folder,filename,r):
    assert hashlib.sha256((folder/filename).read_bytes()).hexdigest()==r.pop('captureSha256')


def stack_sites(archive,digest,rows):
    """Authenticate each relocated low-water PC against its own linked program."""
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==digest
    with ZipFile(archive) as z, TemporaryDirectory() as work:
        elf=Path(work)/'image.elf'
        flash=Path(work)/'text.bin'
        for board in {row['board'] for row in rows.values()}:
            data=z.read(board+'/build/Repetier.ino.elf')
            elf.write_bytes(data)
            symbols=subprocess.check_output(['avr-nm','-S',elf],text=True).splitlines()
            symbol,=[line.split() for line in symbols if line.endswith(' __vector_22')]
            addr=int(symbol[0],16)
            offset=64 if board=='RF1000' else 66
            assert symbol[2] in ('T','t') and int(symbol[1],16)>=offset+4
            subprocess.run(['avr-objcopy','-O','binary','-j','.text',elf,flash],check=True)
            pc=addr+offset
            # The stored PC points just past the push and at the SP reads.
            assert flash.read_bytes()[pc-4:pc+4]==bytes.fromhex('1f921f92cdb7deb7')
            for row in rows.values():
                if row['board']!=board:
                    continue
                assert row.pop('elfSha256')==hashlib.sha256(data).hexdigest()
                site=row['resources']['stackAt']
                assert site['kind']=='push' and site.pop('pc')==pc
                site['symbolOffset']=('__vector_22',offset)


def series(paths,sha,digest,archive):
    main,extra,mixed,window=paths
    primary=read(main/'joint.json',sha,digest)
    other=read(extra/'phase.json',sha,digest)
    windows=read(window,sha,digest)
    assert primary['completed']==102 and primary['observedRxLosses']==6
    assert primary['forcedCuts']==len(primary['injected'])==8
    assert primary['alternateOrders']==1
    assert len(windows['rows'])==18
    sources={}
    for path,report,count in ((main,primary,108),(extra,other,36)):
        assert len(report['rows'])==count
        for row in report['rows']:
            prefix='.'.join([row['board'],row['kind'],row['advance'],str(row['feed'])])
            if row['offset']:prefix+='.p'+str(row['offset'])
            if path==main and row['kind']=='sweep':
                sources[row['advance'],row['feed']]=row['captureSha256']
            if 'alternateOrder' in row:
                assert row['alternateOrder'].pop('captureSha256')==row['captureSha256']
            check_capture(path,prefix+'.z',row)
            if row['status']=='rx-loss':
                assert int(row['loss'].pop('pc'),16)>0
    for case in primary['injected']:
        assert case.pop('sha')==sha and case.pop('digest')==digest
        assert len(case.pop('elf'))==64
        check_capture(main,f"stall-{case['board']}-{case['feed']}.z",case)
        for k in ('cut','stall'):
            assert int(case[k].pop('pc'),16)>0
    for r in windows['rows']:
        assert r.pop('source')==sources[r['advance'],r['feed']]
    mix=ratios(mixed,sha,digest)
    stack_sites(archive,digest,mix)
    for r in mix.values():
        assert len(r.pop('captureSha256'))==64
    return primary,other,mix,windows


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    p=ArgumentParser(description=__doc__)
    p.add_argument('paths',nargs=8,type=Path)
    p.add_argument('--archives',nargs=2,type=Path,required=True)
    opt=p.parse_args()
    prior=series(opt.paths[:4],REFERENCE,REFERENCE_ZIP,opt.archives[0])
    current=series(opt.paths[4:],SHA,DIGEST,opt.archives[1])
    for label,a,b in zip(('matrix','phases','ratios','windows'),prior,current,strict=True):
        assert a==b,label
        print(label,'equal after checking image bindings and excluding code addresses')
