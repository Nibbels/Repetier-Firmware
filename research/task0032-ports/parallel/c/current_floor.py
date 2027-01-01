"""X44 f37aed6b, healthy V1 N58/N59. Arguments: #3006.zip #1442.zip."""
from contextlib import ExitStack
from hashlib import file_digest
from pathlib import Path
import sys
from unittest.mock import patch

from . import binary_floor as base

p = base.binary.parser
PINS = ('5c63b1ab2d6d10b99a39122e63323c592317d1f545710575fd069aeb44bb58bb',
        'ac7baf6c9d77d18abad124a93729c54c1a6356860be0fe0f2673af9587809c73')


def observe(stack,img):
    """Move only Python observer addresses. Restore every binding on exit."""
    def bind(module,**kwargs):
        stack.enter_context(patch.multiple(module,**kwargs))

    def move(fn,addresses):
        code = fn.__code__
        assert addresses.keys() <= set(code.co_consts)
        const = tuple(addresses.get(k,k) for k in code.co_consts)
        stack.callback(setattr,fn,'__code__',code)
        fn.__code__ = code.replace(co_consts=const)

    d = img.symbols['GCodeInput::readFrame()']-p.gap.READ
    assert d==0x1d878 and img.symbols['millis']==0x1001c
    assert img.symbols['(anonymous namespace)::stageAck(unsigned long)']==0x77a2
    assert img.addr('UsbSerial::rx_')==0x52e and img.addr('UsbSerial::tx_')==0x632
    writes = {pc for pc,(_,op,args,_) in img.code.items()
              if op=='sts' and args[0]=='0x0728'}
    assert len(writes)==len(p.d.WRITES)==12
    bind(p.gap,STORE=p.gap.STORE+d,READ=p.gap.READ+d,PUMP=p.gap.PUMP+d)
    bind(p.d,REQUEST=p.d.REQUEST+d,STAGE=0x77a2,WRITES=writes,ACK=0x4f8,PHASE=0x728,NOW=0x4b1)
    bind(p.loss,LOSS=0x631)
    bind(p,BYTE=p.BYTE+d,MORE=p.MORE+d,END=p.END+d,ACK={a+8 for a in p.ACK},
         **{k:getattr(p,k)+8 for k in ('F','Q','MODE','ADMIT','JOB','TERM','SLOT','COUNT')})
    move(p.Registers.__setitem__,{0x8b54:0x1001c,0x8b58:0x10020,0x8b64:0x1002c,
                                  0x8b68:0x10030,0x36e6c:0x77da})
    move(p.Byte.read,{0x4df:0x4e7,0x4e2:0x4ea,0x8b54:0x1001c})
    move(p.Byte.write,{0x8b68:0x10030})
    move(p.Byte.step,{0x523:0x52b})
    move(base.binary.Capture.write,{0x102a0:0x2db18,0x36e68:0x77d6})
    bind(base,RX_BUFFER=0x52e,HEAD=0x62e,TAIL=0x62f)
    move(base.receiver,{0x629:0x631})
    move(base.Healthy.read,{0x29f84:0x339ae})
    move(base.Healthy.write,{0x29fd0:0x339fa})


class Take(p.gap.boot.boot_cpu()):
    def boundary(self,pc):
        if pc==p.BYTE:
            raise p.Stop


def consume(img):
    # Before HEAD includes this byte the consumer would see an empty ring
    # at this TAIL. Extra bytes behind it don't affect the != comparison.
    assert img.code[0x2cec0][:3]==(4,'lds',('r25','0x062E'))
    for tail in range(256):
        for marker in (0,255):
            cpu = Take(img)
            cpu.r[24] = tail
            cpu.put(base.HEAD,tail+1)
            cpu.put(base.TAIL,tail)
            cpu.put(base.RX_BUFFER+tail,tail^0xaa)
            cpu.put(0x4d2,marker)
            try:
                cpu.run(0x2cec0)
            except p.Stop:
                pass
            assert cpu.pc==p.BYTE and cpu.r[22]==tail^0xaa
            assert cpu.get(base.TAIL)==(tail+1)%256
            assert cpu.cy==(21 if marker else 19)
    return 19


class Reply(p.gap.boot.boot_cpu()):
    def boundary(self,pc):
        if pc==0x33a58:  # After TX head publication
            raise p.Stop

    def read(self,addr):
        if addr in (0x672,0x673):
            self.samples.append((addr,self.pc))
        return super().read(addr)


def publication(img,n):
    assert img.code[0x2dcf4][:3]==(4,'call',('0x2cd24',))
    assert img.code[0x33a54][:3]==(4,'sts',('0x0672','r25'))
    costs = set()
    for head in range(64):
        for used in (0,56):  # Empty and exactly seven free
            cpu = Reply(img)
            cpu.samples = []
            cpu.sreg = 128
            cpu.pushreturn(0x2dcf8)
            cpu.sp -= 16+71  # readFrame saved registers and local frame
            cpu.setpair(28,cpu.sp)
            cpu.put(p.d.ACK-4,n,4)
            cpu.put(p.d.ACK,1)
            cpu.put(0x672,head)
            cpu.put(0x673,(head-used)%64)
            try:
                cpu.run(p.END)
            except p.Stop:
                pass
            assert cpu.pc==0x33a58 and cpu.get(0x672)==(head+7)%64
            assert cpu.get(p.d.ACK)==1 and cpu.get(0x52c,2)==7
            assert cpu.samples==[(0x672,0x33a12),(0x673,0x33a16),(0x672,0x33a38)]
            assert bytes(cpu.get(0x632+(head+j)%64) for j in range(7))==b'ok %d\r\n'%n
            costs.add(cpu.cy)
    cost, = costs
    return cost


class First(p.gap.boot.linked.CPU):
    def write(self,addr,value):
        if addr==0xc6:
            assert self.pc==0x3396a and value==ord('o')
            self.first = self.cy
        super().write(addr,value)


def transmit(img):
    assert [pc for pc,(_,op,args,_) in img.code.items()
            if op=='sts' and args[0]=='0x00C6']==[0x33966]
    times = set()
    for tail in range(64):
        cpu = First(img)
        cpu.put(0x632+tail,ord('o'))
        cpu.put(0x672,(tail+7)%64)
        cpu.put(0x673,tail)
        cpu.cy = 5
        cpu.run(26*4)
        assert cpu.get(0x673)==(tail+1)%64
        times.add(cpu.first)
    ticks, = times
    assert ticks==42
    return ticks


def check(path,pin):
    with path.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest()==pin
    img = p.gap.boot.linked.Image(path,'RF2000-X44')
    packets = {n:s for n,s in base.profile().items() if n in (58,59)}
    with ExitStack() as stack:
        observe(stack,img)
        base.receiver(img)
        rows = base.binary.check(img,packets)
        bounds = base.minimums(rows,packets)
        take,first = consume(img),transmit(img)
        result = {}
        for n in packets:
            wire,fifo,stage,_ = bounds[n]
            end = min(r[6] for r in rows if r[0]==n and len(r)==7)
            after = publication(img,n)
            pub = wire+base.RX_CYCLES+take+end+after
            result[n] = (wire,fifo+take,stage+take,pub,pub+first,pub+first+7*base.FRAME)
        assert result=={58:(4480,5493,5555,6380,6422,10902),
                        59:(16640,17810,17872,18709,18751,23231)}
        print(path.name,result,'records',len(rows),flush=True)
        return rows,result


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    a,b = (check(Path(path),pin) for path,pin in zip(sys.argv[1:],PINS,strict=True))
    assert a==b
    lf = {m:max(a[1][58][-1]+(m+7)*base.FRAME,a[1][59][-1]) for m in (0,76,77,84)}
    assert lf[76]==64022<=64639<64662==lf[77]
    print('LF59 minimum',lf,'conditional=True releaseProof=False')
