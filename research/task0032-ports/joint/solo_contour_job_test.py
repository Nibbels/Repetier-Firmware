from hashlib import sha256
import struct
from unittest import TestCase

from joint import solo_contour_job as job


class ContourJob(TestCase):
    def test_wire_and_credit(self):
        for x,size,pin in (
            (940,4546,'9c5e75087a1467ce1a30b3d8a19ab9f89c5960ab61de311573f089703ca083b4'),
            (3317,4564,'7abca7bc7d8d4ca8f25b1691beb847a6d5129e663084ec08e9b0bd699a28f598')):
            packets=job.packets(x)
            blob=b''.join(packets)
            self.assertEqual(len(blob),size)
            self.assertEqual(sha256(blob).hexdigest(),pin)
            self.assertEqual(max(sum(map(len,packets[j:j+5])) for j in range(len(packets))),110)
            for n,p in enumerate(packets,15):
                f,extension,line,op=struct.unpack_from('<HHHH',p)
                self.assertEqual((extension,line),(0,n))
                raw=p[:-2]
                self.assertEqual(p[-2],sum(raw)%255)
                self.assertEqual(p[-1],sum(i*b for i,b in enumerate(reversed(raw),1))%255)
                if n<12+len(packets):
                    self.assertIn(f,(0x118d,0x1195,0x11a5,0x11cd,0x11d5))
                    self.assertEqual(op,1)
            self.assertEqual([struct.unpack_from('<H',p,6)[0] for p in packets[-3:]],[400,114,104])
            self.assertEqual(packets[-1][8:-2],bytes(4))

    def test_corners_heights_and_fractional_flow(self):
        for x in (940,3317):
            moves=iter(job.path(x))
            if x!=940:
                self.assertEqual(next(moves),('X',3317,None))
            self.assertEqual(next(moves),('Y',127,None))
            xy={'X':x,'Y':127}
            e=0
            for layer in range(16):
                if layer:
                    self.assertEqual(next(moves),('Z',20+layer*12,None))
                for corner in ((x+156,127),(x+156,250),(x,250),(x,127)):
                    for _ in range(3):
                        axis,value,flow=next(moves)
                        xy[axis]=value
                        e+=1
                        self.assertEqual(flow,e)
                    self.assertEqual(tuple(xy.values()),corner)
                self.assertEqual(e*280/64,(layer+1)*52.5)
            self.assertEqual(list(moves),[])
            self.assertEqual(e,192)
