"""Timer0 after the ECMP deposition change, X44. See timer_after.md.

Python 3.11+, assertions, NetworkX 3.4.2.
--pins REV SHA_A SHA_N CHECKOUT ARDUINO NATIVE [--clocks]
--pilot CHECKOUT OLD_NATIVE_1436 X44_DIR avr-objdump
Use --clocks for the independent micros/millis sweeps only.
"""
import argparse
from contextlib import contextmanager, ExitStack
from tempfile import TemporaryDirectory
from pathlib import Path
from types import CodeType
from unittest.mock import patch
from zipfile import ZipFile
import json
import sys

import timer_short as short
from timer_pair import carry, hold, BOARD, P

pair=short.pair
words=hold.words
BEFORE='d06dc0cf663c0f6f4aeb06d21b978ca0b2b7cafcc8df0dc1538d92b581c1c0eb'
AFTER='b2e63bc32bc9cd4b341355212b88ea0c7092b21724eb7ab9393383b2ef6121c4'


def address(pc):
    # Every old literal used here is strictly outside the changed body.
    assert not 0x22586<=pc<0x2361e and not 0x2d1f8<=pc<0x2ddaa
    if 0x2361e<=pc<0x2d1f8:
        return pc+2
    return pc-100 if 0x2ddaa<=pc<=247316 else pc


def rebind(stack,fn,literals,*,addresses=0):
    # Bind reviewed PC literals in the old proof, including those in local
    # callback functions. Verify that every replacement really occurred.
    seen=set()
    moved=set()
    def change(n):
        if isinstance(n,CodeType):
            return n.replace(co_consts=change(n.co_consts))
        if type(n) in (tuple,frozenset):
            return type(n)(change(x) for x in n)
        if n in literals:
            seen.add(n)
            return literals[n]
        if addresses and type(n)==int and address(n)!=n:
            moved.add(n)
            return address(n)
        return n
    code=change(fn.__code__)
    assert seen==set(literals) and len(moved)==addresses,(fn.__name__,seen,len(moved))
    stack.callback(setattr,fn,'__code__',fn.__code__)
    fn.__code__=code


@contextmanager
def relocation(states=None,fg=None,changed=None):
    assert carry.ARM==0x2ee72 and hold.SWITCH=={0x3307e,0x116a0}
    assert words.TABLES[-2:]==((0x2e4e2,0x2e4fa),(0x35036,0x35060))
    tables=tuple((address(a),address(b)) for a,b in words.TABLES)
    signatures={address(pc):seq for pc,seq in words.BLOCKS.items()}
    with ExitStack() as stack:
        stack.enter_context(patch.multiple(words,TABLES=tables,BLOCKS=signatures))
        stack.enter_context(patch.object(hold,'SWITCH',set(map(address,hold.SWITCH))))
        stack.enter_context(patch.object(carry,'ARM',address(carry.ARM)))
        rebind(stack,words.writes,{97848:97818},addresses=1)
        for fn,count in ((carry.foreground,5),(carry.anchors,13),(carry.adc,1),
                         (hold.registers,25),(hold.owners,6),(hold.linked,1),
                         (hold.run,1),(hold.early.inspect_paths,4)):
            replacement={107545:fg} if fg and fn is carry.foreground else {}
            rebind(stack,fn,replacement,addresses=count)
        # Reconstruct the entire graph and the part after the first gate.
        # The 247 states excluded at the cut must still be accounted for.
        if states is not None:
            assert fg and states>247 and changed>0
            rebind(stack,carry.timer1,{38254:states,38007:states-247})
            rebind(stack,pair.check,{BEFORE:AFTER,530:changed,
                                    'NATIVE #1436':'NATIVE','ARDUINO #3000':'ARDUINO'})
        yield


def words_check(code,known):
    assert len(known)==25 and words.writes(code)==known
    words.signatures(code)
    for pc in known:
        bad=bytearray(code)
        bad[pc:pc+2]=bytes(2)
        try:
            assert words.writes(bad)==known
        except AssertionError:
            continue
        raise AssertionError(('accepted missing store',hex(pc)))
    print('WORDS',len(known),'stores and mutations',flush=True)


def stores(ref,remap=False):
    known={(address if remap else int)(int(r['address'],16)):
           (r['register'],r['instruction'],r['operand']) for r in ref['directTimer0Writes']}
    assert len(known)==23
    known.update({p:('OCR0A','out','r24') for p in (0xd996,0x2ee06)})
    return known


def pilot(root,reference,directory,objdump):
    import contour_sites as site
    pair.verify(reference,pair.NATIVE)
    with ZipFile(reference) as n:
        tools=json.loads(n.read('summary.json'))['toolchain_sha256']
        known=stores(json.loads(n.read('overflow-readiness.json'))['boards'][BOARD],True)
    assert objdump.name=='avr-objdump'
    for tool in ('avr-nm','avr-objdump','avr-objcopy'):
        pair.verify(objdump.with_name(tool),tools[tool])
    assert directory.is_dir()
    img,meta,pins,_=site.load_image(directory,objdump)
    assert not meta and img.symbols['_etext']==247216
    assert img.symbols['__vector_17']==0xe5ba and site.sites(img)[0x2d4f4]==0x2d4fa
    print('PILOT',json.dumps(pins,sort_keys=True),flush=True)
    # Provide only verified sketch inputs and the local ELF to registers().
    # No CI summary or unrelated verification metadata is consulted.
    with TemporaryDirectory() as work,relocation():
        words_check(img.flash,known)
        file=Path(work)/'pilot.zip'
        with ZipFile(file,'w') as z:
            for name in ('PrintJob.h','RF.cpp','HAL.cpp','Printer.cpp','Motion.cpp','ExtrusionOutput.h',
                         'PrintLayers.h','StepExecutor.cpp','ExtrusionCompensation.h'):
                path=directory/'build/sketch'/name
                assert path.read_bytes().split(b'\n',1)[1]==(root/'Repetier'/name).read_bytes()
                z.write(path,P+'build/sketch/'+name)
            z.write(directory/site.ELF,P+site.ELF)
        with patch.object(carry,'ELF',pins['ELF']):
            hold.registers(root,file)
    print('Pilot timer1 startup and Timer0 writes only, releaseProof=False')


def check(root,arduino,native,clocks,pins):
    from contour_check import programs
    build,ard,direct=pins
    images=[r[0]['image'] for r in programs([arduino,native],None,pins)]
    if clocks:
        import clock_pair
        for path in (arduino,native):
            clock_pair.sweep(clock_pair.linked.Image(path,BOARD))
        print('Clock sweeps only, releaseProof=False')
        return
    with ZipFile(arduino) as a, ZipFile(native) as n:
        q=json.loads(a.read('task0032/irq-cpu.json'))['boards'][BOARD]['17']
        ref=json.loads(n.read('overflow-readiness.json'))['boards'][BOARD]
        linked=json.loads(a.read('a73-linked.json'))
        assert linked['merge']==build and not linked['archiveFailures']
        board=linked['boards'][BOARD]
        assert board['hashes']['build/Repetier.ino.elf']==images[0]['ELF']
        fg=board['foregroundMask']
        assert fg['contexts']==680 and fg['closedMaskedCallees']==60
        # Independently count the byte differences between the pinned ELF
        # images. The original task0039 tool must resolve each difference.
        raw=[z.read(P+'build/Repetier.ino.elf')[148:148+247216+680] for z in (a,n)]
        changed=sum(x!=y for x,y in zip(*raw,strict=True))
        print('REVIEW',build,'states',q['states'],fg['states'],'changed',changed,flush=True)
        with relocation(q['states'],fg['states'],changed):
            assert [list(t) for t in words.TABLES]==board['verifiedSwitchTableRanges']
            for code in raw:
                words_check(code,stores(ref))
            with patch.multiple(pair,BUILD=build,ARDUINO=ard,NATIVE=direct,IMAGES=images):
                short.check(root,arduino,native)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clocks',action='store_true')
    parser.add_argument('--pilot',action='store_true')
    parser.add_argument('--pins',nargs=3,metavar=('COMMIT','SHA_A','SHA_N'))
    parser.add_argument('paths',nargs='+',type=Path)
    args=parser.parse_args()
    if not __debug__:
        raise SystemExit('Assertions required')
    paths=[s.resolve() for s in args.paths]
    if args.pilot:
        if args.pins or args.clocks or len(paths)!=4:
            parser.error('Supply pilot inputs only')
        pilot(*paths)
    else:
        if len(paths)!=3 or not args.pins:
            parser.error('Supply pins, firmware checkout and two original candidate archives')
        check(*paths,args.clocks,args.pins)
