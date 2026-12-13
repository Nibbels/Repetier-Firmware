"""Measure two linked call paths, including the actual AVR divide and masks."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

from policies import ROOT, POLICIES
sys.dont_write_bytecode=True
sys.path.insert(0,str(ROOT/'tools/avr-motion-diagnostics'))
from linked_motion import Image, CPU

ARCHIVE='d8cab5820964926fd2a0ff032f888229384525f4b15fb7b35af10dc5f94f3077'
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')
SUPPLY='(anonymous namespace)::supply'


class Probe(CPU):
    def __init__(self,img,pending):
        super().__init__(img)
        self.sreg=128
        self.symput('(anonymous namespace)::elapsedMs',128,4)
        self.symput('(anonymous namespace)::remainder',0)
        self.put(0x46,7)  # TCNT0
        self.put(0x35,pending)  # TIFR0
        self.masks=[]
        self.tov=pending

    def irqchange(self,old):
        super().irqchange(old)
        if not old and self.flag(7):
            self.masks.append(self.cy-self.irqstart)

    def verify(self,clock):
        expected=[9] if clock=='millis' else [21 if self.tov else 17]
        if clock=='millis' and any(name=='micros' for name,_ in self.calls):
            expected.append(21 if self.tov else 17)
        assert self.flag(7) and self.masks==expected and self.r[1]==0 and not self.edges, self.masks

    def slice(self,start,end,clock):
        # A sentinel *after* the selected path consumes only the interpreter's
        # synthetic return. Do not count it as code executed in the slice.
        code=self.img.code
        original=code[end]
        code[end]=(2,'ret',(),'')
        try:
            self.run(start,2000)
        finally:
            code[end]=original
        self.verify(clock)
        assert self.calls[0]==(clock,5) and self.hit['ret']>=2
        return self.cy-5


def measure(img,p,exhaustive):
    endpoint=p=='endpoints'
    fine=p=='fine'
    countOff=11 if endpoint else 9
    window=16 if p=='wide' else 8
    clock='micros' if fine else 'millis'
    s=img.addr(SUPPLY)
    assert img.sizes[SUPPLY]==countOff+2+fine
    pc=sorted(img.code)
    def accesses(op,off):
        ix=int(op=='lds')
        return [i for i,k in enumerate(pc) if img.code[k][1]==op and int(img.code[k][2][ix],0)==s+off]
    def previous_call(i):
        j=next(j for j in range(i-1,i-85,-1) if img.code[pc[j]][1]=='call')
        assert int(img.code[pc[j]][2][0],0)==img.symbols[clock]
        return pc[j]
    # The prepare span ends at the occupancy-dependent bias (before CPI q,14).
    # Record runs through the last publication of now to supply.last.
    prepare=accesses('lds',countOff)[0]
    prep_start=previous_call(prepare)
    step_read=accesses('lds',6)[0]
    record_start=previous_call(step_read)
    assert pc[prepare]<record_start<pc[step_read]
    prep_end=next(k for k in pc[prepare:prepare+65] if img.code[k][1]=='cpi'
                  and int(img.code[k][2][1],0)==14)
    end,=accesses('sts',3)
    record_end=pc[end+1]
    add=img.code[pc[step_read+2]]
    assert add[1]=='add'
    reg=int(add[2][1][1:])
    assert reg<18 and reg%2==0
    for pending in (0,1):
        now=128028+pending*1024 if fine else 128
        for routine,expected in [('millis',128),('micros',128028+pending*1024)]:
            c=Probe(img,pending)
            assert c.run(img.symbols[routine])==expected
            c.verify(routine)
            if routine=='millis':
                assert c.cy==16
            else:
                assert c.cy==(101 if pending else 96)
        if pending and not (fine or endpoint):
            continue
        def ready(count,total,ms,prior,n=8,gap=1):
            c=Probe(img,pending)
            c.put(s,now-gap*(1000 if fine else 1),4)
            c.put(s+4,prior,2)
            c.put(s+6,total-n,2)
            if endpoint:
                c.put(s+8,(128028+pending*1024-ms*1000)//4,2)
            c.put(s+countOff,count)
            c.put(s+countOff+1,(ms-gap)*(250 if fine else 1),1+fine)
            return c
        c=ready(4,32,8,4000)
        c.setpair(28,0x1e00)
        c.put(0x1e01,0x1f00,2)
        c.put(0x1e03,8,4)
        prep=c.slice(prep_start,prep_end,clock)
        assert c.pair(2)==4000
        def append(count,total,ms,prior=4000,n=8,gap=1):
            c=ready(count,total,ms,prior,n,gap)
            c.setpair(reg,n)
            cycles=c.slice(record_start,record_end,clock)
            assert c.get(s,4)==now
            if endpoint:
                assert len(c.masks)==1+(count==window)
            if count==window:
                rate=min(31250,total*1000//ms) if ms>=window//2 else 0
                expected=prior+int((rate-prior)/4) if rate and prior else rate
                assert (c.get(s+4,2),c.get(s+6,2),c.get(s+countOff),c.get(s+countOff+1,1+fine))==(expected,0,1,0)
                if rate:
                    div='__udivmodhi4' if p=='exact' or (p=='fast' and total<=65) else '__udivmodsi4'
                    assert any(name==div for name,_ in c.calls), c.calls
            else:
                assert (c.get(s+6,2),c.get(s+countOff))==(total,count+1)
            return cycles
        middle=append(4,32,8)
        sums=(44,61,64,65,66,128,256)
        sampled=[append(window,k,15) for k in sums]
        for ms in (window//2-1,window//2,window*8):
            for steps in (window*2,window*32):
                for prior in (0,31250):
                    append(window,steps,ms,prior,steps//window,ms//window)
        if exhaustive:
            assert p in ('stock','fast','exact')
            for total in range(16,257):
                for ms in range(65):
                    append(window,total,ms,0,total//8,ms//8)
            print(img.board,p,'15665 linked samples passed')
        print(img.board,p,'pending',pending,'prepare',prep,'middle',middle,
              'sample',sampled,'per G1 at 64',prep+middle+(sampled[2]-middle)/window,
              'masked sample G1',2*sum(c.masks)+((21 if pending else 17) if endpoint else 0),
              'max',(21 if pending else 17) if endpoint else max(c.masks))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path,help='Canonical zip or native output directory')
    parser.add_argument('policy',choices=POLICIES)
    parser.add_argument('--exhaustive',action='store_true')
    parser.add_argument('--board',choices=BOARDS)
    args=parser.parse_args()
    src=args.source
    if src.is_file():
        assert args.policy=='stock' and hashlib.sha256(src.read_bytes()).hexdigest()==ARCHIVE
        with zipfile.ZipFile(src) as z:
            assert json.loads(z.read('summary.json'))['sha']=='f1895773b9d61255afc4535dc4945d5165905d59'
    for b in [args.board] if args.board else BOARDS:
        if src.is_dir():
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,'w') as z:
                for name in ('symbols.txt','disassembly.txt','build/Repetier.ino.hex'):
                    z.write(src/b/name,b+'/'+name)
        else:
            buf=src
        measure(Image(buf,b),args.policy,args.exhaustive)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    main()
