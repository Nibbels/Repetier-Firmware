import struct
from unittest import TestCase

from joint import wait_rxstate as check


class Snapshot(TestCase):
    def setUp(self):
        self.mem = bytearray(8704)
        self.r = bytearray(32)
        self.sp = check.move.FRAME
        for address,b in (check.move.memory()|{0x168e:16,0xa9d:1}).items():
            self.mem[address] = b
        self.mem[self.sp+1:self.sp+49] = check.move.draft(True)
        self.r[14] = 1
        self.r[16:20] = struct.pack('<f',98)
        self.r[28:30] = self.sp.to_bytes(2,'little')

    def test_planner(self):
        self.assertEqual(check.entry(self.mem,self.r,self.sp),149)
        for address in check.move.memory():
            self.mem[address] ^= 1
            self.assertRaises(ValueError,check.entry,self.mem,self.r,self.sp)
            self.mem[address] ^= 1
        for slot,phase in ((16,0),(40,1),(15,1),(16,True)):
            self.assertRaises(ValueError,check.planner,self.mem,slot,phase)

    def test_frame(self):
        self.assertRaises(ValueError,check.entry,self.mem,self.r,self.sp-1)
        for i in (1,14,16,19,28,29):
            self.r[i] ^= 1
            self.assertRaises(ValueError,check.entry,self.mem,self.r,self.sp)
            self.r[i] ^= 1
        self.mem[self.sp+1:self.sp+49] = check.move.draft(False)
        self.assertRaises(ValueError,check.entry,self.mem,self.r,self.sp)

    def test_wait(self):
        report = {'retire':71696}
        meta = (check.C+71911,0xe61c,0x20f1,8,164,1,3)
        self.assertRaises(AssertionError,check.collect,report,meta,self.mem,self.r)
        self.mem[0x168b:0x1690] = bytes([0,0,17,20,3])
        self.mem[0x88:0x8a] = (32768).to_bytes(2,'little')
        self.mem[0x4ff:0x503] = (67232).to_bytes(4,'little')
        check.collect(report,meta,self.mem,self.r)
        self.assertEqual(report['timer'],[71911,32768,67232])
