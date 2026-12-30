import json
import struct
from unittest import TestCase

from joint import wait_rxfirstrevoke as p


class Revocation(TestCase):
    @staticmethod
    def cut():
        mem = bytearray(8704)
        mem[p.fg.SIGN] = 128
        mem[p.nxt.COUNT] = 1
        mem[0x89a:0x89c] = b'\xa1\x02'
        mem[0x2c4:0x2cc] = struct.pack('<ff',190,210)
        return mem

    def test_hotend(self):
        mem = self.cut()
        self.assertEqual(p.fields(mem)['current'],190)
        for temp,target in ((208,210),(210,210),(190,0),(190,191),(float('nan'),210)):
            mem[0x2c4:0x2cc] = struct.pack('<ff',temp,target)
            self.assertRaises(ValueError,p.fields,mem)

    def test_other_state(self):
        for addr in (p.fg.SIGN,p.fg.UNUSED,p.nxt.COUNT,p.fg.stop.FEATURE,0x89a,0x89b):
            mem = self.cut()
            mem[addr] ^= 1
            self.assertRaises(ValueError,p.fields,mem)
        self.assertRaises(ValueError,p.fields,self.cut()[:-1])

    def test_projection(self):
        row = p.fields(self.cut())
        line = ('WAIT_RXREVOKECUT '+json.dumps(row,sort_keys=True)+'\n').encode()
        got,prior = p.window(line)
        self.assertEqual(got,row)
        self.assertEqual(p.nxt.window(prior),{k:v for k,v in row.items() if k not in ('current','target')})
        self.assertRaises(ValueError,p.window,line.replace(b'190',b'208'))
        self.assertRaises(ValueError,p.window,line[:-1])
        self.assertRaises(ValueError,p.window,prior)

    def test_aggregate(self):
        # The 7th opening is set outside the planner.
        self.assertEqual(p.CURVE[:6],p.PLANNER[:6])
        self.assertGreater(p.CURVE[6],p.PLANNER[6])
        self.assertNotIn(0x93b2,p.GATES)
        self.assertEqual(p.GATES[0x93b8],0x93ba)
        self.assertFalse(p.GATES.keys()&p.fg.GATES.keys())

