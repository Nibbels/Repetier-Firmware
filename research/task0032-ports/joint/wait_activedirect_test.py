"""X44 #2995, independent controls for queued foreground shutdown."""
import struct
from unittest import TestCase
from unittest.mock import patch

from joint import wait_activedirect as d


class ActiveDirect(TestCase):
    def test_v2_suffix(self):
        packets = d.job.binary.packets()
        d.suffix(packets)
        self.assertRaises(ValueError,d.suffix,packets[:-1])
        for i in (-3,-2,-1):
            for m in (109,116,140,190):
                other = list(packets)
                # Change the M command *and* recalculate both check bytes.
                frame = bytearray(other[i][:-2])
                struct.pack_into('<H',frame,6,m)
                other[i] = d.job.binary.encoded(bytes(frame))
                self.assertRaises(ValueError,d.suffix,other)
        self.assertRaises(ValueError,d.suffix,packets[:-1]+[packets[-1][:-1]+b'\0'])

    def test_linked_selection_arithmetic(self):
        # A two-byte compare, with a clobbered low-byte temporary.
        # 400 has low byte 144, larger than every other reviewed code.
        start = 0xafb8
        ins = [('ldi','r20, 0x90'),('cp','r14, r20'),('ldi','r20, 0x01'),
               ('cpc','r15, r20'),('brne','.+2'),('rjmp','.+2'),('rjmp','.+2')]
        g = {start+i*2:{start+i*2+2} for i in range(4)}
        g.update({start+8:{start+10,start+12},start+10:{0xb346},start+12:{0xbf44}})
        op = lambda p:ins[(p-start)//2]
        self.assertEqual(d.dispatch(op,g,400),0xb346)
        self.assertEqual(d.dispatch(op,g,116),0xbf44)
        ins[0] = ('ldi','r20, 0x91')
        self.assertEqual(d.dispatch(op,g,400),0xbf44)
        for bad in (True,400.,-1,999):
            self.assertRaises(ValueError,d.dispatch,op,g,bad)

    def test_heatwait_routes(self):
        events = {0x15700,0x321fa,0x33322,0x2bd1c,0x2bd2e}
        steady = {0x15da2,0x321f2,0x32cdc,0x33320}
        g = {p:{0x2b050} for p in events}
        g.update({p:set() for p in steady|{0x2b050}})
        g[d.marker.PUMP] = events|steady
        graph = None,g,None,{}
        self.assertEqual(d.heatwait(graph)['f1ByLoss'],[783,754,730])
        for p in events:
            g[p] = set()
            self.assertRaises(AssertionError,d.heatwait,graph)
            g[p] = {0x2b050}
        g[d.marker.PUMP].add(0x2b050)
        self.assertRaises(AssertionError,d.heatwait,graph)

    def test_transport_boundaries(self):
        # Recheck the relaxed floor with both enumerators, with A off
        # and a terminal Timer1, including a tie on the first opening.
        for tail,third in ((483,1280),(487,1282),(501,1296)):
            row = d.deadline(tail)
            self.assertEqual(row['third'],third)
            m = 84+tail+677
            self.assertEqual(row['timer'],m+1)
            slots = tuple(m+k for k in (0,1,2,7,9,11,12,17))
            for search in (d.cut.term.orders,d.cut.term.prefixes):
                self.assertFalse(search(slots,m+1,third-1280)[0])
                self.assertTrue(search(slots,m,third-1280)[0])
                if third>1280:
                    self.assertTrue(search(slots,m+1,third-1281)[0])
            self.assertEqual(row['counter']+m+1+4,3000)
            self.assertEqual(row['agePlusCounter']+m+1+4,6002)
            for x in range(1,85):
                self.assertEqual(x+1280>=third,m+33<x+1280)
        for bad in (True,483.,482,488):
            self.assertRaises(ValueError,d.deadline,bad)

    def test_do_not_mix_fees(self):
        profile = dict(longCallers=['0x711a'],bedZero=True,f1=677)
        for change in (dict(longCallers=['0xbfac']),dict(bedZero=False),dict(f1=675)):
            self.assertRaises(AssertionError,d.timing,profile|change)
        with patch.object(d.cut.term,'TICKS',175):
            self.assertRaises(AssertionError,d.deadline,483)
