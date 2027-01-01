"""Bind B's clipped E and X work to the layer images. CPython with assertions.
python3 -B -m parallel.a.reloc_credit SOURCE [--old 3001.zip] --pilot RF2000-X44
Or replace --pilot DIR with --pair COMMIT SHA_A SHA_N ARDUINO.zip NATIVE.zip.
Place the B directory at d9390045 alongside A in the module search path.
"""
import argparse
from collections import Counter
from contextlib import nullcontext
import json
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZipFile
from unittest.mock import patch

from parallel.b import x_credit as x
from parallel.a.contour_sites import replace
r=x.rc
BOARD='RF2000-X44/'
HOMES=[
 (0x31242,0x1a6d2,124,'StepExecutor::updateAdvanceSteps('),
 (0xe5ba,0x2be32,1910,'__vector_17'),
 (0x314ae,0x1a93e,58,'hasQueuedOvertravel()'),
 (0x2d1f8,0x36c22,2892,'long StepExecutor::performMove<(unsigned char)1>(PrintLine*)'),
]

def move(pc):
    q,=[b+pc-a for a,b,w,_ in HOMES if a<=pc<a+w]
    return q


def instructions(image, index):
    text=image.read(BOARD+'disassembly.txt').decode()
    symbols=image.read(BOARD+'symbols.txt').decode()
    for entry in HOMES:
        pc,w,name=entry[index],entry[2],entry[3]
        assert len(re.findall(rf'^{pc:08x} {w:08x} [tT] {re.escape(name)}',symbols,re.M))==1
    lines={int(i,16):line.strip() for i,line in re.findall(r'^\s*([0-9a-f]+):[ \t]+([^\n]*)$',text,re.M)
           if any(e[index]<=int(i,16)<e[index]+e[2] for e in HOMES)}
    assert len(lines)==1923
    return lines

def compare(old,new):
    b=instructions(new,1)
    raw=''.join(f'{pc:x} {b[pc].split(chr(9))[0].strip()}\n' for pc in sorted(b))
    assert sha256(raw.encode()).hexdigest()=='3d1edf9d6e98dd687a7d5033982aad9c6c1976d3e8a7ffa95f9a5c72d4110968'
    if old is None:
        return
    a=instructions(old,0)
    counts=Counter()
    for pc,line in a.items():
        before,after=line.split('\t'),b[move(pc)].split('\t')
        if before[0]==after[0]:
            continue
        op=before[1]
        assert op==after[1]
        counts[op]+=1
        if op in ('call','jmp','lds','sts'):
            def label(parts):
                name=parts[-1].split(' ',2)[2]
                assert name.startswith('<') and name.endswith('>')
                return re.sub(r'(lto_priv|constprop|isra)\.\d+',r'\1',name)
            assert label(before)==label(after)
            if op in ('lds','sts'):
                assert before[0][:6]==after[0][:6]
                old_addr,new_addr=[int(re.search('0x[0-9A-Fa-f]+',v[2])[0],16)
                                   for v in (before,after)]
                assert new_addr==old_addr+8
        elif op=='ldi':
            assert pc in (0xe89c,0xe988,0xe998,0xeb4e,0xeb78,0xeb86)
            assert (before[2],after[2])==('r24, 0x16','r24, 0x1E')
        else:
            assert pc==0xea70 and op=='subi'
            assert (before[2],after[2])==('r30, 0xE6','r30, 0xDE')
    assert counts==dict(lds=290,sts=139,call=54,jmp=1,ldi=6,subi=1)
    print('compared',len(a),counts,flush=True)


def run(source,old,image,number):
    compare(old,image)
    def shift(table):
        return {move(k):move(v) for k,v in table.items()}
    with ExitStack() as stack:
        def update(module,field,value):
            stack.enter_context(patch.object(module,field,value))
        update(r,'CHECKS',tuple(shift(dict(r.CHECKS)).items()))
        assert len(r.CHECKS)==18
        for mod,keys in ((r,['OPEN','DECREMENT']),(x,['RISE','STORE','REMAIN'])):
            for name in keys:
                update(mod,name,move(getattr(mod,name)))
        for key in ('PRIMARY','POSITIVE'):
            update(x,key,shift(getattr(x,key)))
        replace(stack,x.floors,{p:move(p) for p in (0x2dc28,0x2dc2a,0x2dc2c,0x2d93a,0x2d93c)})
        # r.measure builds each graph from the already verified open image.
        update(r,'ZipFile',nullcontext)
        def bound(z,n):
            assert z is image and n==number
        x.check(source,image,number,loader=bound)


def check(args):
    def digest(path):
        return sha256(Path(path).read_bytes()).hexdigest()
    for path,pin in {
        'x_credit':'bd9a215e2e22b1b6644dbb4d00986a67dc9625cf4b5fdc42c5c06f9d3f69b157',
        'revised_credit':'2c5e9898cd4826e758efb09a7935d3e047451696f8416d257e15c34ec783abdb',
        'revised_mix':'c42b84b8b9b88d7429ffd23c3269137281eeed90bf8449dbcba775592b9297d2',
        'density':'3528c1bf3b88fcc195c45698fbaa13c6365a0f265f683038632e0474f4d1f509',
        'density_mix':'00fed78b9e95e5ca9ef4ad93b80257f3fe27306dc3f3287c1b1e154f11406cfa',
    }.items():
        assert digest(Path(x.__file__).with_name(path+'.py'))==pin
    assert args.old is None or digest(args.old)=='a2df6ae2e4883ffa3ff86faa09664d3c3c273377db68b7af415d7c761c3c63d7'
    with (ZipFile(args.old) if args.old else nullcontext()) as old:
        if args.pilot:
            class Pilot:
                def read(self,s):
                    assert s.startswith(BOARD)
                    return (args.pilot/s[len(BOARD):]).read_bytes()
            img=Pilot()
            assert sha256(img.read(BOARD+'build/Repetier.ino.elf')).hexdigest()==(
                '9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375')
            run(args.source,old,img,'pilot')
        else:
            rev,pa,pn,left,right=args.pair
            assert pa!=pn
            for name,path,pin in (('Arduino',left,pa),('Native',right,pn)):
                assert digest(path)==pin
                with ZipFile(path) as z:
                    assert len(z.namelist())==len(set(z.namelist()))
                    summary=json.loads(z.read('summary.json'))
                    assert not summary['failures'] and summary['sha']==rev
                    elf=z.read(BOARD+'build/Repetier.ino.elf')
                    assert sha256(elf).hexdigest()==summary['targets'][BOARD[:-1]]['elf_sha256']
                    if name=='Native':
                        cmp=json.loads(z.read('build-comparison.json'))
                        assert cmp['arduinoSha256']==pa and cmp['testedMerge']==rev
                    run(args.source,old,z,name)
    r.service(801)
    print('PASS conditional work and service, releaseProof=false')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('--old',type=Path)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--pilot',type=Path)
    mode.add_argument('--pair',nargs=5)
    check(parser.parse_args())
