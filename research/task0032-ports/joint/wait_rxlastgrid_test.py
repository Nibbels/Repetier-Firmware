from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxlastgrid as g


def data(ms):
    c = g.v.C
    t = c+23146997+ms*16000
    return dict(packets=[[0,0,0]]*222+[[237,c+23057095,c+23071175],[238,t,t+14080]],
                received=[[0,0]]*4973+[[c+23071175,40],[t+640,205]])


class LastGrid(TestCase):
    def test_overlap(self):
        b,o = g.coverage()
        self.assertEqual((len(b),len(o),len(g.pairs())),(87,22,22))
        self.assertEqual(g.calendar(end=g.old.END),g.old.calendar(g.BEGIN))
        self.assertEqual([sum(c for _,_,c in seq) for seq in g.calendar(g.old.END+1)],
                         [26834,1685])
        self.assertEqual(b[-1],(32538,23143130,339))
        self.assertEqual(o[-1],(8763,23134874,80))
        self.assertEqual(o[-1][1]+g.t.O_MAX,23151257)
        self.assertRaises(ValueError,g.calendar,g.BEGIN,g.END+1)
        self.assertRaises(ValueError,g.calendar,g.BEGIN-1,g.END)
        self.assertEqual(g.windows(),[[339,32476,350],[339,32492,350],[339,32520,350]])

    def test_first_distinct_bit(self):
        seq = [data(int(ms)) for ms in g.v.host.actual.PINS]
        with patch.object(g.v.host.actual,'load',side_effect=seq):
            self.assertEqual(g.divergence(Path('.')),[23146997,26346997,27546997,31146997])
        for k,r in (('received',[1,41]),('packets',[12,1,2])):
            seq[-1][k][0] = r
            with patch.object(g.v.host.actual,'load',side_effect=seq):
                self.assertRaises(ValueError,g.divergence,Path('.'))
            seq[-1][k][0] = [0]*len(r)
        self.assertRaises(ValueError,g.prefix,data(-1))
        missing = data(0)
        missing['received'][-1][0] += 1
        self.assertRaises(ValueError,g.prefix,missing)

    def test_wrapped_targets(self):
        for base,target,left in ((7297562,1571,5186),(7305242,1597,5242)):
            record = g.checked(base,21297959,g.END+g.t.B_MAX,target)
            self.assertEqual(record['remaining'][-1],left)
            self.assertRaises(ValueError,g.checked,base,21297959,record['nextWrap'],target)
        for name,pin in g.PINS.items():
            self.assertRaises(ValueError,g.post.prior.base.load,name,b'{}\n',pin)
