"""Credit source, malformed outputs and an independent queue model."""
from collections import deque
from unittest import TestCase
from joint import wait_activecredit as p


class Credit(TestCase):
    def test_closed(self):
        tokens = [b'ok\r\n',b'wait\r\n',b'Work offset [mm]',b'Unknown',b'foo',b'\r',b'\n']
        self.assertEqual(p.closure(tokens),{b'',b'o'})
        for extra in (b'ok ',b'k',b'k ',b'ok',b'\r\nok 15\r\n'):
            self.assertRaises(ValueError,p.closure,tokens+[extra])

    def test_no_early_lf(self):
        h = p.host()
        p.emit(h,b'ok\r\nwait\r\n\r\n\r\rok 15\r\r')
        self.assertEqual((len(h.sent),h.acked),(5,[]))
        p.emit(h,b'\n')
        self.assertEqual(h.acked,[(15,h.tx_end)])
        self.assertEqual(h.sent[-1][0],20)
        self.assertRaises(AssertionError,p.emit,h,p.ACK[15])

    def test_suppressed_or_wrong(self):
        h = p.host()
        p.emit(h,b'X:1.00 '+p.ACK[15])
        self.assertEqual((h.acked,len(h.sent)),([],5))
        self.assertRaises(AssertionError,p.emit,h,p.ACK[16])
        for malformed in (b'ok 0\n',b'ok 16\n',b'ok 15 \n',b'ok 015\n',b'Resend: 15\r\n'):
            self.assertRaises(AssertionError,p.emit,p.host(),malformed)

    def test_foreign_line(self):
        # The host trusts bytes. An identical injected line wins credit
        # even before the first packet has been sent to the printer.
        h = p.host()
        p.emit(h,b'ok 15\n')
        self.assertLess(h.tx_end,h.sent[0][1])
        self.assertEqual([x[0] for x in h.acked],[15])
        self.assertEqual([x[0] for x in h.sent],list(range(15,21)))

    def test_window(self):
        h = p.host()
        for n in range(15,274):
            h.cy = max(h.cy,h.sent[n-15][2])+100000
            p.emit(h,('ok %d\r\n'%n).encode())
            self.assertEqual(len(h.sent),min(259,n-9))
            if n<=268:
                self.assertEqual(h.sent[-1][:2],(n+5,h.tx_end+640))
            size = sum(len(h.packets[i-15]) for i,t,u in h.sent if i>n)
            self.assertLessEqual(size,110)
        self.assertEqual(len(h.acked),259)

    def test_cursors(self):
        for head in range(64):
            for used in range(64):
                for size in (1,7,8,63):
                    if size+used>63:
                        continue
                    tail = (head-used)%64
                    line = deque(p.slots(tail,used))
                    for _ in range(used//2):
                        line.popleft()
                        tail = (tail+1)%64
                    line.extend(p.slots(head,size))
                    self.assertEqual(len(line),len(set(line)))
                    for index in line:
                        self.assertEqual(index,tail)
                        tail = (tail+1)%64
                    self.assertEqual(tail,(head+size)%64)
