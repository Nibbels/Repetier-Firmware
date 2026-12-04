"""Isolated healthy RX-ring to G1 queue publication in the actual linked receiver.
No IRQ or asynchronous arrivals, no command dispatch or following TX retirement.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import zipfile
p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('previous',type=Path);p.add_argument('candidate',type=Path);p.add_argument('--board',default='RF2000');a=p.parse_args()
sys.path.insert(0,str(a.source.resolve()/'tools/avr-motion-diagnostics'))
from linked_motion import Image, CPU

def frame(v2,params,ext):
    flags=0x85 | params | (0x1000 if v2 else 0)
    b=bytearray(struct.pack('<H',flags))
    if v2:b.extend(struct.pack('<H',ext))
    b.extend(struct.pack('<H',1));b.extend(struct.pack('<H' if v2 else '<B',1))
    for bit in (8,16,32,64,256):
        if flags&bit:b.extend(struct.pack('<f',bit/8.))
    for i in range(11):
        if ext&(1<<i):b.extend(struct.pack('<f',i+0.125))
    u=v=0
    for byte in b:u=(u+byte)%255;v=(v+u)%255
    return b+bytes((u,v))

def run(img,data,single):
    cpu=CPU(img);cpu.sreg=128;rx=img.addr('UsbSerial::rx_');read=img.symbols['GCodeInput::readFrame()'];cpu.mem[rx:rx+len(data)]=data
    queue=next(n for n in img.symbols if '12commandQueueE.' in n)
    q=img.addr(queue);s=img.sizes[queue];counts=[]
    for n in range(1,len(data)+1) if single else (len(data),):
        start=cpu.cy;cpu.put(rx+128,n);cpu.run(read);counts.append(cpu.cy-start)
        assert cpu.get(rx+129)==n and cpu.get(q+s-1)==(n==len(data)),(n,len(data),queue,cpu.get(q+s-1))
    assert cpu.sp==0x21ff and cpu.r[1]==0 and not cpu.edges and cpu.flag(7)
    return dict(ownCycles=cpu.cy,visitCycles=counts,queueSha256=hashlib.sha256(cpu.mem[q:q+s]).hexdigest(),stackBytes=0x21ff-cpu.minsp)

kinds={'v1-XYE':(False,88,0),'v2-XYE':(True,88,0),'v2-XYZEF':(True,376,0),'v2-one-high-extra':(True,88,0x400),'v2-all-extras':(True,88,0x7ff)}
results={}
for variant, archive in [('base',a.previous),('candidate',a.candidate)]:
    image=Image(archive,a.board)
    with zipfile.ZipFile(archive) as binary:
        elf_digest=hashlib.sha256(binary.read(a.board+'/build/Repetier.ino.elf')).hexdigest()
    measures={}
    for kind,fields in kinds.items():
        raw=frame(*fields);measures[kind]={}
        for single,label in ((False,'allBuffered'),(True,'oneBytePerVisit')):measures[kind][label]=run(image,raw,single)
    results[variant]=dict(elfSha256=elf_digest,measurements=measures)
for kind in kinds:
    for label in ('allBuffered','oneBytePerVisit'):
        prev=results['base']['measurements'][kind][label];new=results['candidate']['measurements'][kind][label];assert prev['queueSha256']==new['queueSha256']
print(json.dumps(dict(board=a.board,releaseProof=False,variants=results),indent=2))
