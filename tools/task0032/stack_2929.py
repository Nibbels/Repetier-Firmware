#!/usr/bin/env python3
"""Independent whole-branch IRQ walk and foreground-chain accounting for #2929.

Run python3 -B tools/task0032/stack_2929.py PATH/firmware.zip.
Reuse the repository's guarded foreground model without optional lifetime
pruning. The SRAM remainder is conditional on its guards, the reviewed AVR
ABI, valid memory accesses, no heap, and the A73 ISR mask model. This neither
asserts feasibility of the deepest chain nor proves time or hardware safety.
"""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import struct
import sys
from zipfile import ZipFile

TOOLS = Path(__file__).resolve().parents[1] / 'task0034'
sys.path.insert(0, str(TOOLS))
CTX = runpy.run_path(str(TOOLS/'contextual-stack-diagnostic.py'))
FG = CTX['fg']
CRT = runpy.run_path(str(TOOLS/'startup-stack.py'))
SWITCH = runpy.run_path(str(TOOLS/'switch-table-guards.py'))
ARCHIVE = '85b8cc3121fd1de2ff056c4d02f50a2dd28fee605f3cd1bd96bf03055c4e209d'
SHA = '5d4b3a188efc128fde2696e277eb536787b5f308'
BOARDS = ('RF1000','RF2000','RF2000v2','RF2000-X44')
VECTORS = (17,21,22,23,25,26,32)


def sram(elf, symbols):
    # ELF32 little-endian AVR, all allocated writable sections including .noinit.
    assert elf[:6] == b'\x7fELF\1\1' and struct.unpack_from('<H',elf,18)[0] == 83
    off, = struct.unpack_from('<I',elf,32)
    stride,count,strings = struct.unpack_from('<HHH',elf,46)
    assert stride == 40
    headers = [struct.unpack_from('<10I',elf,off+i*stride) for i in range(count)]
    names = headers[strings][4]
    spans = []
    for name,_,flags,addr,_,size,*_ in headers:
        if flags & 3 == 3 and size:
            label = elf[names+name:].split(b'\0',1)[0].decode()
            spans.append((addr-0x800000,size,label))
    spans.sort()
    assert [s[-1] for s in spans] == ['.data','.bss','.noinit']
    end = 0x200
    for start,size,name in spans:
        assert start == end
        end += size
    assert end < 0x2200
    assert re.search(r'^000021ff W __stack$', symbols, re.M)
    assert re.search(f'^{end+0x800000:08x} B _end$', symbols, re.M)
    assert not re.search(r' [TtW] (?:malloc|calloc|realloc|free|operator (?:new|delete))\b',symbols)
    return 0x2200-end


def irq(root, ins, tables):
    # Unlike the canonical constant/branch analysis, retain BOTH successors
    # of each conditional branch, even on a provably infeasible PWM path.
    todo = [(root,3,())]
    visited = set()
    high = 0
    returns = 0
    while todo:
        state = todo.pop()
        if state in visited:
            continue
        visited.add(state)
        pc,used,calls = state
        assert len(visited)<500000 and 3<=used<=512
        high = max(high,used)
        width,op,arg = ins[pc]
        assert not op.startswith('.') and op not in ('ijmp','eijmp','icall','eicall')
        # This diagnostic supports push/pop and call/return, no stack frame
        # allocated by an explicit write to the stack-pointer registers.
        assert not (op in ('out','sts') and int(arg.split(',')[0],0) in
                    ((0x3d,0x3e) if op=='out' else (0x5d,0x5e)))
        nxt = pc+width
        if pc in tables:
            todo.extend((dest,used,calls) for dest in tables[pc])
        elif op in ('jmp','rjmp'):
            todo.append((FG.target(arg),used,calls))
        elif op in ('call','rcall'):
            dest = FG.target(arg)
            assert all(addr!=nxt for addr,_ in calls)
            todo.append((dest,used+3,calls if op=='rcall' and dest==nxt else calls+((nxt,used),)))
        elif op in ('ret','reti'):
            if calls:
                addr,before = calls[-1]
                assert op=='ret' and used==before+3
                todo.append((addr,before,calls[:-1]))
            else:
                assert op=='reti' and used==3
                returns += 1
        else:
            if op.startswith('br') and op!='break':
                todo.append((FG.target(arg),used,calls))
            elif op in ('sbrc','sbrs','sbic','sbis','cpse'):
                todo.append((nxt+ins[nxt][0],used,calls))
            todo.append((nxt,used+int(op=='push')-int(op=='pop'),calls))
    assert returns
    return high


def foreground(z,board,record):
    # Recreate guard states and then check each site of the resulting chain
    # against the unpruned frame inventory, including compiler tail calls.
    diag = CTX['inventory'](z,board,False,False)
    assert diag == record['foreground']
    assert not diag['phaseHypothesesApplied'] and diag['completionOwnerWithoutExtraPruning']
    inventory = FG.inventory(z,board,True,split_lcd_row_tail=True)
    assert not inventory['errors']
    frames = {f['address']:f for f in inventory['frames']}
    edges = defaultdict(list)
    for edge in inventory['calls']:
        for site in edge['sites']:
            edges[edge['caller'],site['pc'],site['callerBytes']].append(edge['callee'])
    owner = inventory['main']
    total = 0
    proof = diag['witness']
    for i,step in enumerate(proof):
        assert frames[owner]['name'] == step['function']
        assert 3 <= step['bytes'] <= frames[owner]['localPeakBytes']
        total += step['bytes']
        if i+1 == len(proof):
            assert step['site'] is None and step['bytes']==frames[owner]['localPeakBytes']
        else:
            owner, = edges[owner,step['site'],step['bytes']]
    assert total == diag['diagnosticBytes']
    return total, len(proof)


def board_result(z,board,summary,record):
    prefix = board+'/'
    for path,digest in record['hashes'].items():
        assert sha256(z.read(prefix+path)).hexdigest()==digest
    exe = z.read(prefix+'build/Repetier.ino.elf')
    assert sha256(exe).hexdigest()==summary['elf_sha256']
    code = CRT['elf_text'](exe)
    dis = z.read(prefix+'disassembly.txt').decode()
    syms = z.read(prefix+'symbols.txt').decode()
    free = sram(exe,syms)
    assert free == summary['sram_remaining_before_stack_bytes'] == record['staticFree']
    assert summary['global_sram_bytes'] == 8192-free
    crt = CRT['verify'](board,code,dis,syms,FG)
    assert crt==record['crt'] and not crt['interruptsEnabledBeforeMain']
    ins,tables,labels = FG.decode_linked(dis,board,code)
    proof = SWITCH['prove_tables'](ins,tables,labels,FG.target)
    assert len(proof['tables']) == record['verifiedSwitchTables']
    helper, = [pc for pc,name in labels.items() if name=='__tablejump2__']
    assert [ins[helper+i*2][1] for i in range(8)]==['add','adc','adc','out','elpm','elpm','mov','eijmp']
    strong = {int(v):int(pc,16) for pc,v in re.findall(
        r'^([0-9a-f]+)\s+[0-9a-f]+\s+T __vector_(\d+)$',syms,re.M)}
    aliases = {33,34} if board in ('RF2000','RF2000v2') else {33}
    assert set(strong)==set(VECTORS)|aliases and all(strong[j]==strong[32] for j in aliases)
    for v,entry in strong.items():
        w,op,arg=ins[4*v]
        assert w==4 and op=='jmp' and FG.target(arg)==entry
    raw = {v:irq(strong[v],ins,tables) for v in VECTORS}
    a73 = record['interrupts']
    canonical = {int(k):v['stackBytesIncludingPc'] for k,v in a73.items()}
    assert set(raw)==set(canonical) and all(raw[v]>=canonical[v] for v in raw)
    assert {k for k,v in a73.items() if v['interruptOpenSites']}=={'17'}
    assert a73['17']['selfMask']['statePairs'] > 0
    nested = raw[17]+max(v for k,v in raw.items() if k!=17)
    assert nested>=record['conditionalInterruptBytes']
    fg,depth = foreground(z,board,record)
    remain = free - max(crt['preMainStackBytes'],fg+nested)
    assert 0<remain<=record['conditionalFreeBytes']
    return dict(preStack=free,crt=crt['preMainStackBytes'],foreground=fg,
                frames=depth,structuralIrq=raw,irqEnvelope=nested,
                conditionalRemaining=remain,releaseProof=False)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    source = Path(sys.argv[1])
    assert sha256(source.read_bytes()).hexdigest()==ARCHIVE
    with ZipFile(source) as z:
        assert len(set(z.namelist()))==len(z.namelist())
        summary = json.loads(z.read('summary.json'))
        a73 = json.loads(z.read('a73-linked.json'))
        assert summary['sha']==a73['merge']==SHA and not summary['failures'] and not a73['archiveFailures']
        for board in BOARDS:
            print(board,json.dumps(board_result(z,board,summary['targets'][board],a73['boards'][board])),flush=True)
