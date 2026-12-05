#!/usr/bin/env python3
"""Relocation-only reachable AVR instruction equivalence, not a new WCET proof.

Bind prior numerical fit bounds to a second exact CI image only if every
reachable instruction is byte-identical except direct control transfer
addresses and verified scanPressure object relocations, with a bijection of
PCs, same instruction widths and CFG edges.
Verify disassembly bytes against exact application HEX, and summary / A73
artifact member digests. Fail closed on indirect control/flash access or
inconsistent PC mapping. This does not compare the enclosing caller,
interrupt timing or live ADC/thermal state.
"""
import argparse, collections, hashlib, json, re, struct, zipfile
from pathlib import Path

BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
ROOTS=('beginFit','advanceFit','append')
REF='9c06479511cd13449fba4b359ba7808600c7a7cd'
TARGET='44dc8d50902e4fa9a407a44ef7a8fd157806455e'

def sha(b): return hashlib.sha256(b).hexdigest()
def signed(x,n): return x-(1<<n) if x&(1<<(n-1)) else x

def load_hex(b):
    out={}; base=0; eof=False
    for line in b.decode('ascii').splitlines():
        if not line.strip():continue
        assert line.startswith(':') and not eof
        raw=bytes.fromhex(line[1:]); assert not sum(raw)%256 and len(raw)==raw[0]+5
        n,lo,typ=raw[0],int.from_bytes(raw[1:3],'big'),raw[3]; d=raw[4:4+n]
        if typ==0:
            for i,v in enumerate(d):
                k=base+lo+i; assert k not in out or out[k]==v; out[k]=v
        elif typ==1: assert n==0; eof=True
        elif typ==2: assert n==2; base=int.from_bytes(d,'big')<<4
        elif typ==4: assert n==2; base=int.from_bytes(d,'big')<<16
        elif typ in (3,5): assert n==4
        else: raise ValueError(typ)
    assert eof
    return out

class Image:
    def __init__(self,z,board,expected):
        summary=json.loads(z.read('summary.json')); a73=json.loads(z.read('a73-linked.json'))
        assert summary['sha']==a73['merge']==expected and not summary['failures']
        self.sha=expected; self.board=board
        target=summary['targets'][board]; proof=a73['boards'][board]; self.hashes={}
        for p in ('build/Repetier.ino.elf','build/Repetier.ino.hex','disassembly.txt','symbols.txt'):
            self.hashes[p]=sha(z.read(board+'/'+p))
        assert target['elf_sha256']==self.hashes['build/Repetier.ino.elf']
        assert target['image_sha256']['Repetier.ino.hex']==self.hashes['build/Repetier.ino.hex']
        assert all(proof['hashes'][p]==self.hashes[p] for p in ('build/Repetier.ino.elf','build/Repetier.ino.hex','disassembly.txt'))
        self.flash=load_hex(z.read(board+'/build/Repetier.ino.hex'))
        self.sram={}
        for l in z.read(board+'/symbols.txt').decode().splitlines():
            m=re.match(r'^([0-9a-f]+) ([0-9a-f]+) [bBdD] (.*)$',l)
            if m:
                start,size,name=int(m[1],16)-0x800000,int(m[2],16),m[3]
                if start>=0x200 and start+size<=0x2200:
                    for i in range(size): self.sram.setdefault(start+i,[]).append((name,i,size))
        d=z.read(board+'/disassembly.txt').decode(); self.inst={}; self.labels={}; self.roots={}
        for line in d.splitlines():
            m=re.match(r'^([0-9a-f]+) <(.*)>:$',line)
            if m:
                a,name=int(m[1],16),m[2];self.labels[a]=name
                for root in ROOTS:
                    if name.startswith('PressureMeasurement::ProbeTrace::'+root+'('):
                        assert root not in self.roots or self.roots[root]==a
                        self.roots[root]=a
                continue
            m=re.match(r'^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2} )*[0-9a-f]{2})\s+([a-z][a-z0-9_.]*)\b(.*)$',line)
            if m:
                a=int(m[1],16);raw=bytes.fromhex(m[2]);op=m[3]
                if len(raw) not in (2,4): continue
                if all(self.flash.get(a+i)==v for i,v in enumerate(raw)):
                    v=(raw,op,m[4].strip()); assert a not in self.inst or self.inst[a][0]==raw
                    self.inst[a]=v
        assert set(self.roots)==set(ROOTS),self.roots

    def owner(self,address):
        rows=[x for x in self.sram.get(address,[]) if x[0]=='Calibration::scanPressure']
        return rows[0] if len(rows)==1 else None

    def immediate(self,a):
        raw,op,args=self.inst[a]; w=int.from_bytes(raw,'little')
        assert len(raw)==2 and op in ('ldi','subi','sbci')
        return 16+((w>>4)&15), ((w>>4)&0xf0)|(w&15)

    def pointer_low(self,a):
        # Only the three explicitly reviewed consecutive 16-bit address
        # constructions: SUBI/SBCI of negative base, LDI pair, and LDI
        # scratch followed by MOV to destination pair. Validate the entire
        # address against the named scanPressure object and exact offset.
        raw,op,args=self.inst[a]; r,k=self.immediate(a)
        nxt=self.inst.get(a+2,(b'',None,'')); kind=None
        if op=='subi' and r in (26,30) and nxt[1]=='sbci':
            rr,kk=self.immediate(a+2)
            if rr==r+1:
                address=(-(k|(kk<<8)))&65535;kind='negative_base'
        elif op=='ldi' and r in (22,26) and nxt[1]=='ldi':
            rr,kk=self.immediate(a+2)
            if rr==r+1:
                address=k|(kk<<8);kind='literal_pair'
        elif op=='ldi' and r==25 and nxt[:2]==(bytes.fromhex('e92e'),'mov') and self.inst.get(a+4,(b'',None,''))[1]=='ldi' and self.inst.get(a+6,(b'',None,''))[:2]==(bytes.fromhex('f92e'),'mov'):
            rr,kk=self.immediate(a+4)
            if rr==25:
                address=k|(kk<<8);kind='scratch_to_r14_r15'
        if kind is not None and self.owner(address) is not None:
            return (kind,r,self.owner(address))
        return None

    def step(self,a):
        raw,op,args=self.inst[a]; w=int.from_bytes(raw[:2],'little'); n=a+len(raw)
        if op in ('call','jmp'):
            assert len(raw)==4 and (w&0xfe0e)==(0x940e if op=='call' else 0x940c),(hex(a),op,raw.hex())
            dst=2*(((w&0x01f0)<<13)|((w&1)<<16)|int.from_bytes(raw[2:4],'little'))
            return (op, len(raw), (w&0xfe0e)), ([dst,n] if op=='call' else [dst])
        if op in ('rcall','rjmp'):
            assert len(raw)==2 and (w&0xf000)==(0xd000 if op=='rcall' else 0xc000)
            dst=n+2*signed(w&0xfff,12)
            return (op,2,w&0xf000),([dst,n] if op=='rcall' else [dst])
        if (w&0xfc00) in (0xf000,0xf400):
            assert len(raw)==2 and op.startswith('br'),(hex(a),op,raw.hex())
            return (op,2,w&0xfc07), [n,n+2*signed((w>>3)&0x7f,7)]
        if op in ('cpse','sbrc','sbrs','sbic','sbis'):
            return (op,raw.hex()),[n,n+len(self.inst[n][0])]
        if op in ('lds','sts') and len(raw)==4:
            address=int.from_bytes(raw[2:4],'little')
            # Exact named object and offset. Only permit a direct relocated
            # load/store in the single reviewed scanPressure owner.
            owner=[x for x in self.sram.get(address,[]) if x[0]=='Calibration::scanPressure']
            if len(owner)==1:return (op,raw[:2].hex(),owner[0]),[n]
        if op in ('subi','ldi'):
            pointer=self.pointer_low(a)
            if pointer is not None:return (op,'reviewed_pointer_low',pointer),[n]
        if op in ('ret','reti'):
            assert op=='ret','IRQ return in numerical subtree'
            return (op,raw.hex()),[]
        assert op not in ('ijmp','eijmp','icall','eicall','lpm','elpm','spm','break','sleep','wdr','des','.word'),(hex(a),op)
        return (op,raw.hex()),[n]

def compare(x,y):
    todo=collections.deque((x.roots[k],y.roots[k]) for k in ROOTS)
    fwd={};rev={};root_names={};changes=collections.Counter();ops=collections.Counter();calls=set();hashrows=[]
    while todo:
        a,b=todo.popleft()
        if a in fwd or b in rev:
            assert fwd.get(a)==b and rev.get(b)==a,('nonbijective mapping',hex(a),hex(b),fwd.get(a),rev.get(b))
            continue
        fwd[a]=b;rev[b]=a
        sa,ea=x.step(a);sb,eb=y.step(b)
        assert sa==sb and len(ea)==len(eb),('instruction or edge mismatch',hex(a),hex(b),x.inst[a],y.inst[b],sa,sb,ea,eb)
        op=x.inst[a][1];ops[op]+=1
        if x.inst[a][0]!=y.inst[b][0]:changes[op]+=1
        if op in ('call','rcall','jmp','rjmp') and ea and ea[0] in x.labels and ea[0]!=a+len(x.inst[a][0]):
            calls.add((x.labels[ea[0]],y.labels.get(eb[0],hex(eb[0]))))
        hashrows.append([a,b,x.inst[a][0].hex(),y.inst[b][0].hex(),ea,eb])
        todo.extend(zip(ea,eb))
    for name in ROOTS:root_names[name]=[hex(x.roots[name]),hex(y.roots[name])]
    return {'mapped_instruction_count':len(fwd),'mapped_instruction_bytes':sum(len(x.inst[a][0]) for a in fwd),'changed_relocated_operands':dict(changes),'nonrelocation_operands_changed':0,'opcodes':dict(ops),'roots':root_names,'called_labels':sorted(calls),'mapping_sha256':sha(json.dumps(sorted(hashrows),separators=(',',':')).encode()),'reference_hashes':x.hashes,'integrated_hashes':y.hashes,'verdict':'relocation-only reachable instruction equivalence'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('reference',type=Path);p.add_argument('integrated',type=Path);p.add_argument('output',type=Path);args=p.parse_args()
    result={'reference_sha':REF,'integrated_sha':TARGET,'reference_archive_sha256':sha(args.reference.read_bytes()),'integrated_archive_sha256':sha(args.integrated.read_bytes()),'boards':{},'release_proof':False}
    with zipfile.ZipFile(args.reference) as a,zipfile.ZipFile(args.integrated) as b:
        for board in BOARDS:
            result['boards'][board]=compare(Image(a,board,REF),Image(b,board,TARGET));print(board,result['boards'][board]['mapped_instruction_count'],result['boards'][board]['changed_relocated_operands'],flush=True)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':main()
