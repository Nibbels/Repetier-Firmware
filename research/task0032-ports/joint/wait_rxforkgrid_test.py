from unittest import TestCase

from joint import wait_rxforkgrid as g


def data(ms):
    begin = g.old.END+1+ms*16000
    # Test adjacent frames and the three short messages without relying on a replay.
    t = g.v.C+begin
    packets = [[0,0,0]]*(238-15)
    received = [[0,0]]*4974
    for n in range(238,274):
        if n>g.BURST[ms]:
            t += 8000
        size = 22 if n<=270 else 10 if n<=272 else 14
        if n==273:
            t = g.v.C+g.ENDS[ms]-g.post.span.TAIL-size*g.v.FRAME
        end = t+size*g.v.FRAME
        packets.append([n,t,end])
        received.extend([u,0] for u in range(t+g.v.FRAME,end+1,g.v.FRAME))
        t = end
    return dict(packets=packets,received=received),ms,begin


class ForkGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage(24074778)
        self.assertEqual((len(b),len(o),len(g.pairs())),(2419,605,605))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual(g.pairs()[(32768-g.FIRST)//4],(32768,24085210,8821,713))
        self.assertEqual(b[-1],(34954,33039066,339))
        self.assertRaises(ValueError,g.coverage,24085210)
        self.assertRaises(ValueError,g.coverage,24085210-32*4096+2528)
        self.assertRaises(ValueError,g.calendar,g.BEGIN,g.END+1)
        self.assertRaises(ValueError,g.calendar,g.BEGIN-1,g.END)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)

    def test_host_sequences(self):
        for ms in g.ENDS:
            rows = g.windows(*data(ms))
            self.assertEqual(len(rows),36-g.BURST[ms]+238)
            self.assertEqual(rows[0][1],g.BURST[ms])
            self.assertEqual(rows[-1][3]-rows[-1][2],13*g.v.FRAME)
            args = data(ms)
            args[0]['received'][4974][0] -= 1
            self.assertRaises(AssertionError,g.windows,*args)
            args = data(ms)
            args[0]['packets'][-2][2] += 640
            self.assertRaises(AssertionError,g.windows,*args)

    def test_expiry(self):
        # The word 7659 belongs to the next TCNT3 epoch.
        self.assertEqual(g.remaining(7297562,22835574,7659,26034457),1)
        self.assertRaises(ValueError,g.remaining,7297562,22835574,7659,26034458)
        self.assertRaises(ValueError,g.remaining,7297562,22835574,7659,22835574)
        self.assertRaises(ValueError,g.remaining,7297562,22835574,7659+65536,24420236)
