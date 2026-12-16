#!/usr/bin/env python3
"""Exhaustive C28 signed-nonnegative input check on the #2929 AVR code.

Translate only the instructions reached in the two linked arithmetic bodies,
using register values and AVR C/Z flags. No production C/C++ expressions are
used to calculate the result. Unrecognized opcodes fail closed. Compare both
result and instruction timing against the separate linked_motion interpreter
at domain and square boundaries, then sweep 0..INT32_MAX in native host code.
The compiled translation is a host model, not an instruction-set simulator
for peripheral or interrupt effects. It is never executed on printer hardware.
"""
import concurrent.futures
import math
import re
import subprocess
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import sys
import tempfile

from math_2929 import BOARDS, COMMIT, DIGEST, Image, authenticate_image, exact_root


def bodies(img):
    root, fast, knots = (img.find(k) for k in ('HAL::integerSqrt(', 'ExactEnergyRoot::fastEnergyRoot(',
                                               'ExactEnergyRoot::rootKnots'))
    assert knots + 386 <= 65536
    table = bytes(img.flash[knots:knots+386])
    assert table == b''.join((math.isqrt(((i+64)<<24)-1)+1-32768).to_bytes(2,'little')
                             for i in range(193))
    result = {}
    for entry, offset, size in ((root,0,124),(fast,124,258)):
        assert img.sizes[img.labels[entry]] == size
        pos = entry
        while pos < entry + size:
            assert pos in img._helperAuthenticatedCode
            n, op, args, _ = img.code[pos]
            assert n == (4 if op == 'jmp' else 2)
            result[pos-entry+offset] = (op, args)
            pos += n
        assert pos == entry+size
    # The only absolute jump is a tail call. The pointer adjustment
    # immediately before three LPMs uses a negated byte address. Subsequent
    # SUB overwrites both C and Z before either can influence control.
    assert result[40] == ('jmp',(hex(fast),))
    result[40] = ('jmp',('124',))
    pc = 124+116
    assert result[pc] == ('subi',('r30',f'0x{(-knots)&255:02X}'))
    assert result[pc+2] == ('sbci',('r31',f'0x{((-knots)>>8)&255:02X}'))
    assert [result[pc+i] for i in (4,6,8,10)] == [
        ('lpm',('r18','Z+')),('lpm',('r19','Z+')),('lpm',('r24','Z')),('sub',('r24','r18'))]
    result[pc] = ('subi', ('r30','0'))
    result[pc+2] = ('sbci', ('r31','0'))
    return result, table


def reg(s):
    assert re.fullmatch(r'r([0-9]|[12][0-9]|3[01])',s)
    return int(s[1:])


def emit(pc, op, args):
    # All constants are parsed as integers. No assembly text is copied into C.
    if op in ('brcs','brcc','breq','brne','rjmp'):
        dst = pc+2+int(args[0][1:])
        if op == 'rjmp': return f'cycles+=2; goto p{dst};'
        cond = dict(brcs='c',brcc='!c',breq='z',brne='!z')[op]
        return f'++cycles; if({cond}) {{++cycles; goto p{dst};}}'
    if op == 'jmp': return f'cycles+=3; goto p{int(args[0])};'
    if op == 'ret': return 'cycles+=5; goto done;'
    i = reg(args[0])
    x = f'r[{i}]'
    if op == 'lpm':
        return (f'cycles+=3; t=r[30]+256u*r[31]; assert(t<386); {x}=knots[t];'
                + (' ++t; r[30]=t; r[31]=t>>8;' if args[1]=='Z+' else ''))
    unary = dict(push=f'assert(sp<8); stack[sp++]={x};', pop=f'assert(sp); {x}=stack[--sp];',
                 inc=f'++{x}; z=!{x};', dec=f'--{x}; z=!{x};',
                 lsr=f'c={x}&1; {x}>>=1; z=!{x};',
                 ror=f't={x}; {x}=(t>>1)|(c<<7); c=t&1; z=!{x};')
    if op in unary: return ('cycles+=2; ' if op in ('push','pop') else '++cycles; ')+unary[op]
    y = f'r[{reg(args[1])}]' if args[1].startswith('r') else str(int(args[1],0))
    if op == 'movw':return f'++cycles; {x}={y}; r[{i+1}]=r[{reg(args[1])+1}];'
    if op in ('mov','ldi'):return f'++cycles; {x}={y};'
    if op in ('eor','or'):
        symbol = '^' if op=='eor' else '|'
        return f'++cycles; {x}{symbol}={y}; z=!{x};'
    if op in ('cpse','sbrs'):
        cond = f'{x}=={y}' if op=='cpse' else f'{x}&(1u<<{y})'
        return f'++cycles; if({cond}) {{++cycles; goto p{pc+4};}}'
    if op in ('adiw','sbiw'):
        sign = '+' if op=='adiw' else '-'
        return (f'cycles+=2; t={x}+256u*r[{i+1}]{sign}{y}; c=(t>>16)&1;'
                f'{x}=t; r[{i+1}]=t>>8; z=!(t&65535);')
    if op=='mul':
        return f'cycles+=2; t={x}*{y}; r[0]=t; r[1]=t>>8; c=t>>15; z=!t;'
    assert op in ('cp','cpi','cpc','sub','subi','sbc','sbci','add','adc')
    sign = '+' if op in ('add','adc') else '-'
    use_carry = op in ('sbc','sbci','cpc','adc')
    carry = sign+'c' if use_carry else ''
    z = 'z &&' if op in ('sbc','sbci','cpc') else ''
    store = '' if op.startswith('cp') else f'{x}=t;'
    return f'++cycles; t={x}{sign}{y}{carry}; c=(t>>8)&1; z={z}!(t&255); {store}'


def program(code, table):
    for pc,(op,args) in code.items():
        if op in ('sbrs','cpse'):assert code[pc+2][0]=='rjmp'
    statements={p:emit(p,*row) for p,row in code.items()}
    labels={int(a) for s in statements.values() for a in re.findall(r'goto p([0-9]+)',s)}
    assert labels <= set(code)
    lines = '\n'.join((f'p{pc}: ' if pc in labels else '    ')+s for pc,s in statements.items())
    return r"""
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
static const uint8_t knots[386] = {""" + ','.join(map(str,table)) + r"""};
static unsigned run(uint32_t x) {
    uint8_t r[32]={0}, stack[8];
    unsigned sp=0,c=0,z=0,t=0,cycles=0;
    for(int i=2;i<=17;++i) r[i]=i;
    r[28]=0x55; r[29]=0xaa;
    for(int i=0;i<4;++i) r[22+i]=x>>(8*i);
""" + lines + r"""
done:
    assert(sp==0 && !r[1] && r[28]==0x55 && r[29]==0xaa);
    for(int i=2;i<=17;++i) assert(r[i]==i);
    uint32_t q=r[24]+256u*r[25];
    assert(q<=46340 && q*q<=x && (q+1)*(q+1)>x);
    return cycles;
}
int main(int argc,char **argv){
    if(argc==1) {
        uint32_t x;
        while(scanf("%u",&x)==1) printf("%u\n",run(x));
        return 0;
    }
    assert(argc==3);
    uint32_t first=strtoul(argv[1],NULL,10), end=strtoul(argv[2],NULL,10);
    unsigned lo=1000,hi=0;
    for(uint32_t x=first;x<end;x++){
        unsigned cost=run(x);
        if(lo>cost)lo=cost;
        if(hi<cost)hi=cost;
    }
    printf("%u %u %u\n",end-first,lo,hi);
    return 0;
}
"""


def sweep(exe, bounds):
    a,b = bounds
    n,lo,hi=map(int,subprocess.check_output([exe,str(a),str(b)],text=True).split())
    assert n==b-a and 0<lo<=hi<1000
    return n,lo,hi


def main(source):
    assert hashlib.sha256(source.read_bytes()).hexdigest() == DIGEST
    with tempfile.TemporaryDirectory() as work:
        directory=Path(work)
        common=None
        for board in BOARDS:
            img=Image(source,board)
            with ZipFile(source) as z:
                data=json.loads(z.read('summary.json'))
                assert data['sha']==COMMIT and not data['failures']
                z.extract(board+'/build/Repetier.ino.elf',directory)
            authenticate_image(source,board,img,data,directory)
            image=bodies(img)
            if common is None:common=image
            assert image==common
            print(board,'relocated instruction and knot identity PASS',flush=True)
        c=directory/'probe.c'
        c.write_text(program(*common))
        exe=directory/'probe'
        subprocess.run(['cc','-std=c11','-O3','-Wall','-Wextra','-Werror',c,'-o',exe],check=True)
        probes=sorted({n for v in (0,1<<24,1<<26,1<<28,1<<30,(1<<31)-1)
                       for n in range(v-8,v+9) if 0<=n<1<<31} |
                      {i*i+k for i in range(1,46341,37) for k in (-1,0,1)})
        result=subprocess.check_output([exe],text=True,input=''.join(f'{x}\n' for x in probes))
        assert list(map(int,result.split()))==[exact_root(img,x) for x in probes]
        print(len(probes),'independent linked_motion cross-checks PASS',flush=True)
        edges=[0,1<<24,1<<29,1<<30]+[i<<28 for i in range(5,9)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            rows=list(pool.map(lambda ab:sweep(exe,ab),zip(edges,edges[1:])))
        for name,group in [('fast',rows[1:3]),('fallback',rows[:1]+rows[3:])]:
            print(name,sum(n for n,_,_ in group),'inputs, cycles',
                  min(lo for _,lo,_ in group),max(hi for _,_,hi in group))
        assert sum(r[0] for r in rows)==1<<31


if __name__=='__main__':
    if not __debug__:raise SystemExit('Python assertions required')
    main(Path(sys.argv[1]))
