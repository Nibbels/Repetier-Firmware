from unittest import TestCase

from joint import wait_packet as w


class Packet(TestCase):
    def test_orders(self):
        for inputs,first,tie in (((0,1),1319,7),((0,3),1332,20),((1,3),1343,31)):
            self.assertEqual(w.timing(*inputs),(first,tie))
            self.assertEqual(w.pkt.credit(tie-1)[1],641-tie)
            for x in range(1,75):
                for event in (False,True):
                    kind = w.pkt.overlap.classify(first,x,event)
                    self.assertEqual(kind=='dropped',x<tie or x==tie and event)
                    self.assertEqual(kind=='strict',x>tie+32)
        for args in ((1,1),(1,0),(0,0),(0,2),(2,3)):
            self.assertRaises(ValueError,w.timing,*args)

    def test_queue(self):
        self.assertEqual(len(w.QUEUED),66)
        for i in range(3):
            part = w.QUEUED[22*i:22*(i+1)]
            self.assertEqual(int.from_bytes(part[4:6],'little'),18+i)
            body = part[:-2]
            self.assertEqual(part[-2:],bytes((sum(body)%255,
                             sum((20-i)*x for i,x in enumerate(body))%255)))

    def test_both_rings(self):
        for start in (0,134,188,255):
            cpu = object.__new__(w.Queue)
            cpu.rx_tail = start
            data = w.QUEUED+w.pkt.PACKET[:3]
            view = {0x526+((i+start)&255):b for i,b in enumerate(data)}
            view.update({0x626:(start+len(data))&255,0x627:start})
            cpu.get = view.__getitem__
            cpu.verify_ring(w.pkt.PACKET[:3])
            for a in list(view):
                view[a] ^= 1
                self.assertRaises(AssertionError,cpu.verify_ring,w.pkt.PACKET[:3])
                view[a] ^= 1
