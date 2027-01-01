"""X44 reset and WDRF: repeat the #3000 controls on a separately pinned pair.

PyPy 3.11+ or CPython, active assertions, NetworkX 3.4.2.
Usage: 35798809-checkout 2992.zip 1436.zip avr-objdump
  --pilot 3000.zip RF2000-X44 [enable|check|loop]
  --pair COMMIT SHA_A SHA_N ARDUINO.zip NATIVE.zip [--reset-only]
Boot loader and tool checks apply to both modes. The pilot has no CI status.
"""
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import contour_sites as site
import solo_pair_audit_watchdog as wd
import solo_pair_audit_marker as marker

audit=wd.audit
raw=audit.raw
MODES=('enable','check','loop')
BOOT='replay-fixture/bootloaders/stk500v2/stk500boot_v2_mega2560.hex'


@contextmanager
def relocation(img):
    """Tie each group of address literals to its owning function."""
    def delta(name,old,size):
        assert img.sizes[name]==size
        return img.symbols[name]-old
    main=delta('main',0x359cc,0xb68)
    ctor_name,=[s for s in img.symbols if s.startswith('global constructors keyed to ')]
    ctor=delta(ctor_name,0x3b2ec,0x2c0)
    latch=delta('ThermalEmergency::latchSystemFault(ThermalEmergency::Cause)',0x2b562,0x3e)
    stop=delta('Printer::stopForThermalFault()',0x2773e,0x50)
    text=img.symbols['__data_load_start']
    assert img.symbols['__data_load_end']==text+680
    vectors={v:img.symbols['__vector_'+str(v)] for v in raw.VECTORS}
    def move(stack,fn,d,*old):
        site.replace(stack,fn,{p:p+d for p in old})
    with ExitStack() as stack:
        stack.enter_context(patch.object(raw,'VECTORS',vectors))
        stack.enter_context(patch.object(audit,'MAIN',audit.MAIN+main))
        stack.enter_context(patch.multiple(marker,
            FIRST=tuple(n+main for n in marker.FIRST),SECOND=tuple(n+main for n in marker.SECOND),
            CHECK=marker.CHECK+main,END=marker.END+main,LATCH=marker.LATCH+latch,STOP=marker.STOP+stop))
        move(stack,raw.image,text-247316,247316,247464,247996,248144)
        move(stack,audit.images,text-247316,247316,247996,248144)
        move(stack,audit.reset,text-247316,247316,247996)
        move(stack,audit.reset,ctor,0x3b2ec,0x3b5ac)
        move(stack,audit.controls,ctor,0x3b416)
        move(stack,marker.caller,main,0x361b2,0x3652c,0x361b6,0x361be,0x361c6,0x361ba,
             0x361c2,0x361ca,0x361ce,0x36530,0x361d0,0x361d4,0x361d8)
        move(stack,marker.controls,main,0x361ba,0x361c2,0x361ce,0x361d2,0x361d6,0x361de)
        move(stack,wd.Watchdog.boundary,main,0x36194,0x361d0,0x361e8)
        yield


def histories(source,base,loader,objdump,img,gates,modes):
    ref=wd.s.candidate_image(base)
    site.preflight(ref,img,gates)
    with relocation(img), ExitStack() as stack:
        wd.base.observers(stack,ref,site.aliases(ref,img))
        wd.s.attach(img,loader,objdump)
        clean=wd.s.timeout(img)
        clean.candidate=True
        saved,*_=wd.recovery_panel.first_boot(clean)
        bank=wd.start.synthetic(saved,source)
        assert sha256(bank).hexdigest()=='89cf95abae8575a674a2d9cdf9178e9f142b44c60f4a2d86cd9466761a173aa6'
        results={}
        for mode in modes:
            test=wd.Watchdog(wd.Recovery(img).handoff(),bytearray(bank),mode)
            test.execute()
            results[mode]=test.verify_fault(bank)
        return sha256(bank).hexdigest(),results


def main(args):
    source,base,old,objdump=(Path(p).resolve() for p in args[:4])
    site.tools_for(base,old,objdump)
    site.VERIFY(Path(sys.modules['avr_peripherals'].__file__),
                '1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636')
    with TemporaryDirectory() as work, ZipFile(old) as z:
        loader=Path(work)/'boot.hex'
        loader.write_bytes(z.read(BOOT))
        assert sha256(loader.read_bytes()).hexdigest()==audit.LOADER
        if args[4]=='--pilot':
            control,directory=map(Path,args[5:7])
            site.VERIFY(control,site.model.ARDUINO)
            img,_,pins,_=site.load_image(directory,objdump)
            print('Pilot',pins['ELF'],flush=True)
            with ZipFile(control) as a:
                gates=json.loads(a.read('task0032/irq-cpu.json'))['boards'][site.BOARD]['17']['pendingAdvanceGate']
            with relocation(img):
                app=bytes(img.flash)
                pages=audit.ihex(loader.read_bytes(),True)
                assert sorted(pages)==list(range(audit.BOOT,0x3fd1e))
                flash=app[:audit.BOOT]+bytes(pages[p] for p in sorted(pages))
                audit.vectors(flash)
                wdt={'steps':138,'stack':0x21fc}
                assert sum(audit.reset(flash,cause,wdt) is not None for cause in range(32))==16
                audit.controls(flash,wdt)
                marker.verify(flash)
                marker.controls(flash)
            modes=args[7:] or MODES
            assert set(modes)<=set(MODES)
            result=histories(source,base,loader,objdump,img,gates,modes)
            print('PILOT ONLY',result[0],modes,'releaseProof=False')
            return
        assert args[4]=='--pair' and args[10:] in ([],['--reset-only'])
        build,first,second=args[5:8]
        paths=list(map(Path,args[8:10]))
        for path,pin in zip(paths,(first,second),strict=True):
            site.VERIFY(path,pin)
        with ZipFile(paths[1]) as n:
            assert n.read(BOOT)==loader.read_bytes()
            assert json.loads(n.read('overflow-readiness.json'))['sha256']==first
        images=[]
        pins=[]
        for path,pin in zip(paths,(first,second),strict=True):
            img,meta,image,g=site.load_image(path,objdump)
            assert meta=={'BUILD':build,'ARCHIVE':pin}
            images.append(img)
            pins.append((pin,image['ELF'],image['PINS'][site.HEX]))
            if len(images)==1:
                gates=g
        assert gates and images[0].symbols==images[1].symbols and images[0].sizes==images[1].sizes
        with relocation(images[0]),patch.multiple(raw,REV=build,PINS=tuple(pins)):
            audit.run(*paths)
            results=[]
            for flash,_ in audit.images(*paths):
                results.append(marker.verify(flash))
                marker.controls(flash)
            assert len(results)==2 and results[0]==results[1]
            print('MARKERS',results[0],'controls 11 per build',flush=True)
        if args[10:]:
            return
        results=[histories(source,base,loader,objdump,img,gates,MODES) for img in images]
        assert results[0]==results[1]
        print('PAIRED',build,results[0][0],MODES,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<8:
        raise SystemExit(__doc__)
    main(sys.argv[1:])
