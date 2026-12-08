#!/usr/bin/env python3
"""Independent site/bit/phase regression of the observer, not CPU execution.

Use the original #2553 canonical artifact. Compare disassembly bytes with
ELF .text, then drive the exact production-independent observer on each
reviewed board layout. No synthetic results substitute for the linked replay.
"""
import argparse
import hashlib
from pathlib import Path
import re
import struct
import sys
from types import SimpleNamespace
import zipfile

sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'tools/task0032'))
from mesh_lcd_gpio import PanelLcd

DIGEST='b03d01a3f67fd1966125b9ca85f18cdc37a869a39d4cbf7b74dc86f74cfe99c6'
BOARDS=('RF1000','RF2000','RF2000v2','RF2000-X44')

class CPU:
    def __init__(self,img):
        self.img=img;self.mem=bytearray(0x2200);self.r=[0]*32;self.i=True
    def flag(self,x):
        assert x==7
        return self.i

def image(board,z):
    symbols={}
    for l in z.read(board+'/symbols.txt').decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]+) ([0-9a-f]+) [tT] (lcdWrite(?:Byte|Nibble)\(.+)',l)
        if m:symbols[m[3]]=(int(m[1],16),int(m[2],16))
    assert len(symbols)==2
    elf=z.read(board+'/build/Repetier.ino.elf')
    assert elf[:6]==b'\x7fELF\x01\x01'
    shoff=struct.unpack_from('<I',elf,32)[0]
    entsz,num,nidx=struct.unpack_from('<HHH',elf,46)
    sections=[struct.unpack_from('<10I',elf,shoff+i*entsz) for i in range(num)]
    shstr=sections[nidx];names=elf[shstr[4]:shstr[4]+shstr[5]]
    def name(sh):return names[sh[0]:names.index(b'\0',sh[0])]
    text,=[s for s in sections if name(s)==b'.text']
    assert text[3]==0
    flash=elf[text[4]:text[4]+text[5]]
    code={}
    for l in z.read(board+'/disassembly.txt').decode().splitlines():
        m=re.match(r'\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)([a-z]+)\s*(.*)',l)
        if not m:continue
        pc=int(m[1],16)
        if not any(a<=pc<a+n for a,n in symbols.values()):continue
        raw=bytes.fromhex(m[2])
        assert flash[pc:pc+len(raw)]==raw
        code[pc]=(len(raw),m[3],tuple(s.strip() for s in m[4].split(';')[0].strip().split(',')),None)
    return SimpleNamespace(board=board,symbols={k:v[0] for k,v in symbols.items()},code=code)

def write(lcd,pin,bit,cycle,mutation=None):
    c=lcd.c;addr,mask=lcd.pins[pin]
    sites=[pc for pc,(p,m) in lcd.sites.items() if p==pin]
    if pin=='en':pc=sites[0] if bit else sites[-1]
    elif len(sites)==2:pc=next(pc for pc in sites if c.img.code[pc][1]==('sbi' if bit else 'cbi'))
    else:pc,=sites
    c.i=not lcd.sites[pc][1]
    v=(c.mem[addr]&~mask)|(mask if bit else 0)
    if mutation=='other':v^=128
    elif mutation=='unmasked':c.i=True
    elif mutation=='address':addr+=1
    elif mutation=='bit':v^=mask
    elif mutation=='pc':pc+=1
    ok=lcd.write(addr,v,cycle,pc)
    if mutation=='pc':
        assert not ok
        return
    assert ok
    c.mem[addr]=v

def emit(lcd,value,rs,start):
    c=lcd.c;c.i=True;c.r[24]=value;c.r[22]=rs;lcd.boundary(lcd.byte,start)
    cycle=start+5120;write(lcd,'rs',rs,cycle)
    for shift in (4,0):
        c.r[24]=(value>>shift)&15;c.i=True;lcd.boundary(lcd.nibble,cycle+1)
        for b in range(4):
            cycle+=4;write(lcd,'d'+str(4+b),(value>>(shift+b))&1,cycle)
        cycle+=4;write(lcd,'en',1,cycle);cycle+=8;write(lcd,'en',0,cycle)
    return cycle

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);args=p.parse_args()
    with args.archive.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==DIGEST
    with zipfile.ZipFile(args.archive) as z:
        for b in BOARDS:
            img=image(b,z);lcd=PanelLcd(CPU(img));t=0
            for rs in (0,1):
                for v in range(0 if rs else 128,256):t=emit(lcd,v,rs,t+1)
            assert len(lcd.report()['bytes'])==384
            n=0
            for mutation in ('other','unmasked','address','bit'):
                l=PanelLcd(CPU(img));l.c.r[24]=0x80;l.c.r[22]=0;l.boundary(l.byte,0)
                try:write(l,'rs',0,5120,mutation)
                except AssertionError:n+=1
                else:raise AssertionError(mutation)
            assert n==4
            l=PanelLcd(CPU(img));l.c.r[24]=0x80;l.c.r[22]=0;l.boundary(l.byte,0);write(l,'rs',0,5120,'pc')
            print(b,len(lcd.sites),'exact linked sites, 384 synthetic bytes, 5 negative controls PASS')

if __name__=='__main__':main()
