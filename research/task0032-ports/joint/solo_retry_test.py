from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from joint import solo_host_frames,solo_retry


def at_error(n):
    packets=solo_host_frames.make('resend' if n==48 else 'buffer')[1]
    return SimpleNamespace(limit=5,acked=packets[:n-15],sent=packets[:n-10],
                           packets=packets,host=[],ready_next=1000,tx_end=2000,
                           output=b'Resend:%d\r\nok\r'%n)


class Resync(TestCase):
    @patch.object(solo_retry.Print,'write')
    def test_credit(self,uart):
        for n in (48,91):
            cpu=at_error(n)
            start=274000
            t=solo_retry.response(cpu,0xc6,10,n)
            self.assertEqual(t,[2000,start,start+159*640])
            uart.assert_called_with(cpu,0xc6,10)
            original=bytes(64)+b''.join(cpu.sent[-5:])
            self.assertEqual([(start+j*640,b) for j,b in enumerate(original,1)],cpu.host)
            self.assertEqual(len(cpu.sent)-len(cpu.acked),5)
            self.assertEqual(cpu.ready_next,t[-1])

    @patch.object(solo_retry.Print,'write')
    def test_line(self,uart):
        cpu=at_error(91)
        for line in (b'Error:Wrong checksum',b'Resend:91'):
            cpu.output=line+b'\r'
            self.assertEqual(solo_retry.response(cpu,0xc6,10,91),[])
        for line in (b'busy: processing',b'wait',b'ok 91',b'Resend:90',b'Error:bad'):
            cpu.output=line+b'\r'
            self.assertIsNone(solo_retry.response(cpu,0xc6,10,91))
        self.assertEqual(uart.call_count,2)
        self.assertFalse(cpu.host)

    @patch.object(solo_retry.Print,'write')
    def test_wrong_credit_or_missing_request(self,uart):
        for key,value in [('limit',4),('acked',[]),('sent',[1]),('output',b'ok\r')]:
            cpu=at_error(91)
            setattr(cpu,key,value)
            self.assertRaises(AssertionError,solo_retry.response,cpu,0xc6,10,91)
        uart.assert_not_called()
