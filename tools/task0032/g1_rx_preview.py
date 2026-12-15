"""Measure standalone preview CPU cost in the linked image.

A full command FIFO is a warm precondition. The snapshot is already
received, and no IRQ or host delay is charged. Stop at emergencyStop entry.
"""
from pathlib import Path
import sys,json,hashlib
from zipfile import ZipFile

def checked(blob):
    a=b=0
    for v in blob:
        a=(a+v)%255
        b=(b+a)%255
    return blob+bytes([a,b])

def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    d,archive,evidence=map(Path,sys.argv[1:4])
    sys.path.insert(0,str((d/'tools/task0032').resolve()))
    from g1_stream_linked import load_inputs
    from g1_ratio_matrix import SHA,DIGEST
    from foreground_fixture import prepare_image,ram_symbol
    from command_foreground import QUEUE_COUNT_OFFSET
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==DIGEST
    mod,img,meta,*_=load_inputs(evidence,archive,'RF2000')
    assert meta['sha']==SHA
    img=prepare_image(mod,img)
    size=img.sizes['UsbSerial::rx_']-2
    assert size in (128,256)
    base=img.addr('UsbSerial::rx_')
    service=img.symbols['GCodeInput::serviceEmergencyInput()']
    emergency=img.symbols['Commands::emergencyStop()']
    command=img.addr(ram_symbol(img,'commandQueue'))+QUEUE_COUNT_OFFSET
    class Entered(Exception):
        pass
    def one(pattern,stop,head,n):
        c=mod.CPU(img)
        c.mem[command]=2
        npre=n-len(stop)
        assert npre>0
        data=b'\n'*(npre%len(pattern))+pattern*(npre//len(pattern))+stop
        assert len(data)==n
        tail=(head-n)%size
        for i,v in enumerate(data):
            c.mem[base+(tail+i)%size]=v
        c.mem[base+size+1]=tail
        c.mem[base+size]=(head-1)%size
        orig=c.boundary
        def see(pc):
            if pc==emergency:
                assert not c.flag(7)
                raise Entered
            orig(pc)
        c.boundary=see
        c.sreg=128
        c.run(service,limit=250000)
        prefix=c.cy
        assert c.sp==0x21ff and not c.return_stack
        c.mem[base+size]=head
        frozen=bytes(c.mem[base:base+size+2])
        c.cy=0
        try:
            c.run(service,limit=250000)
        except Entered:
            assert c.mem[command]==2 and bytes(c.mem[base:base+size+2])==frozen
            return dict(size=size,used=n,head=head,pattern=pattern.decode().strip(),prefix=prefix,cycles=c.cy)
        raise AssertionError((size,head,n,pattern,stop))
    out=[]
    for n in sorted(set([127,size-2,size-1])):
        for head in (0,size-2,size-1):
            for pattern in (b'\n',b'M105\n',b'G1\n',b'M117 M112\n'):
                for mode,stop in [('ascii',b'M112\n'),('v1',checked(bytes([130,0,112]))),
                                  ('v2',checked(bytes([130,16,0,0,112,0])))]:
                    out.append(dict(mode=mode,**one(pattern,stop,head,n)))
    print(json.dumps(dict(sha=SHA,elf=meta['targets']['RF2000']['elf_sha256'],rows=out)))
if __name__=='__main__':
    main()
