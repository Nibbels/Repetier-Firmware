"""Solo X44 scan selection. Rebind the existing 16-scene observer.

Python 3.11+ with assertions. Historical #2992 and #1436 ZIPs, avr-objdump,
#3000 ZIP, then --pilot RF2000-X44 or --pair COMMIT SHA_A SHA_N ARDUINO NATIVE.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from types import ModuleType
from unittest.mock import patch
from zipfile import ZipFile

import reloc_reset as reset
import solo_pair_audit_scan as old
import solo_pair_audit_watchdog_3000 as baseline

site=reset.site
RAM=(0x2ff,0x44e,0x4a9,0x7c3,0x80a,0x91d,0xaa3,0xbc3,0x1690)
# Old function start, new start, unchanged byte length.
AREAS=((0x8b54,0x1001c,24),(0xaf78,0x2088e,8646),(0x11d34,0x249b4,80),
       (0x16a74,0x14bb8,50),(0x24802,0x2e22c,8690),(0x28088,0x31ab2,42),
       (0x29a8a,0x334b4,36),(0x29b4a,0x33574,800),(0x29e6a,0x33894,134),
       (0x31b5e,0x1af88,490),(0x38076,0x88d2,40))


def owner(img,start,length):
    name,=[k for k,a in img.symbols.items() if a==start and img.sizes.get(k)==length]
    return re.sub(r'(\.lto_priv\.|\.constprop\.|\.isra\.)\d+',r'\1X',name)


def relocate():
    path=Path(old.__file__)
    site.VERIFY(path,'071bc4b1490f51447215531ca84cabf7e4143437dec398c27d47b46cb35e104d')
    site.VERIFY(Path(old.linked.__file__),'bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e')
    site.VERIFY(Path(old.cold_boot.__file__),'ba7d56792e27ccfd9d0d417a67a7a3d6ce9370eced1f5063c844eb704e0f5f80')
    seen=set()
    def move(match):
        word=match[0]
        n=int(word,16)
        # 0xa03 is the EEPROM field number, not an SRAM address.
        if n in RAM:
            seen.add(n)
            return hex(n+8)
        for src,dst,size in AREAS:
            if src<=n<src+size:
                seen.add(src)
                return hex(dst+n-src)
        return word
    body=re.sub(r'0x[0-9a-f]{3,}',move,path.read_text())
    assert seen==set(RAM)|{src for src,_,_ in AREAS}
    scan=ModuleType('relocated_scan')
    exec(compile(body,str(path),'exec'),vars(scan))
    assert scan.LAST==scan.MESH+288
    return scan


def sweep(scan,ref,img):
    for src,dst,size in AREAS:
        assert owner(ref,src,size)==owner(img,dst,size)
    assert img.symbols['__ctors_end']==0x5094
    for name,address in [('Printer::axisLengthMM_',scan.LENGTH),('Printer::homingFeedrate_',scan.FEED),
                         ('Calibration::scanSession',scan.STATUS),('(anonymous namespace)::elapsedMs',scan.TIME)]:
        assert img.addr(name)==address
    for key,address,size in [('11workingMeshE.',scan.MESH,299),('11zOffsetScanE.',scan.POINT-2,16),
                             ('15outputsAdmittedE.',0x7cb,1),('12commandQueueE.',0x1698,93)]:
        name,=[n for n in img.symbols if key in n]
        assert img.addr(name)==address and img.sizes[name]==size
    assert img.code[scan.PERSIST][1:3]==('call',('0x249b4',))
    assert img.code[scan.MOVE][1:3]==('call',('0x1af88',))
    scan.controls(img)
    clock,commands,runs=scan.sweep(img)
    labels={getattr(scan,k):getattr(old,k) for k in ('PERSIST','MISSING','INVALID')}
    return clock,[(labels[pc],writes,cycles) for pc,writes,cycles in commands],runs


def main(args):
    site.tools_for(args.previous,args.loader,args.dump)
    site.VERIFY(args.reference,baseline.ARDUINO)
    scan=relocate()
    ref,meta,pins,_=site.load_image(args.reference,args.dump)
    assert pins['ELF']==baseline.IMAGES[0]['ELF'] and meta['BUILD']==baseline.BUILD
    if args.pilot:
        img,meta,image,_=site.load_image(args.pilot,args.dump)
        assert not meta and image['ELF']==reset.PILOT
        images=[img]
    else:
        build,a,n,left,right=args.pair
        assert a!=n
        images=[]
        for path,pin in ((Path(left),a),(Path(right),n)):
            site.VERIFY(path,pin)
            img,meta,identity,gates=site.load_image(path,args.dump)
            assert meta==dict(BUILD=build,ARCHIVE=pin)
            assert bool(gates)==(pin==a)
            if pin==n:
                with ZipFile(path) as z:
                    comparison=json.loads(z.read('build-comparison.json'))
                    assert comparison['testedMerge']==build and comparison['arduinoSha256']==a
            with reset.relocation(img),patch.object(old.raw,'REV',build):
                expected=(pin,identity['ELF'],identity['PINS'][site.HEX])
                loaded=scan.image(path,expected)
                assert vars(loaded)==vars(img)
            images.append(img)
    golden=old.sweep(ref)
    for img in images:
        assert sweep(scan,ref,img)==golden
    print('MATCH',len(images),'pilot' if args.pilot else build,'releaseProof=False')


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ('previous','loader','dump','reference'):
        cli.add_argument(k,type=Path)
    opt=cli.add_mutually_exclusive_group(required=True)
    opt.add_argument('--pilot',type=Path)
    opt.add_argument('--pair',nargs=5)
    if not __debug__:raise SystemExit('Assertions required')
    main(cli.parse_args())
