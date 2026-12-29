from bisect import bisect_right
from itertools import accumulate
from unittest import TestCase
from unittest.mock import patch

from joint import wait_margins as m


def example():
    # Synthetic event coordinates for testing the joins, not a timing run.
    pulse = [[10000000+10*k,0,k>=1402,True] for k in range(9174)]
    d = dict(commands=[0]*8,pulses=pulse,ms=0,packets=[],acknowledgements=[],
             depths=[[1,0,1,0x1707a],[11000000,1,0,0x28484]],
             reads=[[0,0,0]]*68,received=[[0,0]]*68)
    begin = 100
    pub = {}
    for j,data in m.FLOW.PACKETS.items():
        end = begin+640*len(data)
        d['packets'].append([j,begin,end])
        if j==238:
            d['before'] = begin
        for k,b in enumerate(data,1):
            t = begin+k*640
            d['reads'].append([t,t+32,b])
            d['received'].append([t,b])
        pub[j] = end+50
        d['acknowledgements'].append([j,end+100])
        begin = end
    return d,pub


class Margins(TestCase):
    def test_logical_ends(self):
        d,_ = example()
        starts,ends = m.endpoints(d)
        boundaries = list(accumulate(m.FLOW.geometry().values()))
        for i,k in enumerate(boundaries,15):
            self.assertEqual(ends[i],10000000+10*(k-1))
            self.assertEqual(bisect_right([t for t,*_ in d['pulses']],ends[i]),k)
            if i in (57,223,265):
                self.assertGreater(starts[i],ends[i-1])
        d['pulses'][1402][2] = False
        self.assertRaises(AssertionError,m.endpoints,d)

    def test_byte_join(self):
        d,pub = example()
        rows,idle = m.compare(d,pub)
        self.assertEqual((len(rows),idle),(5534,[]))
        start,last = m.endpoints(d)
        for j,k,t,u,w,r,a,b in rows:
            self.assertEqual((w,r),(last[j-5]-t,last[j-5]-u))
            self.assertEqual(a,b)
            self.assertEqual(a[0],1)
            self.assertIsNone(a[3])
        self.assertEqual(rows[0][:2],(21,1))
        self.assertEqual(rows[-1][:2],(273,14))
        self.assertEqual(rows[-15][:2],(272,10))
        d['reads'][-1][2] ^= 1
        self.assertRaises(AssertionError,m.compare,d,pub)

    def test_crossed_event(self):
        d,pub = example()
        t,u,_ = d['reads'][200]
        d['depths'][1:1] = [[t+1,1,2,0x1707a],[u+1,2,1,0x28484]]
        rows,_ = m.compare(d,pub)
        self.assertEqual([s[0] for s in rows[0][6:]],[1,2])
        self.assertEqual([s[0] for s in rows[1][6:]],[1,1])
        d['depths'][1][0] = u
        self.assertRaises(ValueError,m.compare,d,pub)

    def test_head_vs_wire(self):
        d,pub = example()
        # A separate time series lets HEAD precede the observation
        # while the line terminator still has not left the transmitter.
        t,u,_ = d['reads'][200]
        pub[17] = t-1
        for n in range(18,274):
            pub[n] = t-1+1000*(n-17)
        d['acknowledgements'][2:] = [[n,pub[n]+200] for n in range(17,274)]
        rows,_ = m.compare(d,pub)
        self.assertEqual(rows[0][6][1:3],(0,-1))
        self.assertEqual(rows[1][6][1:3],(0,0))
        pub[17] = t
        self.assertRaises(ValueError,m.compare,d,pub)

    def test_queue(self):
        at,empty = m.queue([[11,0,1,0x1707a],[20,1,0,0x28484],
                            [30,0,1,0x1707a],[35,1,0,0x28484]])
        self.assertEqual(empty,[[20,30,10]])
        self.assertEqual([at(t) for t in (10,12,19,21,29,31,36)],[0,1,1,0,0,1,0])
        self.assertRaises(ValueError,at,30)
        self.assertRaises(AssertionError,m.queue,[[20,1,0,0x28484]])
        self.assertRaises(AssertionError,m.queue,[[20,0,1,0x28484]])

    def test_host_pause(self):
        d,_ = example()
        d['ms'] = 275
        for row in d['packets'][223:]:
            row[1] += 4400000
            row[2] += 4400000
        carried = m.host(d)
        self.assertEqual(carried[0][0],239)
        self.assertEqual(carried[-1][0],273)
        # Another direct pause at N239 must not be treated as propagation.
        d['packets'][224][1] += 1
        d['packets'][224][2] += 1
        self.assertRaises(AssertionError,m.host,d)

    def test_disjoint_ordinals(self):
        rows = [(242,k,k not in (2,3)) for k in range(1,23)]+[(243,1,True)]
        self.assertEqual(m.blocks(rows,lambda r:r[2]),[[242,1,1],[242,4,22],[243,1,1]])

    def test_parent(self):
        with patch.object(m.actual,'run',return_value={}):
            self.assertRaises(ValueError,m.run,'.')
