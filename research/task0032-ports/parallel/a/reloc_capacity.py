"""X44 Single. Reuse B's pure E tests and closure on the bound AVR image.

Same CLI and B d9390045 inputs as reloc_ewait.py. The independent graph
condition for the 118-cycle opening is established by reloc_credit.py.
"""
from contextlib import ExitStack
from hashlib import sha256
from importlib import import_module
import json
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import reloc_ewait as e

B={'capacity':'8c4074fb4de8f007b87538b6068a3087478663855fea6de8189361e625746b69',
   'revised_capacity':'d5da68bff9ae2e5e959f95c63a812b05f78b15df9c045bda6f44c5ae2cb8bfcd',
   'density_mix':'00fed78b9e95e5ca9ef4ad93b80257f3fe27306dc3f3287c1b1e154f11406cfa',
   'revised_mix':'c42b84b8b9b88d7429ffd23c3269137281eeed90bf8449dbcba775592b9297d2'}
FUNCTIONS={
    '__vector_17':(0x2be32,1910,'53d1cae6f3d1cf158b1f0e91a9384edd04dfa9fd89f37f9931ac498644208200'),
    '__vector_21':(0x2b144,562,'66446758252a40351c3830dc116638a1da2ee101e8bcdde7e01a44a7b882c310'),
    'MotionPlanner::prepareCheckedMove(':(0x2725e,4432,'ffc11a1ba7270df4a977cc86c01ff769dc4af1d6e78075ee28298266eb0d3463'),
    'long StepExecutor::performMove<(unsigned char)1>':(0x36c22,2892,'a05ec7afd498f86f491df61e2718efea4780ee435cd11e1da9e680ac3a3a1ef6'),
    'ExtrusionOutput::startTimer(':(0x18242,204,'7798f045c18d1a1ef037513844b83cfc519601977ae02306fa6ba17ced0bea43')}


def bind(stack,args,img,b):
    for name,pin in B.items():
        path=args.partner/(name+'.py')
        assert sha256(path.read_bytes()).hexdigest()==pin
        b[name]=import_module(args.partner.name+'.'+name)
        assert Path(b[name].__file__).resolve()==path
    for name,pin in (('MotionPlanner.cpp','f605ae95aa912cde195acbcc2383363effb0e1079dcee3e321e328f9607efbcf'),
                     ('PhysicalEClock.h','f447f1b6dc4189d4bbe3efcf36b2c488cd79ae1694802bf4f8d7eab59b9e64f1')):
        path='build/sketch/'+name
        if args.image.is_dir():
            data=(args.image/path).read_bytes()
        else:
            with ZipFile(args.canonical[0] if args.canonical else args.image) as z:
                data=z.read('RF2000-X44/'+path)
        line,body=data.split(b'\n',1)
        assert line.startswith(b'#line 1 ') and body==(args.source/'Repetier'/name).read_bytes()
        assert sha256(body).hexdigest()==pin,name
    for prefix,(start,size,pin) in FUNCTIONS.items():
        name,=[k for k in img.symbols if k.startswith(prefix) and img.symbols[k]<0x40000 and img.sizes[k]]
        assert (img.symbols[name],img.sizes[name])==(start,size)
        assert sha256(img.flash[start:start+size]).hexdigest()==pin,name
    cap=b['revised_capacity']
    mixed=b['revised_mix']
    assert cap.planned is b['planned'] and cap.Controller is mixed.Controller
    assert b['capacity'].E==cap.hand.E==0xa3d and cap.PREFIX==118
    assert img.addr('StepExecutor::stepErrors')==0x680 and img.sizes['StepExecutor::stepErrors']==32
    # Error of E in the queued (second) group of four 32-bit errors.
    e.replace(stack,cap.boundary,{0x694:0x69c,0x698:0x6a0})
    for key in ('ENTRY','CLI','BOOK','CUT','ANCHOR','RET'):
        pc=getattr(cap,key)
        assert 0x2d1f8<=pc<0x2d1f8+2892
        stack.enter_context(patch.object(cap,key,0x36c22+pc-0x2d1f8))
    assert cap.OPEN==0xe7a4
    stack.enter_context(patch.object(cap,'OPEN',0x2c01c))
    assert (mixed.RETRY,mixed.AFTER_BASE,mixed.AFTER_CLEAR)==(0x2dc6e,0x2d454,0x2edac)
    stack.enter_context(patch.multiple(mixed,RETRY=0x37698,AFTER_BASE=cap.BOOK+4,AFTER_CLEAR=0x182a8))
    # Keep the older counters in the shared Clock aligned with its Controller.
    e.replace(stack,mixed.Clock.boundary,{0x2dcd4:mixed.RETRY})
    e.replace(stack,mixed.Clock.write,{0x2d454:mixed.AFTER_BASE,0x2ee12:mixed.AFTER_CLEAR})
    for pc,op,args0 in ((cap.ENTRY,'push',('r8',)),(cap.CLI,'cli',()),(cap.RET,'ret',()),
                        (cap.BOOK,'sts',('0x0A3D','r24')),(cap.CUT,'ldd',('r24','Y+60')),
                        (cap.ANCHOR,'lds',('r16','0x0084')),(cap.OPEN-4,'sei',()),
                        (cap.OPEN,'nop',()),(mixed.AFTER_CLEAR-2,'out',('0x15','r24')),
                        (mixed.AFTER_CLEAR,'in',('r18','0x26')),(mixed.RETRY,'ldi',('r22','0x00')),
                        (mixed.RETRY+2,'ldi',('r23','0x02'))):
        assert img.code[pc][1:3]==(op,args0),(hex(pc),img.code[pc])
    return cap


def main():
    args=e.cross['arguments']()
    img,seed,b,meta=e.inputs(args)
    with ExitStack() as stack:
        e.bind(stack,img,b)
        cap=bind(stack,args,img,b)
        states=cap.timing(seed)
        expect={(0,0)} | {(s*p,n) for s in (-1,1) for p,n in
                          ((1,0),(2,1),(2,3),(3,1),(3,2),(4,1))}
        assert len(states)==len(expect) and set(states)==expect
        print('STATES',states,flush=True)
        for sign in (-1,1):
            cap.boundary(seed,sign)
            cap.opposite(seed,10*sign)
            print('BOUNDARY AND OPPOSITE',sign,flush=True)
        timed={}
        for sign in (1,-1):
            timed[sign]=cap.timed(seed,sign)
            print('TWO TIMERS',sign,timed[sign],flush=True)
        assert timed=={1:dict(lastBooking=8737528,lastPulse=8737853,peak=2),
                      -1:dict(lastBooking=8715161,lastPulse=8715507,peak=2)}
    print('RESULT',json.dumps(dict(elf=meta['ELF'],states=states,timed=timed,
                                   conditional=True,releaseProof=False),sort_keys=True))


if __name__=='__main__':
    main()
