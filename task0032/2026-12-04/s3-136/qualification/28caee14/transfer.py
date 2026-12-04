#!/usr/bin/env python3
"""Compare original Canonical artifacts and the exact native pair manifest."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def images(old, new):
    summaries=[json.loads(z.read('summary.json')) for z in (old,new)]
    assert [s['sha'] for s in summaries] == ['08f0646f5ef908519e28084682b695f7d5085530','28caee14df690d09f87afebafa87893c3a98e1d6']
    boards={}
    for board in summaries[0]['targets']:
        left,right=(s['targets'][board] for s in summaries)
        paths={}
        for name in ('build/Repetier.ino.elf','build/Repetier.ino.hex','build/Repetier.ino.with_bootloader.hex','build/Repetier.ino.with_bootloader.bin','recovery-text.bin','symbols.txt','disassembly.txt'):
            a,b=(z.read(board+'/'+name) for z in (old,new))
            paths[name]={'old':digest(a),'new':digest(b),'identical':a==b,'bytes':len(b)}
        old_dis,new_dis=(z.read(board+'/disassembly.txt').splitlines() for z in (old,new))
        assert len(old_dis)==len(new_dis)
        changed=[i+1 for i,(x,y) in enumerate(zip(old_dis,new_dis)) if x!=y]
        assert changed==[2] and all(b'/build/Repetier.ino.elf:     file format elf32-avr' in lines[1] for lines in (old_dis,new_dis))
        paths['disassembly.txt']['differentLines']=changed
        assert all(paths[name]['identical'] for name in ('build/Repetier.ino.elf','build/Repetier.ino.hex','build/Repetier.ino.with_bootloader.hex','build/Repetier.ino.with_bootloader.bin','recovery-text.bin'))
        keys=('flash_bytes','global_sram_bytes','sram_remaining_before_stack_bytes')
        assert all(left[k]==right[k] for k in keys)
        boards[board]={'members':paths,'layout':{k:right[k] for k in keys}}
    return boards


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path);p.add_argument('new',type=Path);p.add_argument('pair',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--old-native',type=Path);p.add_argument('--new-native',type=Path)
    a=p.parse_args()
    with ZipFile(a.old) as old,ZipFile(a.new) as new:
        boards=images(old,new)
    pair=json.loads(a.pair.read_text());assert pair['testedMerge']=='28caee14df690d09f87afebafa87893c3a98e1d6'
    for board,data in pair['boards'].items():
        assert data['allDifferencesResolved'] and data['flashBytes']==boards[board]['layout']['flash_bytes']
        assert data['staticSramBytes']==boards[board]['layout']['global_sram_bytes']
    out={'oldCanonicalSha256':digest(a.old.read_bytes()),'newCanonicalSha256':digest(a.new.read_bytes()),'nativePairManifestSha256':digest(a.pair.read_bytes()),'boards':boards,'pair':{b:{k:d[k] for k in ('changedBytes','stubCount','switchTables','startupCallbackRelocations','allDifferencesResolved','byteIdentical')} for b,d in pair['boards'].items()}}
    if a.old_native or a.new_native:
        assert a.old_native and a.new_native
        native={}
        with ZipFile(a.old_native) as old, ZipFile(a.new_native) as new:
            o,n=[json.loads(z.read('build-comparison.json')) for z in (old,new)]
            assert o['testedMerge']=='08f0646f5ef908519e28084682b695f7d5085530' and n['arduinoSha256']==out['newCanonicalSha256']
            assert n==pair and o['boards']==n['boards'] and o['negativeChecks']==n['negativeChecks']
            for board in boards:
                members={}
                for name in ('build/Repetier.ino.elf','build/Repetier.ino.hex','recovery-text.bin','symbols.txt'):
                    raw,check=(z.read(board+'/'+name) for z in (old,new));assert raw==check
                    members[name]=digest(raw)
                a0,a1=(z.read(board+'/disassembly.txt').splitlines() for z in (old,new))
                assert len(a0)==len(a1) and [i+1 for i,(x,y) in enumerate(zip(a0,a1)) if x!=y]==[2]
                assert all(b'/build/Repetier.ino.elf:     file format elf32-avr' in a[1] for a in (a0,a1))
                cmake=[json.loads(z.read('cmake-reports/'+board+'.json')) for z in (old,new)]
                assert [c['sha'] for c in cmake]==['08f0646f5ef908519e28084682b695f7d5085530','28caee14df690d09f87afebafa87893c3a98e1d6']
                for report in cmake:
                    assert not report['failures'] and list(report['targets'])==[board]
                    t=report['targets'][board]
                    assert t['image_sha256']['Repetier.ino.hex']==members['build/Repetier.ino.hex']
                    assert t['elf_sha256']==members['build/Repetier.ino.elf']
                baseline,current=[c['targets'][board] for c in cmake]
                for k in ('recovery_layout_retry','recovery_verification','renewal_bound','image_sha256','elf_sha256'):
                    assert baseline[k]==current[k], (board,k)
                native[board]={'identicalMemberSha256':members,'disassemblyOnlyChangedLine':2,
                               'cmakeHexAndElfMatchNativeOnBothCommits':True,
                               'cmakeRecoveryReportsMatch':True,
                               'cmakeBootloaderFixtureSha256':cmake[1]['bootloader_fixture_sha256']}

        out['nativeTransfer']={'oldZipSha256':digest(a.old_native.read_bytes()),
                               'newZipSha256':digest(a.new_native.read_bytes()),
                               'wholeBoardManifestsIdentical':True,'negativeControlsIdentical':True,'boards':native}
    a.output.write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':main()
