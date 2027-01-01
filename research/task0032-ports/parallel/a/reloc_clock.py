"""X44 Timer0 clock sweep. With active assertions. See reloc_timer.md.

2992.zip 1436.zip avr-objdump 3000.zip
  --pilot X44_DIR
  --pair COMMIT SHA_A SHA_N ARDUINO.zip NATIVE.zip
"""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import re
from unittest.mock import patch
from zipfile import ZipFile

import clock_pair as clocks
import reloc_sites as site
from timer_after import rebind

BOARD=site.BOARD
ELF='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'


def inputs(timer=False):
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('source','original','objdump','before'):
        p.add_argument(name,type=lambda s:Path(s).resolve())
    if timer:
        p.add_argument('checkout',type=lambda s:Path(s).resolve())
    which=p.add_mutually_exclusive_group(required=True)
    which.add_argument('--pilot',type=lambda s:Path(s).resolve())
    which.add_argument('--pair',nargs=5,metavar=('COMMIT','SHA_A','SHA_N','ARDUINO','NATIVE'))
    args=p.parse_args()
    if not __debug__:
        p.error('Assertions required')
    site.tools_for(args.source,args.original,args.objdump)
    site.VERIFY(args.before,clocks.ARDUINO)
    ref=clocks.linked.Image(args.before,BOARD)
    if args.pilot:
        assert args.pilot.is_dir()
        img,meta,pins,gates=site.load_image(args.pilot,args.objdump)
        assert not meta and gates is None and pins['ELF']==ELF
        rows=[(args.pilot,img,pins)]
        print('PILOT',ELF,flush=True)
    else:
        rev,sa,sn,arduino,native=args.pair
        assert re.fullmatch('[a-f0-9]{40}',rev) and sa!=sn
        rows=[]
        for i,(digest,path) in enumerate(((sa,arduino),(sn,native))):
            path=Path(path).resolve()
            site.VERIFY(path,digest)
            img,meta,pins,gates=site.load_image(path,args.objdump)
            assert meta==dict(BUILD=rev,ARCHIVE=digest)
            assert bool(gates)==(i==0)
            rows.append((path,img,pins))
        assert rows[0][2]['PINS'][site.SYMS]==rows[1][2]['PINS'][site.SYMS]
        with ZipFile(native) as n:
            q=json.loads(n.read('overflow-readiness.json'))
            assert q['testedMerge']==rev and q['sha256']==sa
        print('PAIR',rev,sa,sn,flush=True)
    for path,img,pins in rows:
        site.check_sram(ref,img)
        print(path.name,pins['ELF'],'text',img.symbols['_etext'],flush=True)
    return args,ref,rows


def run(img):
    ms='(anonymous namespace)::elapsedMs'
    fraction='(anonymous namespace)::remainder'
    assert (img.sizes[ms],img.sizes[fraction])==(4,1)
    addr=img.addr(ms)
    assert img.addr(fraction)==addr-1
    ovf=img.symbols['__vector_23']
    assert img.code[23*4][:3]==(4,'jmp',(hex(ovf),))
    start=img.symbols['micros']
    tick=img.symbols['millis']
    patches={'0x04A9':f'0x{addr:04X}'}
    for old,new,size,op,args in (
        (0xa6cc,ovf+0x2e,2,'cpi',('r18','0x7D')),
        (0xa704,ovf+0x66,2,'adiw',('r24','0x02')),
        (0x8b64,tick+0x10,4,'lds',('r25',f'0x{addr+3:04X}')),
        (0x8abc,start+0x30,2,'in',('r30','0x26')),
        (0x8ab8,start+0x2c,2,'ldi',('r23','0x04')),
        (0x8adc,start+0x50,2,'ldi',('r26','0xE8'))):
        assert img.code[new][:3]==(size,op,args)
        patches[old]=new
    print('CLOCK sites',hex(addr),hex(ovf),hex(start),hex(tick),flush=True)
    with ExitStack() as stack:
        stack.enter_context(patch.multiple(clocks,MS=addr,FRACTION=addr-1))
        rebind(stack,clocks.controls,patches)
        clocks.sweep(img)


if __name__=='__main__':
    args,_,images=inputs()
    for path,img,pins in images:
        run(img)
    print('X44 clock arithmetic only, responseProof=False releaseProof=False')
