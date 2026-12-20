"""Constrain the indirect guarded STEP read/modify/write to the three fitted pins.

Use the same canonical listing boundaries and independently inspect the raw
ELF/HEX opcodes. Assume intact AVR ABI, stack, ordinary object references and
the separately checked CRT, switch and terminal transfer model. This does
not certify unrelated pointer accesses, GPIO timing or physical operation.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

AVR=runpy.run_path(str(Path(__file__).with_name('task0032-p0-rearm.py')))
CUT=AVR['cut']
word=AVR['word']
signed=AVR['signed']
# PUSH, MOVW Z,r24, threshold check, LD, OR, timer phase, compare flag,
# lower-bound test, ST Z,r22, INC. All taken exits before ST bypass it.
PREFIX=bytes.fromhex(
    '0f93 1f93 fc01 0115 1105 81e0 2807 3105 e8f4 9081 692b 7727 '
    '80918400 90918500 b199 05c0 8017 9107 10f0 6083 7395')


def decode_ldi(code,pc,r):
    w=word(code,pc)
    assert (w & 0xf0f0)==(0xe000|((r-16)<<4))
    return (w&15)|((w>>4)&240)


def targets(code,ins,tables):
    # All explicit transfers and skip destinations, including cold paths.
    for pc,(width,op,arg) in ins.items():
        assert pc+width<=len(code)
        w=word(code,pc)
        if op in ('jmp','call'):
            yield pc,AVR['far'](code,pc,0x940c if op=='jmp' else 0x940e)
        elif op in ('rjmp','rcall'):
            yield pc,pc+2+2*signed(w,12)
        elif op.startswith('br') and op!='break':
            yield pc,pc+2+2*signed(w>>3,7)
        elif op in ('cpse','sbic','sbis','sbrc','sbrs') and pc+2 in ins:
            yield pc,pc+2+ins[pc+2][0]
    for pc,ts in tables.items():
        for t in ts:yield pc,t


def check(code,board,entry,size,caller,ins,edges):
    assert code[entry:entry+len(PREFIX)]==PREFIX
    graph,calls=AVR['graph'](code,(entry,size),0x9508)
    assert not calls and AVR['reachable'](graph,entry)==graph.keys()
    # No second, unreviewed ST/STD through a pointer in this function.
    indirect=[p for p in graph if ins[p][1] in ('st','std')]
    assert indirect==[entry+42]
    assert all(0x200<=word(code,p+2)<0x2200 for p in graph if ins[p][1]=='sts')
    refs=[pc for pc,t in edges if t==entry]
    assert len(refs)==3
    # The helper has no fall-through predecessor. An intact return cannot
    # invent a new landing point inside the argument loads or the helper.
    prev,=[p for p in (entry-4,entry-2) if p in ins and p+ins[p][0]==entry]
    assert ins[prev][1] in ('ret','reti','jmp','rjmp')
    assert all(not entry<t<entry+size or pc in graph for pc,t in edges)
    assert not any(entry<=t<entry+len(PREFIX) for p in graph if p>=entry+len(PREFIX) for t in graph[p])
    assert not any(pc-6<t<=pc for pc in refs for _,t in edges)
    pins=[]
    for pc in refs:
        assert caller[0]<=pc-6<pc<caller[0]+caller[1] and ins[pc][1]=='call'
        assert AVR['far'](code,pc,0x940e)==entry
        mask,lo,hi=[decode_ldi(code,pc+d,r) for d,r in [(-6,22),(-4,24),(-2,25)]]
        pins.append((hi*256+lo,mask))
    assert sorted(pins)==sorted([(0x31,1),(0x31,64),(0x10b if board=='RF1000' else 0x31,8)])
    return refs


def run(z,board,row,fg,switch):
    base=board+'/'
    code=CUT['flash'](z,board,row)
    elf=z.read(base+'build/Repetier.ino.elf')
    symbols={s:(p,n) for s,p,n,t,_ in CUT['elf_symbols'](elf) if t&15==2}
    entry,size=symbols['_ZN7ZMotion11guardedRiseEPVhhjm']
    caller,=[v for k,v in symbols.items() if k.startswith('_ZN12StepExecutor11performMoveILh0EEE')]
    listing=z.read(base+'disassembly.txt')
    assert sha256(listing).hexdigest()==row['hashes']['disassembly.txt']
    ins,tables,labels=fg['decode_linked'](listing.decode(),board,code)
    assert len(switch['prove_tables'](ins,tables,labels,fg['target'])['tables'])==row['verifiedSwitchTables']
    edges=list(targets(code,ins,tables))
    args=(board,entry,size,caller,ins)
    refs=check(code,*args,edges)
    controls=0
    for p in [entry+4,entry+20,entry+42]+[pc+d for pc in refs for d in (-6,-4,-2)]:
        bad=bytearray(code)
        bad[p]^=1
        try:check(bad,*args,edges)
        except AssertionError:controls+=1
    for t in [entry,entry+4,entry+42]+[pc+d for pc in refs for d in (-4,-2,0)]:
        try:check(code,*args,edges+[(0,t)])
        except AssertionError:controls+=1
    assert controls==24
    print(board,'guarded STEP only PF0 PF6',('PL3' if board=='RF1000' else 'PF3'),
          'sites',*[hex(x) for x in sorted(refs)],'mutations',controls,'releaseProof=False')


if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    source=Path(sys.argv[1])
    tools=Path(sys.argv[2])/'tools/task0034'
    sys.path.insert(0,str(tools))
    fg=runpy.run_path(str(tools/'foreground-stack-depth.py'))
    switch=runpy.run_path(str(tools/'switch-table-guards.py'))
    assert sha256(source.read_bytes()).hexdigest()==os.environ['ZIP_SHA']
    with ZipFile(source) as z:
        a=json.loads(z.read('a73-linked.json'))
        assert a['merge']==os.environ['TARGET_SHA'] and not a['archiveFailures']
        assert set(a['boards'])==set(fg['BOARDS'])
        for b,row in a['boards'].items():run(z,b,row,fg,switch)
