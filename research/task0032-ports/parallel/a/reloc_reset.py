"""X44 reset and WDRF controls with the 24-byte PrintLayers object.

With assertions and NetworkX 3.4.2. Supply:
  35798809-checkout 2992.zip 1436.zip avr-objdump 3000.zip
  --pilot RF2000-X44 [--reset-only]
  --pair COMMIT SHA_A SHA_N ARDUINO.zip NATIVE.zip [--reset-only]
The local pilot and the old pair are separate inputs. No device claim.
"""
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
from pathlib import Path
from struct import pack
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile

import reset_pair as pair
import reloc_ram
import reloc_sites

wd,site,raw,audit,marker=pair.wd,pair.site,pair.raw,pair.audit,pair.marker
PILOT='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
OLD='df069704d6a53101fec31a5debf9f5e5c19dafd74db24d56ecd9c4b3b11b90c3'
NEW='5af3dc1f91311e627456ff7654085ed8235a40e4e9072aeddb592f0d54ae63df'
BSS,CAUSE,COOKIE=0x4b0,0x17dd,0x17de
DATA=BSS-0x200
STEPS=23475+5*(DATA-680)-1    # one ELPM loop per byte, no ctor trampoline


def projection(state):
    """Transform the old verified state, independent of the candidate run."""
    assert sha256(state).hexdigest()==OLD
    b=bytearray(bytes(0x200)+state)
    # SRAM pointers to extruder controller, bed, history, sink.
    for at,target in ((0x4a4,0x2be),(0x4a6,0x358),(0x16ed,0x170a),(0x17ce,0x17d2)):
        assert b[at:at+2]==pack('<H',target)
        b[at:at+2]=pack('<H',target+8)
    # Swap the first two fields. Append two cleared int32_t fields to
    # Printer::layers. The five bytes after the two RGB triples move ahead.
    result=(b[0x200:0x202][::-1]+b[0x202:0x23a]+bytes(8)+b[0x23a:0x499]
            +b[0x49f:0x4a4]+b[0x499:0x49f]+b[0x4a4:])
    assert len(result)==5602 and sha256(result).hexdigest()==NEW
    return bytes(result)


def symbols(ref,img):
    reloc_sites.check_sram(ref,img)
    assert img.addr('heaterWatchdogResetCause')==CAUSE and img.addr('heaterResetCookie')==COOKIE
    assert img.addr('__bss_start')==BSS and img.addr('__bss_end')==CAUSE
    assert img.addr('__data_start')==0x200 and img.addr('__data_end')==BSS
    assert img.symbols['__data_load_end']==img.symbols['__data_load_start']+DATA


def digest(stack,fn):
    old=fn.__code__
    assert old.co_consts.count(OLD)==1
    stack.callback(setattr,fn,'__code__',old)
    fn.__code__=old.replace(co_consts=tuple(NEW if c==OLD else c for c in old.co_consts))


@contextmanager
def relocation(img):
    def offset(name,old,size):
        assert img.sizes[name]==size
        return img.symbols[name]-old
    main=offset('main',0x359cc,0xb68)
    name,=[k for k in img.symbols if k.startswith('global constructors keyed to ')]
    ctor=offset(name,0x3b2ec,0x2c0)
    latch=offset('ThermalEmergency::latchSystemFault(ThermalEmergency::Cause)',0x2b562,0x3e)
    stop=offset('Printer::stopForThermalFault()',0x2773e,0x50)
    assert (img.symbols['__ctors_start'],img.symbols['__ctors_end'])==(0x5092,0x5094)
    assert 2*raw.word(img.flash,0x5092)==img.symbols[name]   # direct
    text=img.symbols['__data_load_start']
    ext={247316:text,247996:text+DATA,248144:text+DATA+148}
    vectors={v:img.symbols['__vector_'+str(v)] for v in raw.VECTORS}
    with ExitStack() as stack:
        def move(fn,delta,*pcs):
            site.replace(stack,fn,{p:p+delta for p in pcs})
        stack.enter_context(patch.object(raw,'VECTORS',vectors))
        stack.enter_context(patch.multiple(audit,MAIN=audit.MAIN+main,CAUSE=CAUSE,COOKIE=COOKIE))
        stack.enter_context(patch.multiple(marker,CAUSE=CAUSE,COOKIE=COOKIE,
            FIRST=tuple(n+main for n in marker.FIRST),SECOND=tuple(n+main for n in marker.SECOND),
            CHECK=marker.CHECK+main,END=marker.END+main,LATCH=marker.LATCH+latch,STOP=marker.STOP+stop))
        site.replace(stack,raw.image,ext|{247464:text+148,680:DATA,0x8004a8:0x800000+BSS})
        site.replace(stack,audit.images,ext)
        site.replace(stack,audit.reset,{247316:text,247996:text+DATA,0x4a8:BSS,5608:4928+DATA,23475:STEPS})
        digest(stack,audit.reset)
        move(audit.reset,ctor,0x3b2ec,0x3b5ac)
        move(audit.controls,ctor,0x3b416)
        move(marker.caller,main,0x361b2,0x3652c,0x361b6,0x361be,0x361c6,0x361ba,
             0x361c2,0x361ca,0x361ce,0x36530,0x361d0,0x361d4,0x361d8)
        move(marker.controls,main,0x361ba,0x361c2,0x361ce,0x361d2,0x361d6,0x361de)
        move(wd.Watchdog.boundary,main,0x36194,0x361d0,0x361e8)
        yield


def controls(flash,wdt,expected,text):
    audit.vectors(flash)
    cases=[audit.reset(flash,cause,wdt) for cause in range(32)]
    assert cases==[expected if cause&8 else None for cause in range(32)]
    audit.controls(flash,wdt)
    # Mutate one bit of each relocated data group, after ELF validation.
    # An unmodeled constructor overwrite would mask that mutation.
    for dest in (0x200,0x23a,0x4a1,0x4ac):
        trial=bytearray(flash)
        trial[text+dest-0x200]^=1
        try:
            audit.reset(trial,8,wdt)
        except AssertionError:
            continue
        raise AssertionError(('accepted changed initializer',hex(dest)))
    report=marker.verify(flash)
    marker.controls(flash)
    print('RESET 16 monitor, 16 WDRF',STEPS,'instructions',len(expected),
          'bytes, controls 11 + 4 + 11, markers',report,flush=True)
    return cases,report


def pilot_flash(img,loader):
    pages=audit.ihex(loader.read_bytes(),True)
    assert sorted(pages)==list(range(audit.BOOT,0x3fd1e))
    return bytes(img.flash[:audit.BOOT])+bytes(pages[p] for p in sorted(pages))


def wd_moves(stack,img):
    table=stack.enter_context(reloc_ram.observe(img))
    # Extra owners checked against the full layout; include only deliberate
    # one-past-end literals for the duty and cookie slices.
    owners=site.ram(img)
    for old,size,name in (
        (0x526,258,'UsbSerial::rx_'),(0x724,101,'_ZN12_GLOBAL__N_15frameE'),
        (0x7ec,4,'_ZN12_GLOBAL__N_113requestedDutyE'),
        (0x89e,78,'_ZN16ThermalEmergency12_GLOBAL__N_16ledgerE'),
        (0x2a1,94,'extruder'),(0x358,65,'heatedBedController'),
        (0x17d5,1,'heaterWatchdogResetCause'),(0x17d6,4,'heaterResetCookie')):
        pos,length=owners[name]
        assert (pos,length)==(0x800000+old+8,size)
        for i in range(size+int(old in (0x7ec,0x17d6))):
            assert old+i not in table
            table[old+i]=pos-0x800000+i
    moved={n:table[getattr(wd,n)] for n in ('RX','LOSS','TERMINAL','FRAME','SLOTS','QUEUE')}
    stack.enter_context(patch.multiple(wd,EXPECTED=EXPECTED,**moved))
    def move(fn,*keys):
        site.replace(stack,fn,{k:table[k] for k in keys})
    for fn in (wd.Recovery.__init__,wd.Recovery.boundary,wd.Recovery.handoff):
        move(fn,0x17d6,0x17da)
    w=wd.Watchdog
    move(w.__init__,0x17d6,0x17d5,0x6cc,0xa35,0x89e,0x7ec)
    move(w.write,0x6cc,0x7ec,0x7f0)
    move(w.closed,0x8bf,0x8c1,0x17d5,0x17da,0x168b,0x1690,0x6cc,0xa35,0x7ec,0x2c8,0x362)
    move(w.boundary,0x17d6,0x17d5,0x17da)
    move(w.verify_fault,0x17da)
    digest(stack,w.boundary)


def histories(source,base,loader,objdump,img,gates,pilot):
    # Reuse the complete old run, including fresh panel setup, the bank
    # digest and all endpoint checks. Use only the new observation sites.
    from functools import partial
    with ExitStack() as stack:
        wd_moves(stack,img)
        stack.enter_context(patch.object(pair,'relocation',relocation))
        stack.enter_context(patch.object(wd.base,'observers',reloc_sites.startup))
        stack.enter_context(patch.object(site,'aliases',lambda ref,img:img))
        stack.enter_context(patch.object(site,'preflight',partial(reloc_sites.preflight,pilot=pilot)))
        return pair.histories(source,base,loader,objdump,img,gates,pair.MODES)


def run(args):
    source,base,old,objdump,control=map(lambda p:Path(p).resolve(),args[:5])
    site.tools_for(base,old,objdump)
    site.VERIFY(control,site.model.ARDUINO)
    site.VERIFY(Path(sys.modules['avr_peripherals'].__file__),
                '1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636')
    if args[-1]=='--reset-only':
        args=args[:-1]
        boot_only=True
    else:
        boot_only=False
    pilot=args[5]=='--pilot'
    assert len(args)==(7 if pilot else 11)
    with TemporaryDirectory() as work, ZipFile(old) as z, ZipFile(control) as a:
        loader=Path(work)/'boot.hex'
        loader.write_bytes(z.read(pair.BOOT))
        assert sha256(loader.read_bytes()).hexdigest()==audit.LOADER
        ref=site.route.cold_boot.linked.Image(control,site.BOARD)
        wdt=json.loads(z.read('summary.json'))['targets'][site.BOARD]['recovery_verification']['boot_replay']['wdt_entry']
        expected=projection(audit.reset(pilot_flash(ref,loader),8,wdt))
        if pilot:
            path=Path(args[6])
            assert path.is_dir()
            img,_,pins,_=site.load_image(path,objdump)
            assert pins['ELF']==PILOT
            gates=json.loads(a.read('task0032/irq-cpu.json'))['boards'][site.BOARD]['17']['pendingAdvanceGate']
            symbols(ref,img)
            print('PILOT ONLY',PILOT,flush=True)
            with relocation(img):
                controls(pilot_flash(img,loader),wdt,expected,img.symbols['__data_load_start'])
            if not boot_only:
                histories(source,base,loader,objdump,img,gates,True)
            print('PILOT ONLY','reset-only' if boot_only else pair.MODES,'releaseProof=False')
            return
        assert args[5]=='--pair'
        build,first,second=args[6:9]
        paths=list(map(Path,args[9:11]))
        images=[]
        pins=[]
        for path,pin in zip(paths,(first,second),strict=True):
            site.VERIFY(path,pin)
            img,meta,image,g=site.load_image(path,objdump)
            assert meta=={'BUILD':build,'ARCHIVE':pin}
            symbols(ref,img)
            images.append(img)
            pins.append((pin,image['ELF'],image['PINS'][site.HEX]))
            if len(images)==1:
                gates=g
        assert gates and images[0].symbols==images[1].symbols and images[0].sizes==images[1].sizes
        with ZipFile(paths[1]) as n:
            assert n.read(pair.BOOT)==loader.read_bytes()
            assert json.loads(n.read('overflow-readiness.json'))['sha256']==first
        with relocation(images[0]),patch.multiple(raw,REV=build,PINS=tuple(pins)):
            text=images[0].symbols['__data_load_start']
            arduino,native=[controls(code,report,expected,text) for code,report in audit.images(*paths)]
            assert arduino==native
        if not boot_only:
            arduino,native=[histories(source,base,loader,objdump,img,gates,False) for img in images]
            assert arduino==native
        print('PAIRED',build,'reset-only' if boot_only else pair.MODES,'releaseProof=False')


# Pilot observations frozen before the validating rerun. These clocks
# supplement the old independent endpoint checks. Never infer a new pin
# from what the currently tested image happens to do.
EXPECTED={
    'enable': (10349154,10352359,10353015,10392826,127,127,116),
    'check':  (10339102,10342464,10343433,10384068,  9,122,288),
    'loop':   (10338864,10341736,10342472,10383639,  0,122,374),
}


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<8:
        raise SystemExit(__doc__)
    run(sys.argv[1:])
