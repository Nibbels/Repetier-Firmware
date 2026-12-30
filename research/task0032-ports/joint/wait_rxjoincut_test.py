from types import SimpleNamespace
from unittest import TestCase
import struct

from joint import wait_rxjoincut as j, wait_rxbrakecut_test as early


def memory():
    m = early.memory()
    m[0x4f5] = 200
    m[j.B+3] = 0x0e
    struct.pack_into('<I',m,j.B+60,0)
    m[j.B+65:j.B+195] = j.join.N16+j.join.N17
    m[0x168b:0x1690] = bytes.fromhex('b811151225')
    m[0x6f] = 2
    m[0xa37] = 2
    struct.pack_into('<I4xI',m,0xa46,30,30)
    struct.pack_into('<IIII',m,0x688,15,15,15,0)
    struct.pack_into('<H',m,0x88,15281)
    struct.pack_into('<H',m,0x78c,987)
    struct.pack_into('<IHI',m,0x792,9223369,3037,31)
    struct.pack_into('<IIH',m,0x6a3,1431309,21,1196)
    struct.pack_into('<I',m,0x221,14659)
    return m


def live():
    c = j.v.C
    def absolute(row):
        return [c+t for t in row]
    periods = [[4391002,4391002,4391233],[4393562,4393639,4393870],[4396250,4396250,4396395]]
    return SimpleNamespace(cy=c+4398221,xyz=[30,0,256],sticky=False,
        reads=[(c+4364786,)]*1014,received=range(1014),fifo=[],
        t1epoch=c+4389064,t=c+4404346,b=c+4399834,o=c+4407962,
        rows={17:[absolute([4389064,4389065,4393637])],21:list(map(absolute,periods))},
        nete=6,e_edges=[(c+t,1,i%2==0,45) for i,t in enumerate([4391117,4391148,4393754,4393785])])


class JoinCut(TestCase):
    def test_motion_and_pressure(self):
        m = memory()
        row = j.read(m)
        self.assertEqual(row['motion'],j.join.motion())
        self.assertEqual(row['cut'],j.prev.read(early.memory())['cut']|dict(at=4398221,memory=j.PIN))
        self.assertEqual((row['head'],row['queued'],row['phase'],row['pending'],row['off']),
                         (21,37,0,0,True))
        for i in [j.B+60,j.B+65,j.B+130,0x6e,0x6f,0x88,0x221,0x277,0x2c4,0x2c8,0x346,0x42b,
                  0x431,0x4d0,0x4d1,0x4f5,0x672,0x688,0x694,0x6a3,0x6a7,0x6ab,0x78c,0x78f,
                  0x792,0x798,0x89b,0xa35,0xa37,0xa45,0xa46,0xa4e,0x168b,0x168d,0x168f]:
            with self.subTest(address=hex(i)):
                m[i] ^= 1
                self.assertRaises(ValueError,j.read,m)
                m[i] ^= 1

    def test_counter_and_edges(self):
        self.assertEqual(j.clock(live())['timer1']-j.AT,6125)
        for key in ('t','t1epoch','b','o','nete','sticky'):
            cpu = live()
            setattr(cpu,key,getattr(cpu,key)+1)
            self.assertRaises(AssertionError,j.clock,cpu)
        cpu = live()
        cpu.e_edges.pop()
        self.assertRaises(AssertionError,j.clock,cpu)
        cpu = live()
        cpu.rows[21][-1][-1] += 1
        self.assertRaises(AssertionError,j.clock,cpu)

    def test_sample(self):
        self.assertEqual(j.points(),j.prev.points()|{4398221:j.sample})
        self.assertRaises(ValueError,j.sample,j.META,memory(),bytes(32))
        self.assertRaises(ValueError,j.sample,(),memory(),bytes(32))
        self.assertEqual(j.prev.fg.first.stop.bound(200,190),390)
        self.assertRaises(ValueError,j.prev.fg.first.stop.bound,200,191)
        self.assertEqual(j.cut.date(28152),5178074)


def reference(directory):
    """Optional independent N58 check on all four pinned host traces."""
    v = j.v
    seen = []
    for ms,(pin,_) in v.host.actual.PINS.items():
        data = v.host.actual.load(directory/f'pause-{ms}.json',pin)
        times = [a-v.C for a,value in data['received'][1013:1037]]
        assert times[0]==4364786<j.AT and times[-1]==4465302
        assert times[1:-1]==[4409339+640*i for i in range(22)]
        assert [a-v.C for a,r,k in data['reads'][1014:1036]]==times[1:-1]
        assert max((r-a,a-v.C) for a,r,k in data['reads'][1014:1036])==(516,4420219)
        def selected(vector):
            return [[t-v.C for t in r] for r in data['rows'][str(vector)]
                    if j.AT<r[0]-v.C<=4422779]
        assert selected(17)==[[4404346,4404346,4406873],[4417852,4417853,4420365]]
        assert selected(21)==[[4405082,4405099,4405330],[4407706,4407708,4407853],
                              [4419034,4419034,4419265],[4421594,4421594,4421739]]
        seen.append(ms)
    assert sorted(seen)==[0,200,275,500]


if __name__=='__main__':
    from pathlib import Path
    import sys
    reference(Path(sys.argv[1]))
