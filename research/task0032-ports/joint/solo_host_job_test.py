from unittest import TestCase
from joint import solo_host_job as host
from solo_endpoint_binary import encoded
import struct


class HostContour(TestCase):
    def test_path(self):
        lines=list(host.commands())
        self.assertEqual(len(lines),212)
        self.assertEqual(lines[:3],['G1 X33.17 F5880','G1 Y1.27 F5880','G1 X33.69 E0.015625 F5880'])
        self.assertEqual(lines[14:16],['G1 Z0.32 F300','G1 X33.69 E0.203125 F5880'])
        self.assertEqual(lines[-4:],['G1 Y1.27 E3.000000 F5880','M400','M114','M104 S0'])

    def test_both_versions(self):
        sizes=[0,0]
        for i,v2 in enumerate(host.job.packets(3317)[:-3]):
            flags,_,n,g=struct.unpack_from('<HHHH',v2)
            v1=encoded(struct.pack('<HHB',flags^4096,n,g)+v2[8:-2])
            for version,packet in enumerate((v1,v2),1):
                self.assertEqual(host.verify_move(packet,n,i),version)
                self.assertEqual(host.format_name(packet),'V'+str(version))
                sizes[version-1]+=len(packet)
                for bad in (packet[:-1]+bytes([packet[-1]^1]),encoded(packet[:-3]+b'!')):
                    with self.assertRaises(ValueError):
                        host.verify_move(bad,n,i)
        self.assertEqual(sizes,[3903,4530])

    def test_ascii_status(self):
        self.assertEqual(host.format_name(b'N14 M110*22\r\n'),'ASCII')
        with self.assertRaises(ValueError):
            host.format_name(b'N14 M110*23\n')
