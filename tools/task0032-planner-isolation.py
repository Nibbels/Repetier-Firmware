#!/usr/bin/env python3
"""Task0032 H3, supplemental linked isolation check of #302.

Run in tools/ alongside task0032/h3_control.py with SHA DIGEST CANONICAL.zip.
Assume reviewed AVR ABI, intact calls, valid object accesses and no alias
outside named objects. Reachability overapproximates direct call transfers
and continuations. Only verified executable words are scanned.
"""
from pathlib import Path
import sys
import struct
from hashlib import sha256
import json
from zipfile import ZipFile
from collections import Counter

sys.path.insert(0,str(Path(__file__).parent/'task0032'))
import h3_control as ctl


def check(z,board,row):
    def read(name): return z.read(board+'/'+name)
    exe=read('build/Repetier.ino.elf')
    listing=read('disassembly.txt')
    symbols=read('symbols.txt')
    for key,data in [('build/Repetier.ino.elf',exe),('disassembly.txt',listing)]:
        assert row['hashes'][key]==sha256(data).hexdigest()
    flash=ctl.CRT['elf_text'](exe)
    ins,tables,labels=ctl.FG.decode_linked(listing.decode(),board,flash)
    cert=ctl.SWITCH['prove_tables'](ins,tables,labels,ctl.FG.target)
    code,out,special=ctl.controls(flash,ins,tables,labels)
    ctl.closure(code,out,special,ins,labels,tables,cert,row['crt'],
                row['foregroundMask']['terminalHeaterOffProof'])
    symbols=[p.split(maxsplit=3) for p in symbols.decode().splitlines()]
    def symbol(prefix):
        (addr,n),=[(int(p[0],16),int(p[1],16)) for p in symbols if len(p)==4
                    and p[3].startswith(prefix)]
        return addr,n
    s,sz=symbol('(anonymous namespace)::supply')
    s-=0x800000
    assert 0x200<=s<=0x2200-sz and sz==10
    ms,n=symbol('(anonymous namespace)::elapsedMs')
    ms-=0x800000
    assert n==4 and (ms+4<=s or ms>=s+sz)
    millis,n=symbol('millis')
    assert n==24 and struct.unpack_from('<12H',flash,millis)==(
        0xb72f,0x94f8,0x9160,ms,0x9170,ms+1,0x9180,ms+2,0x9190,ms+3,0xbf2f,0x9508)
    f,g=[symbol(name)for name in ('MotionPlanner::prepareCheckedMove(', 'PrintLine::prepareQueueMove(')]
    functions=[set(range(a,a+n,2))&code for a,n in [f,g]]
    # Every active interrupt vector, including Timer3 priority fallbacks.
    active={17,21,22,23,25,26,32,33}
    if board in ('RF2000','RF2000v2'):active.add(34)
    assert {int(p[3][9:])for p in symbols if len(p)==4 and p[2]=='T'
            and p[3].startswith('__vector_') and p[3][9:].isdigit()}==active
    reachable=set()
    todo=[4*v for v in active]
    while todo:
        pc=todo.pop()
        if pc not in reachable:
            reachable.add(pc)
            todo.extend(out[pc])
    assert not reachable & (functions[0]|functions[1])
    reads=Counter()
    writes=Counter()
    for pc in code:
        w=struct.unpack_from('<H',flash,pc)[0]
        if w & 0xfc0f != 0x9000:continue
        addr=struct.unpack_from('<H',flash,pc+2)[0]
        if not s<=addr<s+sz:continue
        assert pc not in reachable
        owner,=[i for i,fns in enumerate(functions) if pc in fns]
        if w & 0x200:
            assert owner==1
            writes[addr-s]+=1
        else:
            reads[addr-s]+=1
    assert set(writes)==set(reads)==set(range(sz))
    calls=[]
    for fns in functions:
        call,=[pc for pc in fns if millis in out[pc]]
        assert ins[call][1]=='call' and out[call]=={millis,call+4}
        # Ignore callee bodies, retain continuations. Reaching the call via
        # any local loop would allow charging it twice in this invocation.
        todo=[call+4]
        rest=set()
        while todo:
            x=todo.pop()
            if x in rest or x not in fns:continue
            rest.add(x)
            todo.extend(out[x])
        assert call not in rest
        calls.append(hex(call))
    print(board,'IRQ PCs',len(reachable),'direct reads',sum(reads.values()),
          'direct writes',sum(writes.values()),'millis calls',calls,flush=True)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Python assertions required')
    merge,digest,path=sys.argv[1:]
    assert digest==sha256(Path(path).read_bytes()).hexdigest()
    with ZipFile(path) as z:
        a=json.loads(z.read('a73-linked.json'))
        s=json.loads(z.read('summary.json'))
        assert a['merge']==s['sha']==merge and not a['archiveFailures'] and not s['failures']
        assert set(a['boards'])==set(s['targets'])==set(ctl.BOARDS)
        for board in ctl.BOARDS:check(z,board,a['boards'][board])

