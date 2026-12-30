from unittest import TestCase
from unittest.mock import patch

from joint import wait_activeascii_host as a


class InitialHost(TestCase):
    def test_strict_delay_without_ack(self):
        a.methods()
        self.assertEqual(a.exercise(),dict(asciiBytes=68,n14=12,granted=5,ackRequired=False,
                                          firstGap=250641,peak=122))
        h,t = a.before_reset()
        h.output.extend(b'ok\r\n')
        a.visit(h,t)
        a.visit(h,t+240000)
        self.assertFalse(h.sent)
        a.visit(h,t+300000)
        self.assertEqual(h.sent[0],(15,t+310000,t+324080))
        self.assertEqual(h.host[0][0],t+310640)

    def test_gates(self):
        for key,value in (('commands',[1]*6),('fifo',[(0,10)]),('host',[(1,10)]),('skip',True)):
            h,t = a.before_reset()
            setattr(h,key,value)
            for u in (t,t+240001):
                a.visit(h,u)
            self.assertEqual(h.moment,0)
            self.assertFalse(h.sent)

    def test_shifted_ascii(self):
        send = a.Route.send
        def shifted(h):
            send(h)
            t,b = h.host[-1]
            h.host[-1] = (t+1,b)
        with patch.object(a.Route,'send',shifted):
            self.assertRaises(AssertionError,a.before_reset)
