from unittest import TestCase
from joint import solo_host_frames as frames


class RecordedServer(TestCase):
    def test_recorded_sequence(self):
        for name,(limit,indices,_) in frames.MODES.items():
            w,p=frames.make(name)
            self.assertEqual((w,len(p),sum(map(len,p))),(limit,217,3969))
            self.assertEqual([x.hex() for x in p[:2]],['83000f00720531','8d0110000114ae044200c0b74566b7'])
            self.assertEqual([x.hex() for x in p[-3:]],['4e323239204d3430302a34360a',
                                                        '8300e60072dcb8','8304e7006800000000d721'])
            self.assertEqual([j-1-i for i,j in enumerate(k for k,f in enumerate(p)
                              if f[:2]==bytes((0x83,0)) and f[4]==105)],list(indices))
            for n,f in enumerate(p,15):
                if n==229:
                    self.assertEqual(frames.host.format_name(f),'ASCII')
                else:
                    self.assertEqual(int.from_bytes(f[2:4],'little'),n)
                    self.assertEqual(f[-2],sum(f[:-2])%255)
                    self.assertEqual(f[-1],sum((j+1)*v for j,v in enumerate(f[-3::-1]))%255)

    def test_window(self):
        for name in frames.MODES:
            w,p=frames.make(name)
            self.assertEqual(max(sum(map(len,p[i:i+w])) for i in range(len(p))),w*19)
            self.assertEqual(p[33][2],48)
            self.assertEqual(sum(map(len,p[33:38])),95)
