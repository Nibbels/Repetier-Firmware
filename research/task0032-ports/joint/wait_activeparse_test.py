"""Independent field layout, all cut positions and failed dependency guards."""
import struct
from types import SimpleNamespace
from unittest import TestCase
from joint import wait_activeparse as p


class Parse(TestCase):
    def test_packets(self):
        for line,data in enumerate(p.gap.PACKETS,15):
            a = b = 0
            for x in data[:-2]:
                a = (a+x)%255
                b = (b+a)%255
            self.assertEqual(bytes([a,b]),data[-2:])
            want = {}
            def field(start,fmt,*args):
                for i,x in enumerate(struct.pack('<'+fmt,*args)):
                    want[start+i] = x
            if line<=270:
                field(0,'HHH',0x11cd,0,line)
                field(8,'Hf',1,(line-14)/5)
                field(22,'ff',(line-14)/80,5880)
            else:
                field(0,'HHHH',0x1483 if line==273 else 0x1083,0,line,(400,114,104)[line-271])
                if line==273:
                    field(30,'i',0)
            self.assertEqual(p.fields(data),want)
        self.assertEqual(line,273)
        self.assertRaises(ValueError,p.fields,bytes(11))

    def test_splits(self):
        # Every nonempty contiguous piece reaches its next split or
        # packet end with positive visit budget. Cuts are independent.
        bits = 0
        for data in p.gap.PACKETS:
            size = len(data)
            ways = [1]+[0]*size
            for start in range(size):
                for end in range(start+1,size+1):
                    self.assertGreater(127-(end-start),0)
                    ways[end] += ways[start]
            self.assertEqual(ways[-1],2**(size-1))
            bits += size-1
        self.assertEqual(bits,5407)

    def test_registers(self):
        cpu = SimpleNamespace(at=p.BYTE,op='mov',relative=False,sp=p.BASE,saved={})
        regs = p.Registers(cpu,123)
        self.assertEqual(regs[22],123)
        self.assertRaises(AssertionError,lambda:regs[16])
        self.assertRaises(AssertionError,lambda:regs[14:17])
        self.assertRaises(AssertionError,lambda:regs[28])
        regs[16] = 9
        self.assertEqual(regs[14:17],bytes([0,0,9]))
        cpu.op = 'push'
        y = regs[28]
        cpu.op = 'ldi'
        regs[28] = 1
        cpu.op = 'pop'
        regs[28] = y
        self.assertRaises(AssertionError,lambda:regs[28])
        cpu.at,cpu.op = 0x8b58,'lds'
        regs[22] = 42
        self.assertRaises(AssertionError,lambda:regs[22])
        cpu.at,cpu.op = 0x36e6c,'sts'
        self.assertEqual(regs[22],42)

    def test_opaque_flags_and_memory(self):
        cpu = p.Byte(SimpleNamespace(initial=bytearray(0x2200)))
        cpu.at,cpu.flags,cpu.relative = p.BYTE,{7},True
        cpu.setflag(0,1)
        self.assertRaises(AssertionError,cpu.flag,0)
        cpu.relative = False
        cpu.setflag(0,1)
        self.assertEqual(cpu.flag(0),1)
        cpu.inputs,cpu.written = {p.F},set()
        self.assertEqual(cpu.read(p.F),0)
        for addr in (p.F+5,p.Q,p.gap.RX_HEAD,p.BASE+1):
            self.assertRaises(AssertionError,cpu.read,addr)
        cpu.written.add(p.BASE+1)
        cpu.r = p.Registers(cpu,0)
        cpu.op = 'ldd'
        self.assertEqual(cpu.read(p.BASE+1),0)
        self.assertRaises(AssertionError,cpu.ptr,'Y+72')
