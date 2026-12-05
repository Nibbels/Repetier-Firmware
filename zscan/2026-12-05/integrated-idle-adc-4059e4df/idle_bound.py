#!/usr/bin/env python3
"""Exact-image, source-reviewed restricted stationary Timer1 path bound.

This is a conditional, conservative longest-path analysis, not a simulator
or a whole-program WCET proof. Cuts apply only to SHA-pinned disassembly
and the reviewed state at numerical fit. No indirect calls or cycles are
admitted. Conditional branches not cut are deliberately over-approximated.
"""
import argparse, functools, hashlib, json, re, zipfile
from pathlib import Path

SHA='4059e4dfcd00eac86922dc2ba0a830997c2e0aca'
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
# (offset, mnemonic, selected successor offset, justification). The same
# instruction layouts are checked independently for each linked board.
# Offsets describe the actual branch instruction, not a function name guess.
CUTS={
 '__vector_17':[
 (0x46,'breq',0x4c,'no enabled sticky heater expiry'),
 (0x52,'breq',0x60,'no emergency lock'),
 (0x7a,'brne',0x7c,'blockAll=false'),
 (0x14a,'breq',0x182,'stepperWait=0'),
 (0x1a6,'sbrs',0x1a8,'Timer0 COMPA disarmed'),
 (0x1c4,'brne',0x1c6,'remaining=0'),
 (0x266,'breq',0x29a,'queue.active=null'),
 (0x26c,'cpse',0x270,'blockAll=false'),
 (0x27c,'cpse',0x280,'direct task idle'),
 (0x290,'brne',0x292,'queuedMotionMoving=false (null active)'),
 (0x29e,'cpse',0x2a2,'direct task idle'),
 (0x2aa,'cpse',0x2ae,'blockAll=false'),
 (0x302,'brne',0x304,'correction target=applied=0'),
 (0x36c,'brne',0x36e,'direct task idle'),
 (0x66c,'cpse',0x670,'queue count=0'),
 (0x6a4,'brne',0x6a6,'E lead=0'),
 (0x200,'brcs',0x20c,'idle nominal delay=3000 below 65280'),
 (0x216,'breq',0x224,'correctionDeadline returns zero'),
 ],
 'StepExecutor::stepSlowedZCompensation()':[
 (0x16,'cpse',0x1a,'blockAll=false'),
 (0x52,'brne',0x54,'pending correction=0'),
 (0x6a,'breq',0x76,'correctionCanMove returns false'),
 ],
 'ZMotion::correctionCanMove() const':[(0x28,'breq',0x42,'pending correction=0')],
 'StepExecutor::queuedMotionMoving()':[(0xe,'breq',0x24,'queue.active=null')],
 'StepExecutor::suspendQueuedEnergy()':[(0xa,'breq',0x32,'queue.active=null')],
 'cmpBetweenSlotsAllowed(PrintLine*)':[(0x6,'cpse',0xa,'blockAll=false'),(0x16,'cpse',0x1a,'direct task idle'),(0x1c,'breq',0x40,'queue.active=null')],
 'StepExecutor::correctionDeadline()':[(0x78,'breq',0x28,'pending correction=0')],
 'PrintJob::stopBraking() const':[],
}

def sha(x):return hashlib.sha256(x).hexdigest()
def signed(x,n):return x-(1<<n) if x&(1<<(n-1)) else x

def parse_hex(b):
    out={};base=0;eof=False
    for l in b.decode().splitlines():
        if not l.strip():continue
        assert l.startswith(':') and not eof
        r=bytes.fromhex(l[1:]);assert len(r)==r[0]+5 and sum(r)%256==0
        n,a,t=r[0],int.from_bytes(r[1:3],'big'),r[3];d=r[4:4+n]
        if t==0:
            for i,v in enumerate(d):
                k=base+a+i;assert k not in out or out[k]==v;out[k]=v
        elif t==1:assert n==0;eof=True
        elif t==2:assert n==2;base=int.from_bytes(d,'big')<<4
        elif t==4:assert n==2;base=int.from_bytes(d,'big')<<16
        elif t in (3,5):assert n==4
        else:raise ValueError(t)
    assert eof;return out

def cost(op):
    # Upper per instruction, including the longer outcome of each branch.
    if op in ('call','ret','reti'):return 5
    if op=='rcall':return 4
    if op in ('cpse','sbrc','sbrs','sbic','sbis','jmp'):return 3
    if op.startswith('br') or op in ('rjmp','ld','ldd','lds','st','std','sts','push','pop','sbi','cbi','adiw','sbiw','mul','muls','mulsu','fmul','fmuls','fmulsu'):return 2
    assert op in set('adc add and andi asr bld bst clr com cp cpc cpi dec eor in inc ldi lsl lsr mov movw neg nop or ori out rol ror sbc sbci ser sub subi swap tst cli clc sec clt set bset bclr'.split()),('unexpected opcode',op)
    return 1

def analyze(z,board,summary,a73):
    files={p:z.read(board+'/'+p) for p in ('build/Repetier.ino.elf','build/Repetier.ino.hex','disassembly.txt','symbols.txt')}
    hashes={p:sha(b) for p,b in files.items()};t=summary['targets'][board]
    assert t['elf_sha256']==hashes['build/Repetier.ino.elf'] and t['image_sha256']['Repetier.ino.hex']==hashes['build/Repetier.ino.hex']
    assert all(a73['boards'][board]['hashes'][p]==hashes[p] for p in ('build/Repetier.ino.elf','build/Repetier.ino.hex','disassembly.txt'))
    flash=parse_hex(files['build/Repetier.ino.hex']);inst={};labels={}
    for l in files['disassembly.txt'].decode().splitlines():
        m=re.match(r'^([0-9a-f]+) <(.*)>:$',l)
        if m:labels[int(m[1],16)]=m[2];continue
        m=re.match(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )*[0-9a-f]{2})\s+([a-z][a-z0-9_.]*)\b(.*)$',l)
        if m:
            a=int(m[1],16);raw=bytes.fromhex(m[2]);op=m[3]
            if len(raw) in (2,4) and all(flash.get(a+i)==v for i,v in enumerate(raw)):inst[a]=(raw,op,m[4].strip())
    roots={p:next(a for a,n in labels.items() if n.startswith(p)) for p in CUTS}
    assert len(set(roots.values()))==len(roots)
    def edges(a):
        raw,op,_=inst[a];w=int.from_bytes(raw[:2],'little');n=a+len(raw)
        if op in ('ret','reti'):return [],None
        if op in ('call','jmp'):
            assert len(raw)==4 and (w&0xfe0e)==(0x940e if op=='call' else 0x940c)
            dst=2*(((w&0x01f0)<<13)|((w&1)<<16)|int.from_bytes(raw[2:4],'little'))
            return ([n],dst) if op=='call' else ([dst],None)
        if op in ('rcall','rjmp'):
            assert len(raw)==2 and (w&0xf000)==(0xd000 if op=='rcall' else 0xc000)
            dst=n+2*signed(w&0xfff,12)
            return ([n],dst) if op=='rcall' else ([dst],None)
        if op.startswith('br'):
            assert (w&0xfc00) in (0xf000,0xf400)
            return [n,n+2*signed((w>>3)&0x7f,7)],None
        if op in ('cpse','sbrc','sbrs','sbic','sbis'):return [n,n+len(inst[n][0])],None
        assert op not in ('sei','ijmp','eijmp','icall','eicall','lpm','elpm','spm','wdr','sleep','break')
        return [n],None
    cuts={};witness=[]
    for fn,rows in CUTS.items():
        start=roots[fn]
        for off,op,dst,why in rows:
            pc=start+off;assert inst[pc][1]==op,(board,fn,hex(off),inst[pc]);e,call=edges(pc);assert call is None and start+dst in e and len(e)==2
            cuts[pc]=start+dst
            witness.append({'function':fn,'offset':hex(off),'pc':hex(pc),'instruction':inst[pc][0].hex()+' '+op+' '+inst[pc][2],'selected_successor':hex(start+dst),'reason':why})
    seen=set();active=set();called=set();calls_by={};reached_cuts=set();counts={};paths={};sreg=[]
    @functools.lru_cache(None)
    def walk(pc):
        assert pc not in active,('unexpected cycle',board,hex(pc));active.add(pc);seen.add(pc)
        op=inst[pc][1];e,call=edges(pc);v=cost(op);p=[pc]
        if pc in cuts:e=[cuts[pc]];reached_cuts.add(pc)
        if op=='out' and inst[pc][2].startswith('0x3f,'):sreg.append((hex(pc),inst[pc][2]))
        if call is not None:
            assert call in roots.values(),('unexpected callee',board,hex(pc),labels.get(call,hex(call)))
            called.add(call);c,cp=walk(call);v+=c;p+=cp
        if e:
            c,cp=max((walk(b) for b in e),key=lambda x:x[0]);v+=c;p+=cp
        active.remove(pc);return v,p
    c,p=walk(roots['__vector_17'])
    assert all(a in seen for a in cuts),('unreachable reviewed cut',board,[hex(a) for a in cuts if a not in seen])
    assert all(inst[a][1]!='sei' for a in seen)
    return {'timer1_body_upper_cycles':c,'reachable_instructions':len(seen),'entry':hex(roots['__vector_17']),'hashes':hashes,'cuts':witness,'called_functions':[labels[a] for a in sorted(called)],'sreg_writes':sorted(sreg),'longest_path':[{'pc':hex(a),'instruction':inst[a][0].hex()+' '+inst[a][1]+' '+inst[a][2],'upper_cycles':cost(inst[a][1])} for a in p]}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
    result={'tested_sha':SHA,'archive_sha256':sha(a.archive.read_bytes()),'boards':{},'release_proof':False}
    with zipfile.ZipFile(a.archive) as z:
        s=json.loads(z.read('summary.json'));q=json.loads(z.read('a73-linked.json'));assert s['sha']==q['merge']==SHA and not s['failures']
        for b in BOARDS:
            row=analyze(z,b,s,q);result['boards'][b]=row;print(b,row['timer1_body_upper_cycles'],row['reachable_instructions'],row['sreg_writes'],flush=True)
    a.out.write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
