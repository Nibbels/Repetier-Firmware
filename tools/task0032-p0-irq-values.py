"""Check interrupt control writes for the UART, ADC, and polled TWI.

Include the two indirect UART setup writes missed by the STS inventory.
Every accepted value is derived backwards along all immediate predecessors
of the local definition, including skips and noncontiguous branch arms.
Assume the A73 call/return, ABI and ordinary valid C++ object contracts.
Does not certify other aliases, timing, power control or release status.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

P = runpy.run_path(str(Path(__file__).with_name('task0032-p0-step-pin.py')))
CUT, word = P['CUT'], P['word']
UART, ADC, TWI = 0xc1, 0x7a, 0xbc
NAMES = {UART:'UCSR0B',ADC:'ADCSRA',TWI:'TWCR'}


def sites(code, ins, tables, row):
    pred=defaultdict(set)
    for p,t in P['targets'](code,ins,tables):
        pred[t].add(p)
    writes={}
    for pc,(size,op,raw) in ins.items():
        if op not in ('ret','reti','jmp','rjmp','ijmp','eijmp'):
            pred[pc+size].add(pc)
        if op=='sts' and word(code,pc+2) in NAMES:
            assert size==4 and word(code,pc)&0xfe0f==0x9200
            writes[pc]=word(code,pc+2)
    owners=[row['foregroundMask'],*row['interrupts'].values()]
    expected={(int(pc,16),name) for owner in owners for pc,name,op in owner['explicitSystemRegisterSites']
              if op=='sts' and name in NAMES.values()}
    assert {(p,NAMES[v]) for p,v in writes.items()}==expected
    assert Counter(writes.values())=={UART:4, ADC:4, TWI:7}
    return pred,writes


def check(code, ins, pred, writes, entry, length):
    # UsbSerial::begin. The two Z stores bracket the baud and ring setup.
    assert length==64
    assert P['decode_ldi'](code,entry,30)==UART
    assert P['decode_ldi'](code,entry+2,31)==0
    assert word(code,entry+4)==0x8210 and word(code,entry+60)==0x8380
    assert P['decode_ldi'](code,entry+58,24)==0x98
    assert word(code,entry+62)==0x9508
    for p in (entry+2,entry+4,entry+6,*[entry+n for n in (10,14,16,20,22,26,30,34,38,42,46,50,54,58,60,62)]):
        assert len(pred[p])==1
        prev,=pred[p]
        assert prev+ins[prev][0]==p
    for off in (6,10,16,22,26,30,34,38,42,46,50,54):
        assert word(code,entry+off)&0xfe0f==0x9200
        addr=word(code,entry+off+2)
        assert addr=={6:0xc0,10:0xc5,16:0xc4,22:0xc2}.get(off,addr)
        if off>=26:assert 0x200<=addr<0x2200
    assert all(word(code,entry+n)==0x9210 for n in (6,10,26,30,34,38,42,46,50,54))
    for off,v in ((14,3),(20,6)):
        assert P['decode_ldi'](code,entry+off,24)==v and word(code,entry+off+2)==0x9380

    touched=set()
    def before(at,reg,depth=0):
        assert depth<12 and pred[at]
        values=set()
        for pc in pred[at]:
            size,op,raw=ins[pc]
            w=word(code,pc)
            rd=(w>>4)&31
            if op=='ldi':
                assert 16+(rd&15)==reg,(hex(pc),op,raw,reg)
                values.add(('literal',P['decode_ldi'](code,pc,reg)))
                touched.add(pc)
            elif op=='lds':
                assert w&0xfe0f==0x9000 and size==4
                if rd==reg:
                    values.add(('register',word(code,pc+2)))
                    touched.add(pc)
                else:
                    values.update(before(pc,reg,depth+1))
            elif op in ('ori','andi'):
                assert w&0xf000==(0x6000 if op=='ori' else 0x7000)
                assert 16+((w>>4)&15)==reg
                imm=(w&15)|((w>>4)&240)
                source,=before(pc,reg,depth+1)
                assert source[0]=='register'
                values.add((op,source[1],imm))
                touched.add(pc)
            else:
                assert op in ('cp','cpc','breq','brne','brcs','brcc','sbrc','rjmp'), (hex(pc),op,raw,reg)
                values.update(before(pc,reg,depth+1))
        return values

    result=defaultdict(list)
    for pc,addr in writes.items():
        assert word(code,pc)&0xfe0f==0x9200 and word(code,pc+2)==addr
        r=(word(code,pc)>>4)&31
        values={('literal',0)} if r==1 else before(pc,r)
        result[addr].append(tuple(sorted(values)))
    def constants(*values):
        return tuple(('literal',v) for v in values)
    expected={
        UART:[constants(0),(('andi',UART,0xdf),),(('ori',UART,0x20),),(('ori',UART,0x20),)],
        ADC:[constants(0x97),constants(0xd7),(('ori',ADC,0x50),),(('ori',ADC,0x50),)],
        TWI:[constants(0),constants(0),constants(4),constants(4),constants(4,0x84),
             constants(0x84,0x94,0xc4),constants(0xa4)]}
    assert {k:Counter(v) for k,v in result.items()}=={k:Counter(v) for k,v in expected.items()}
    for addr,mask in ((ADC,0x08),(TWI,0x01),(UART,0x40)):
        for branch in result[addr]:
            for op,*args in branch:
                if op=='literal':
                    assert not args[0]&mask
                else:
                    assert args[0]==addr
                    for old in range(256):
                        value=old&args[1] if op=='andi' else old|args[1]
                        assert not (value&~old&mask)
                        if addr==UART:assert not ((old^value)&~0x20)
    assert len(touched)==20
    return touched


def run(z,board,row,fg,switch):
    base=board+'/'
    code=CUT['flash'](z,board,row)
    elf=z.read(base+'build/Repetier.ino.elf')
    symbols={s:(p,n) for s,p,n,t,_ in CUT['elf_symbols'](elf) if t&15==2}
    entry,length=symbols['_ZN9UsbSerial5beginEv']
    listing=z.read(base+'disassembly.txt')
    assert sha256(listing).hexdigest()==row['hashes']['disassembly.txt']
    ins,tables,labels=fg['decode_linked'](listing.decode(),board,code)
    assert len(switch['prove_tables'](ins,tables,labels,fg['target'])['tables'])==row['verifiedSwitchTables']
    pred,writes=sites(code,ins,tables,row)
    touched=check(code,ins,pred,writes,entry,length)
    assert not touched.intersection(writes)
    controls=0
    # Change every root definition, redirect every direct store, disturb
    # every instruction of begin(), and try a mid-block entry.
    for p in sorted(touched)+[pc+2 for pc in writes]+[pc for pc in ins if entry<=pc<entry+length]:
        bad=bytearray(code)
        op=ins[p][1] if p in ins else 'address'
        # Change the immediate in LDS. Change only the source nibble in
        # STS, also for the ring clear. Reject other changed opcodes.
        if op=='lds':bad[p+2]^=1
        elif op=='sts':bad[p]^=16
        else:bad[p]^=1
        try:check(bad,ins,pred,writes,entry,length)
        except AssertionError:controls+=1
        else:raise AssertionError((hex(p),op,'undetected change'))
    pred[entry+60].add(entry)
    try:check(code,ins,pred,writes,entry,length)
    except AssertionError:controls+=1
    assert controls==56,controls
    print(board,'UART 4+2, ADC 4, TWI 7, definitions',len(touched),
          'mutations',controls,'releaseProof=False',flush=True)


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
