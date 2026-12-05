#!/usr/bin/env python3
"""Relocation-equivalence of reachable fit/trace instructions on two CI images.

Checks exact flash bytes, direct control-flow bijection, widths, opcodes and
scanPressure field addresses. The three explicitly reviewed pointer idioms
may relocate 16-bit SRAM addresses; all other operands must be byte equal.
This carries a prior numerical-only bound, NOT a new enclosing service proof.
"""
import argparse, collections, json, re, zipfile
from pathlib import Path
from idle_bound import SHA, BOARDS, parse_hex, signed, sha
REF='44dc8d50902e4fa9a407a44ef7a8fd157806455e'
ROOTS=('beginFit','advanceFit','append')

class Image:
    def __init__(self,z,b,commit):
        s=json.loads(z.read('summary.json'));q=json.loads(z.read('a73-linked.json'));assert s['sha']==q['merge']==commit and not s['failures']
        self.hashes={p:sha(z.read(b+'/'+p)) for p in ('build/Repetier.ino.elf','build/Repetier.ino.hex','disassembly.txt','symbols.txt','build/sketch/PressureMeasurement.h')}
        t=s['targets'][b];assert t['elf_sha256']==self.hashes['build/Repetier.ino.elf'] and t['image_sha256']['Repetier.ino.hex']==self.hashes['build/Repetier.ino.hex']
        assert all(q['boards'][b]['hashes'][p]==self.hashes[p] for p in ('build/Repetier.ino.elf','build/Repetier.ino.hex','disassembly.txt'))
        flash=parse_hex(z.read(b+'/build/Repetier.ino.hex')); self.inst={}; self.roots={};self.labels={}
        for l in z.read(b+'/disassembly.txt').decode().splitlines():
            m=re.match(r'^([0-9a-f]+) <(.*)>:$',l)
            if m:
                a,n=int(m[1],16),m[2];self.labels[a]=n
                for r in ROOTS:
                    if n.startswith('PressureMeasurement::ProbeTrace::'+r+'('):assert r not in self.roots;self.roots[r]=a
                continue
            m=re.match(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )*[0-9a-f]{2})\s+([a-z][a-z0-9_.]*)\b(.*)$',l)
            if m:
                a=int(m[1],16);raw=bytes.fromhex(m[2]);op=m[3]
                if len(raw) in (2,4) and all(flash.get(a+i)==v for i,v in enumerate(raw)):self.inst[a]=(raw,op)
        assert set(self.roots)==set(ROOTS)
        self.base,self.size=[(int(l.split()[0],16)-0x800000,int(l.split()[1],16)) for l in z.read(b+'/symbols.txt').decode().splitlines() if l.endswith(' Calibration::scanPressure')][0]
        self.relocations={}
        # Validate both bytes of the complete pointer construction and map
        # to a field offset, not just an apparent low byte immediate.
        for a,(raw,op) in self.inst.items():
            if op not in ('ldi','subi'):continue
            r,k=self.imm(a); nxt=self.inst.get(a+2,(b'',None)); kind=None
            if op=='subi' and r in (26,30) and nxt[1]=='sbci':
                rr,kk=self.imm(a+2)
                if rr==r+1:address=(-(k|(kk<<8)))&65535;kind='negative_base';positions=(a,a+2)
            elif op=='ldi' and r in (22,26) and nxt[1]=='ldi':
                rr,kk=self.imm(a+2)
                if rr==r+1:address=k|(kk<<8);kind='literal_pair';positions=(a,a+2)
            elif op=='ldi' and r==25 and nxt==(bytes.fromhex('e92e'),'mov') and self.inst.get(a+4,(b'',None))[1]=='ldi' and self.inst.get(a+6,(b'',None))==(bytes.fromhex('f92e'),'mov'):
                rr,kk=self.imm(a+4)
                if rr==25:address=k|(kk<<8);kind='scratch_to_r14_r15';positions=(a,a+4)
            if kind is not None and self.base<=address<self.base+self.size:
                for i,p in enumerate(positions):
                    value=(kind,r,address-self.base,self.size,i);assert p not in self.relocations or self.relocations[p]==value;self.relocations[p]=value

    def imm(self,a):
        raw,op=self.inst[a];w=int.from_bytes(raw,'little');assert len(raw)==2 and op in ('ldi','subi','sbci');return 16+((w>>4)&15),((w>>4)&0xf0)|(w&15)

    def step(self,a):
        raw,op=self.inst[a];w=int.from_bytes(raw[:2],'little');n=a+len(raw)
        if op in ('call','jmp'):
            assert len(raw)==4 and (w&0xfe0e)==(0x940e if op=='call' else 0x940c)
            dst=2*(((w&0x01f0)<<13)|((w&1)<<16)|int.from_bytes(raw[2:4],'little'));return (op,4,w&0xfe0e),([dst,n] if op=='call' else [dst])
        if op in ('rcall','rjmp'):
            assert len(raw)==2 and (w&0xf000)==(0xd000 if op=='rcall' else 0xc000)
            dst=n+2*signed(w&0xfff,12);return (op,2,w&0xf000),([dst,n] if op=='rcall' else [dst])
        if op.startswith('br'):
            assert len(raw)==2 and (w&0xfc00) in (0xf000,0xf400);return (op,2,w&0xfc07),[n,n+2*signed((w>>3)&0x7f,7)]
        if op in ('cpse','sbrc','sbrs','sbic','sbis'):return (op,raw.hex()),[n,n+len(self.inst[n][0])]
        if op in ('lds','sts') and len(raw)==4:
            address=int.from_bytes(raw[2:4],'little')
            if self.base<=address<self.base+self.size:return (op,raw[:2].hex(),address-self.base,self.size),[n]
        if a in self.relocations:return (op,'reviewed_pointer_immediate',self.relocations[a]),[n]
        if op=='ret':return (op,raw.hex()),[]
        assert op not in ('reti','sei','ijmp','eijmp','icall','eicall','lpm','elpm','spm','break','sleep','wdr','des','.word'),(hex(a),op)
        return (op,raw.hex()),[n]

def compare(x,y):
    assert x.hashes['build/sketch/PressureMeasurement.h']==y.hashes['build/sketch/PressureMeasurement.h']
    todo=collections.deque((x.roots[k],y.roots[k]) for k in ROOTS);fwd={};rev={};changes=collections.Counter();mapping=[]
    while todo:
        a,b=todo.popleft()
        if a in fwd or b in rev:assert fwd.get(a)==b and rev.get(b)==a;continue
        fwd[a]=b;rev[b]=a;sa,ea=x.step(a);sb,eb=y.step(b);assert sa==sb and len(ea)==len(eb),('mismatch',hex(a),hex(b),x.inst[a],y.inst[b],sa,sb)
        if x.inst[a][0]!=y.inst[b][0]:changes[x.inst[a][1]]+=1
        mapping.append([a,b,x.inst[a][0].hex(),y.inst[b][0].hex(),ea,eb]);todo.extend(zip(ea,eb))
    return {'mapped_instruction_count':len(fwd),'changed_relocated_operands':dict(changes),'mapping_sha256':sha(json.dumps(sorted(mapping),separators=(',',':')).encode()),'reference_hashes':x.hashes,'integrated_hashes':y.hashes,'scanPressure_addresses':[hex(x.base),hex(y.base)],'source_header_equal':True}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('reference',type=Path);p.add_argument('current',type=Path);p.add_argument('out',type=Path);a=p.parse_args();rows={}
    with zipfile.ZipFile(a.reference) as z,zipfile.ZipFile(a.current) as w:
        for b in BOARDS:
            rows[b]=compare(Image(z,b,REF),Image(w,b,SHA));print(b,rows[b]['mapped_instruction_count'],rows[b]['changed_relocated_operands'],flush=True)
    a.out.write_text(json.dumps({'reference_sha':REF,'tested_sha':SHA,'reference_archive_sha256':sha(a.reference.read_bytes()),'archive_sha256':sha(a.current.read_bytes()),'boards':rows,'release_proof':False},indent=2)+'\n')
if __name__=='__main__':main()
