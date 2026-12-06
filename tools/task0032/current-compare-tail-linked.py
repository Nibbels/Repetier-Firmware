#!/usr/bin/env python3
"""Conservative linked TCNT1-low-load to RETI bounds for Timer1 compare commits.

Enumerate all branch/skip choices; reject calls, loops, indirect jumps,
unexpected TOP writes and interrupt reopening before the commit.
This is a local tail bound, not a whole-ISR or nested IRQ proof.
"""
import argparse
import importlib.util
import hashlib
import json
from functools import lru_cache
from pathlib import Path
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[2]
SPEC=importlib.util.spec_from_file_location('avr',ROOT/'tools/avr-motion-diagnostics/linked_motion.py')
avr=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(avr)
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
ONE=set('mov movw ldi sub subi sbc sbci add adc cp cpc cpi and andi or ori eor clr tst inc dec com neg swap lsl lsr rol ror asr in out nop cli clc sec bld bst'.split())
TWO=set('lds sts ld st ldd std push pop adiw sbiw mul muls mulsu fmul fmuls fmulsu sbi cbi'.split())
SKIP=set('cpse sbrc sbrs sbic sbis'.split())


def analyze(img):
    start=img.symbols['__vector_17'];end=start+img.sizes['__vector_17']
    pcs=sorted(pc for pc in img.code if start<=pc<end)
    def access(pc,op,address):
        _,inst,args,_=img.code[pc]
        if inst!=op:return False
        return int(args[1 if op=='lds' else 0],0)==address
    writes=[pc for pc in pcs if access(pc,'sts',0x88)]
    samples=[];fixed=[]
    for pc in writes:
        idx=pcs.index(pc)
        near=pcs[max(0,idx-24):idx]
        loads=[x for x in near if access(x,'lds',0x84)]
        if not loads:
            assert len(near)>=3 and access(near[-1],'sts',0x89),hex(pc)
            assert img.code[near[-2]][1]==img.code[near[-3]][1]=='ldi',hex(pc)
            top=int(img.code[near[-3]][2][1],0)|(int(img.code[near[-2]][2][1],0)<<8)
            assert top in (3000,61000),(img.board,hex(pc),top)
            fixed.append((hex(pc),top));continue
        sample=loads[-1]
        assert access(sample+img.code[sample][0],'lds',0x85),(img.board,hex(sample))
        samples.append((sample,pc))
    assert samples and sorted(t for _,t in fixed)==[3000,61000]
    result=[]
    for sample,commit in samples:
        active=set()
        @lru_cache(None)
        def visit(pc,seen):
            assert start<=pc<end and pc in img.code and (pc,seen) not in active,(img.board,hex(pc),seen)
            key=(pc,seen);active.add(key)
            n,op,a,_=img.code[pc];nextpc=pc+n
            if access(pc,'sts',0x88):
                assert pc==commit and not seen,(hex(pc),hex(commit))
                seen=True
            if op=='reti':
                assert seen;ans=(5,[pc])
            else:
                assert op!='sei' and not (op=='out' and int(a[0],0)==0x3f and not seen),(hex(pc),op,a)
                if op in ONE:edges=[(nextpc,1)]
                elif op in TWO:edges=[(nextpc,2)]
                elif op in SKIP:
                    size=img.code[nextpc][0];edges=[(nextpc,1),(nextpc+size,1+size//2)]
                elif op.startswith('br'):edges=[(nextpc,1),(nextpc+int(a[-1][1:]),2)]
                elif op=='rjmp':edges=[(nextpc+int(a[0][1:]),2)]
                elif op=='jmp':edges=[(int(a[0],0),3)]
                else:raise AssertionError((img.board,hex(pc),op,a))
                options=[(cost+visit(target,seen)[0],[pc]+visit(target,seen)[1]) for target,cost in edges]
                ans=max(options,key=lambda x:x[0])
            active.remove(key)
            return ans
        cycles,path=visit(sample,False)
        result.append(dict(sample=hex(sample),commit=hex(commit),cycles=cycles,path=[hex(p) for p in path]))
    return dict(fixed=fixed,paths=result,max_cycles=max(x['cycles'] for x in result))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--evidence',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--limit',type=int);a=p.parse_args()
    summary=json.loads((a.evidence/'summary.json').read_text());assert not summary['failures']
    result={'candidate_sha':summary['sha'],'boards':{}}
    with tempfile.TemporaryDirectory() as d:
        archive=Path(d)/'images.zip'
        with zipfile.ZipFile(archive,'w') as z:
            for b in BOARDS:
                folder=a.evidence/b
                assert hashlib.sha256((folder/'build/Repetier.ino.elf').read_bytes()).hexdigest()==summary['targets'][b]['elf_sha256']
                for name in ('symbols.txt','disassembly.txt','build/Repetier.ino.hex'):z.write(folder/name,b+'/'+name)
        for b in BOARDS:
            row=analyze(avr.Image(archive,b));result['boards'][b]=row
            print(b,len(row['paths']),'compare tails',row['max_cycles'],'cycles from low-byte sample instruction to RETI',flush=True)
    a.out.write_text(json.dumps(result,indent=2)+'\n')
    if a.limit is not None:assert all(x['max_cycles']<=a.limit for x in result['boards'].values()),result

if __name__=='__main__':main()
