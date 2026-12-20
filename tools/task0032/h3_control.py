#!/usr/bin/env python3
"""Task0032 H3 diagnostic for the pinned #2943/#2946 archives.

Run python3 -B tools/task0032/h3_control.py firmware.zip [another.zip].
Requires intact AVR returns, valid memory, reviewed objdump and ABI (r1=0).
No hardware or release verdict. No firmware or A73 gate changes.
"""
from bisect import bisect_right
from collections import defaultdict, Counter
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import struct
import sys
from zipfile import ZipFile

from stack_2929 import FG, CRT, SWITCH, sram, BOARDS
from direct_2929 import check as verify_direct, short
from ownership_2929 import branches
from terminal_reset_proof import verify as verify_terminal

REVIEW = {
    'e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870': '32aaa27be99367a2d2836580fc2b2e042d80c9e8',
    '3806c8612c7bb21cf4fe53bb0e3126d6b23653dee58542ed6c54bd4a1b9b1529': 'bab44f808aac1b41ac08cf2ff8ed40b404997d8f',
}
# Pin the guard, default and each resolved case offset to the dispatch.
# Preserve duplicate cases but permit the whole function to relocate.
SHAPE = {
    'RF1000': 'c2a70828777d4bdf2d9076829a1be4b07f9b24f66d2c2193374e05aefb7e2cdb',
    'RF2000': '17ccb51f3f0fe38c804cd77f92764de94788aae326d3cbc230b808548984664d',
    'RF2000v2': 'f6dffe97fde2e2456106466c16f69a3a86d56cf4cd707a8cd65eb03c51a7b239',
    'RF2000-X44': 'c444bb3f1d8b3ad7b3747a3f03698878677f2d449b17d0ebc26fc78c8163d19d',
}
# Upper bounds for just the recognized reset instructions (3-byte PC).
COST = {op:c for c,ops in [(1,'ldi in out cli andi subi cpi'),
        (2,'lds sts st std ld brcs rjmp sbi cbi'),(3,'cpse'),(5,'ret call eicall')]
        for op in ops.split()}
SKIPS={'sbrc','sbrs','sbic','sbis','cpse'}
SPECIAL={0x9409:'ijmp',0x9419:'eijmp',0x9509:'icall',0x9519:'eicall',0x9508:'ret',0x9518:'reti'}
TRANSFER={'jmp','call','rjmp','rcall'} | SKIPS | set(SPECIAL.values())

def signed(n,bits):
    return n-(1<<bits) if n&(1<<(bits-1)) else n

def controls(flash,ins,tables,labels):
    def u16(pc): return struct.unpack_from('<H',flash,pc)[0]
    addr={v:k for k,v in labels.items()}
    code=set()
    # 57 ATmega2560 vectors, linker trampolines, then text after
    # PROGMEM and constructor data. Inline tables are verified separately.
    for lo,hi in [(0,57*4),(addr['__trampolines_start'],addr['__trampolines_end']),
                  (addr['__ctors_end'],len(flash))]:
        pc=lo
        while pc<hi:
            w,op,arg=ins[pc]
            assert op[0]!='.' and w in (2,4)
            code.add(pc)
            pc+=w+2*len(tables.get(pc,()))
        assert pc==hi
    eind=set()
    out=defaultdict(set)
    special={}
    for pc in code:
        w,op,arg=ins[pc]
        t=u16(pc)
        n=pc+w
        four=(t&0xfe0e in (0x940c,0x940e)) or (t&0xfe0f in (0x9000,0x9200))
        assert w==(4 if four else 2),(hex(pc),hex(t),w,op)
        # EIND's sole direct write is the CRT zero initialization.
        if (t&0xf800==0xb800 and ((t>>5)&0x30 | t&15)==0x3c or
            t&0xfe0f==0x9200 and u16(pc+2)==0x5c):
            eind.add(pc)
        dest=None
        if t&0xfe0e in (0x940c,0x940e):
            assert op==('call' if t&2 else 'jmp')
            dest=2*((t&0x1f0)<<13 | (t&1)<<16 | u16(pc+2))
        elif t&0xf000 in (0xc000,0xd000):
            assert op==('rcall' if t&0x1000 else 'rjmp')
            dest=n+2*signed(t&0xfff,12)
        elif t&0xf800==0xf000:
            assert op.startswith('br')
            if t&7==0:assert op==('brcc' if t&0x400 else 'brcs')
            dest=n+2*signed((t>>3)&0x7f,7)
        elif t&0xfc00==0x1000 or t&0xfe08 in (0xfc00,0xfe00) or t&0xff00 in (0x9900,0x9b00):
            assert op in SKIPS and n in code
            out[pc].add(n+ins[n][0])
        elif t in SPECIAL:
            assert op==SPECIAL[t]
            if op not in ('ret','reti'):special[pc]=op
        else:assert not (op in TRANSFER or op.startswith('br'))
        if dest is not None:
            assert dest==FG.target(arg),(hex(pc),hex(t),dest,arg)
            out[pc].add(dest)
        if op not in ('ret','reti','jmp','rjmp','eijmp','ijmp'):out[pc].add(n)
    assert eind=={addr['__ctors_end']+14}
    return code,out,special


def shape_rows(cert,ranges,ins,labels):
    keys=sorted(labels)
    rows=cert['tables']
    assert Counter(row['kind'] for row in rows)=={'u8':12,'sign8':1}
    parsed=[]
    data=[]
    for row in rows:
        pc=int(row['dispatch'],16)
        start=pc+ins[pc][0]
        data.append([start,start+2*row['count']])
        guard=int(row['guard'],16)
        branch=guard+2  # both reviewed forms have exactly one CPI
        site=branch if ins[branch][1]=='brcc' else branch+2
        fallback=FG.target(ins[site][2])
        assert labels[keys[bisect_right(keys,fallback)-1]]==row['owner']
        parsed.append([row['owner'].split(' [clone ',1)[0],row['kind'],row['count'],
                       guard-pc,fallback-pc,[int(t,16)-pc for t in row['targets']]])
    assert data==ranges and sum(row['count'] for row in rows)==269
    return sorted(parsed)


def shape_digest(rows):
    return sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()


def shape(board,cert,ranges,ins,labels):
    assert shape_digest(shape_rows(cert,ranges,ins,labels))==SHAPE[board]


def interior(pred,lo,hi):
    for pc in range(lo+2,hi,2):
        assert all(lo<=src<hi for src in pred[pc]), ('alternate entry',hex(pc),pred[pc])


def dominance(local,start,proof):
    terminal={proof['loop'],proof['restart']}
    assert terminal|{proof['normalReturn']} <= branches(local,start)
    assert local[proof['loop']]=={proof['loop']}
    for pc in proof['requiredPrefix']:
        assert not branches({**local,pc:set()},start)&terminal, ('bypass',hex(pc))


def closure(code,out,special,ins,labels,tables,cert,crt,proof):
    # All instruction boundaries, including unreachable code, both skip/branch
    # directions and each call continuation. RET/RETI assume a valid stack.
    addr={v:k for k,v in labels.items()}
    keys=sorted(labels)
    helper=addr['__tablejump2__']
    walker=addr['__do_global_ctors']
    start=addr['Commands::emergencyStop()']
    end=proof['normalReturn']+4
    assert special=={helper+14:'eijmp',proof['restart']:'eicall'}
    assert cert['unprovedCrtHelperCalls']==[hex(walker+18)]
    out[helper+14].update(t for ts in tables.values() for t in ts)
    entry=int(crt['constructorEntry'],16)
    constructor=int(crt['constructor'],16)
    out[helper+14].add(entry)
    out[proof['restart']].add(0)
    pred=defaultdict(set)
    for src,dests in out.items():
        assert dests<=code,(hex(src),dests-code)
        for dest in dests:pred[dest].add(src)
    assert pred[helper]==set(tables)|{walker+18}
    assert pred[addr['__ctors_end']]=={0}
    interior(pred,addr['__ctors_end'],walker+40)
    interior(pred,helper,helper+16)
    if entry==constructor:
        # #2946 RF2000v2 links the constructor below 128 KiB. Its old
        # trampoline remains, but no direct, table or CRT edge can reach it.
        assert helper+14 in pred[entry]
        dead,=pred[entry]-{helper+14}
        assert addr['__trampolines_start']<=dead<addr['__trampolines_end']
        assert ins[dead][:2]==(4,'jmp') and not pred[dead]
    else:
        assert pred[entry]=={helper+14} and pred[constructor]=={entry}
    last=constructor
    while ins[last][1]!='ret':last+=ins[last][0]
    interior(pred,constructor,last+2)
    for row in cert['tables']:
        interior(pred,int(row['guard'],16),int(row['dispatch'],16)+2)
    interior(pred,start,end)
    incoming={(short(labels[keys[bisect_right(keys,x)-1]]),ins[x][1]):x for x in pred[start]}
    assert len(pred[start])==3 and set(incoming)=={('UIDisplay::executeAction','call'),
        ('UIDisplay::executeAction','jmp'),('resetFromSerial','call')}
    # No bypass of CLI at the new masked serial entry.
    serial=incoming['resetFromSerial','call']-14
    interior(pred,serial,serial+24)
    assert [ins[pc][1] for pc in range(serial,serial+24,2) if pc in code]==(
        'push in cli call cpse rjmp call out pop ret'.split())
    transport=addr['GCodeInput::transportFailed()']
    assert transport in out[serial+6]
    assert {ins[p][1] for p in branches(out,transport)}<=set(
        'lds cpse rjmp andi brne cpi breq subi brcc ldi ret'.split())
    body={p for p in range(start,end,2) if p in code}
    local={p:out[p]&body for p in body}
    dominance(local,start,proof)
    return local,pred


def contexts(mask,proof,labels,start):
    # Cross-bind published I-sensitive contexts to actual masked calls.
    assert mask['unresolvedContexts']==mask['changedReturnIContexts']==0
    assert mask['maskedCalleesAllClosed'] and all(not x['unknownRestores'] and
        not x['unclosedMaskedCalls'] and not x['maskedLocalCycles'] for x in mask['rows'])
    rows={(x['function'],x['entryI']):x for x in mask['rows']}
    assert len(rows)==len(mask['rows'])==mask['maskedContexts']
    calls={(labels[start]+'+'+hex(proof[key]-start),labels[proof[leaf]]+'+0x0',0)
           for key,leaf in [('cutCall','leaf'),('machineCutCall','machineLeaf')]}
    bound=set()
    for key,row in rows.items():
        cuts={(c['site'],c['function'],c['entryI']) for c in row['maskedCalls']
              if c['site'].startswith(labels[start]+'+')}
        if cuts:
            assert cuts==calls and row['returnI']==[key[1]]
            bound.add(key)
    assert bound=={(x['function'],x['entryI']) for x in mask['terminalHeaterOffContexts']}


def reject(test,*args):
    try:test(*args)
    except AssertionError:return
    raise AssertionError('counterexample accepted by '+test.__name__)


def check_board(z,board,row,target):
    def read(name):return z.read(board+'/'+name)
    for name,digest in row['hashes'].items():
        assert sha256(read(name)).hexdigest()==digest
    exe=read('build/Repetier.ino.elf')
    img=CRT['elf_text'](exe)
    listing=read('disassembly.txt').decode()
    syms=read('symbols.txt').decode()
    crt=CRT['verify'](board,img,listing,syms,FG)
    assert crt==row['crt'] and crt['preMainStackBytes']==5
    assert not crt['interruptsEnabledBeforeMain'] and crt['mainReturnPcAlreadyCounted']
    free=sram(exe,syms)
    assert free==target['sram_remaining_before_stack_bytes']==row['staticFree']
    running=row['foreground']['diagnosticBytes']+row['conditionalInterruptBytes']
    assert free-max(crt['preMainStackBytes'],running)==row['conditionalFreeBytes']>0
    ins,tables,labels=FG.decode_linked(listing,board,img)
    cert=SWITCH['prove_tables'](ins,tables,labels,FG.target)
    assert len(tables)==row['verifiedSwitchTables']==13
    ranges=row['verifiedSwitchTableRanges']
    shape(board,cert,ranges,ins,labels)
    mask=row['foregroundMask']
    writes={tuple(site) for entry in [mask,*row['interrupts'].values()]
            for site in entry['explicitSystemRegisterSites']
            if site[2] in ('sts','out','sbi','cbi') and site[1]!='SREG'}
    costs=verify_direct(board,ins,labels,writes,mask)
    proof=verify_terminal(board,ins,labels,syms,FG.target,COST.__getitem__)
    assert proof==mask['terminalHeaterOffProof']
    code,out,special=controls(img,ins,tables,labels)
    local,pred=closure(code,out,special,ins,labels,tables,cert,crt,proof)

    start=min(local)
    contexts(mask,proof,labels,start)
    if os.environ.get('H3_IDENTITY')=='1':
        from h3_identity import verify as check_identity
        check_identity(z,board,row,exe,writes,ins,code,reject)

    if os.environ.get('H3_REVOKE')=='1':
        from h3_revoke import verify
        verify(board,row,target,ins,labels,pred,img,reject)

    if os.environ.get('H3_CLOCKS')=='1':
        from h3_rare import verify as check_rare
        check_rare(board,code,pred,img,reject,labels,mask)
        from h3_timer35 import verify
        verify(board,writes,ins,labels,pred,img,syms,reject)

    if os.environ.get('H3_TIMER01')=='1':
        from h3_timer01 import verify as check_timers
        check_timers(board,row,ins,labels,code,out,pred,reject)

    if os.environ.get('H3_PORTS')=='1':
        from h3_ports import verify as check_ports
        check_ports(board,row,code,ins,labels,pred,out,img,reject)

    # Save r28 twice instead of saving r28/r29. Keep listing and ELF
    # consistent. The unchanged stack count alone cannot detect this.
    pos=int(crt['constructor'],16)+2
    before=f'{pos:x}:\tdf 93       \tpush\tr29'
    after=f'{pos:x}:\tcf 93       \tpush\tr28'
    assert listing.count(before)==1 and img[pos:pos+2]==bytes((0xdf,0x93))
    bad=img[:pos]+bytes([0xcf])+img[pos+1:]
    reject(CRT['verify'],board,bad,listing.replace(before,after),syms,FG)
    # Same counts, different destinations or bypasses.
    altered=deepcopy(cert)
    ts=altered['tables'][0]['targets']
    ts[0]=next(t for t in ts if t!=ts[0])
    reject(shape,board,altered,ranges,ins,labels)
    reject(shape,board,cert,ranges[::-1],ins,labels)
    reject(closure,code,out,{**special,0:'ijmp'},ins,labels,tables,cert,crt,proof)
    pred[proof['loop']].add(0)
    reject(interior,pred,start,proof['normalReturn']+4)
    local[proof['cutCall']-4].add(proof['machineCutCall'])
    reject(dominance,local,start,proof)
    altered=deepcopy(mask)
    altered['terminalHeaterOffContexts'][0]['function']+=' forged'
    reject(contexts,altered,proof,labels,start)
    ins[proof['machineLeaf']]=(2,'nop','')
    reject(verify_terminal,board,ins,labels,syms,FG.target,COST.__getitem__)
    print(board,len(code),'instructions, CRT',crt['constructorInstructions'],
          'instructions / 5 B, 13 switches / 269 targets, 3 contexts, cycles',costs,
          '8 controls rejected, releaseProof=false',flush=True)


def run(path):
    digest=sha256(path.read_bytes()).hexdigest()
    if 'DIGEST' in os.environ or 'MERGE' in os.environ:
        assert digest==os.environ['DIGEST']
        merge=os.environ['MERGE']
    else:
        merge=REVIEW[digest]
    with ZipFile(path) as z:
        a=json.loads(z.read('a73-linked.json'))
        t=json.loads(z.read('summary.json'))
        assert a['merge']==t['sha']==merge and not a['archiveFailures'] and not t['failures']
        assert set(a['boards'])==set(t['targets'])==set(BOARDS)
        print(merge,flush=True)
        for board in BOARDS:check_board(z,board,a['boards'][board],t['targets'][board])


if __name__=='__main__':
    if not __debug__ or len(sys.argv)<2:raise SystemExit('requires assertions and archive(s)')
    SWITCH['self_test']()
    for path in sys.argv[1:]:run(Path(path))
