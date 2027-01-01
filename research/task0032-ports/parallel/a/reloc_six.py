"""Audit one X44 pilot and optionally the raw identity of a second capture.

A second raw digest does not bind it to a build. Use reloc_bound for
official ZIP pairing. This checker additionally compares all six .open files.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import reloc_bound as b
from reloc_tail import PILOT
from reloc_grant import OBS

PROFILES=('steady','fault','aligned','pause','ack','gap')
BUNDLE='16a191ed7986e7963a30fdd5a00bdf03f175a0371bdf8e3c5180e9f1b0db2938'


def files(root):
    paths={}
    for name in PROFILES:
        suffixes=['','.open','.gaps']
        if name in b.restart_check.NAMES:
            suffixes.append('.trains')
        for suffix in suffixes:
            file,=root.rglob(name+suffix)
            assert file.is_file()
            if suffix:
                assert file.parent==paths[name].parent
            paths[name+suffix]=file
    return paths


def digest(paths):
    assert len(paths)==21
    hashes={k:sha256(p.read_bytes()).digest() for k,p in paths.items()}
    for name,pin in OBS.items():
        assert hashes[name].hex()==pin
    assert sha256(b''.join(k.encode()+b'\0'+hashes[k] for k in sorted(hashes))).hexdigest()==BUNDLE


def run(args):
    site=b.site
    site.tools_for(args.previous,args.loader,args.dump)
    site.VERIFY(args.reference,site.model.ARDUINO)
    ref=site.route.s.candidate_image(args.previous)
    img,inputs,pins,_=site.load_image(args.pilot,args.dump)
    assert not inputs and pins['ELF']==PILOT
    with ZipFile(args.reference) as z:
        gates=json.loads(z.read('task0032/irq-cpu.json'))['boards'][site.BOARD]['17']['pendingAdvanceGate']
    pcs=b.machine(img)
    with b.observe(img):
        mapping=site.preflight(ref,img,gates,pilot=True)
    identity=dict(input={},image=pins,map=mapping,kind='pilot',report=site.model.ARDUINO,
                  releaseProof=False)
    assert set(b.cc.PROFILES)==set(PROFILES)
    sources=b.cc.manifests(args.folder,[identity],PROFILES)
    paths=files(args.folder)
    digest(paths)
    if args.compare:
        other=files(args.compare)
        digest(other)
        for key,path in paths.items():
            assert not path.samefile(other[key]) and path.read_bytes()==other[key].read_bytes()
    b.cc.controls()
    b.restart_check.controls()
    b.grant_bound.controls()
    b.quiet.controls()
    for profile in PROFILES:
        folder,pins,origin,kind=sources[profile]
        def read(suffix):
            key=profile+suffix
            path=paths[key]
            assert path.parent==folder
            file=path.read_bytes()
            assert sha256(file).hexdigest()==pins[key]
            return json.loads(file)
        data,grid=b.normalize(read('')),read('.gaps')
        assert data['focus']==profile and data['states'][4]['at']==origin==120466718
        row=b.cc.audit(data,grid,pcs,False,args.dense)
        assert row['motion']['end']==[5054,194,2560,842]
        worst=row['timing']['windows'][b.cc.PERIOD]
        assert (worst['at'],worst['free'])==(122053882,801)
        row.update(secondary=b.windows(folder,None,profile))
        print(json.dumps(row,sort_keys=True),flush=True)
    print('PILOT',BUNDLE,'secondRawMatch',bool(args.compare),'dense',args.dense,'releaseProof=False')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('previous','loader','dump','reference','pilot','folder'):
        cli.add_argument(name,type=Path)
    cli.add_argument('--compare',type=Path)
    cli.add_argument('--dense',action='store_true')
    if not __debug__:raise SystemExit('Assertions required')
    run(cli.parse_args())
