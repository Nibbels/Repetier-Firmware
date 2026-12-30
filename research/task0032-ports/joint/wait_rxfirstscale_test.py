from collections import defaultdict
import json
from unittest import TestCase
from unittest.mock import patch

from joint import wait_rxfirstscale as scale


class FirstScale(TestCase):
    def setUp(self):
        self.mem = bytearray(8704)
        self.mem[0x354:0x356] = b'\x80\x3f'
        self.row = scale.fields(self.mem)

    def test_neutral_fields(self):
        self.assertEqual(self.row['factor'],0x3f800000)
        self.assertEqual(self.row['at'],77695)
        for pc in (0x346,*range(0x352,0x358)):
            self.mem[pc] ^= 1
            self.assertRaises(ValueError,scale.fields,self.mem)
            self.mem[pc] ^= 1
        self.assertRaises(ValueError,scale.fields,self.mem[:-1])
        self.assertRaises(ValueError,scale.sample,(),self.mem,bytes(32))

    def test_window(self):
        def line(row):
            return ('WAIT_RXSCALECUT '+json.dumps(row,sort_keys=True)+'\n').encode()
        raw = line(self.row)
        self.assertEqual(scale.window(raw),self.row)
        for key in self.row:
            self.assertRaises(ValueError,scale.window,line(self.row|{key:None}))
        for invalid in (raw[:-1],raw+raw):
            self.assertRaises(ValueError,scale.window,invalid)

    def test_replay_checks_cut(self):
        def replay():
            return scale.wake.sample((),self.mem,b'')
        with patch.object(scale.wake,'replay',replay),patch.object(scale,'SAMPLE',return_value=dict(cut=77695)):
            self.assertEqual(scale.replay(),self.row)
            self.mem[0x346] = 1
            self.assertRaises(ValueError,scale.replay)

    def test_branch_guards(self):
        tail = [0x2094e,0x20978,0x20982,0x20994,0x209a4]
        paths = {p:[p]+([0x208c6] if p==0x208c0 else [])+tail for p in (0x2079a,0x207e6,0x208c0)}
        g,r = defaultdict(set),defaultdict(set)
        for path in paths.values():
            for a,b in zip(path,path[1:]):
                g[a].add(b)
                r[b].add(a)
        for p in [0x208c6,*tail[:-1]]:
            g[p].add(1)
        stores = set(range(0x207fe,0x2080e,4))
        def check():
            return scale.guard_paths(g,r,paths,lambda gates:stores|g.keys(),stores,{2})
        self.assertEqual(check()['0x20994'],'0x209a4')
        r[0x20982].add(0x2079a)
        self.assertRaises(AssertionError,check)
        r[0x20982].remove(0x2079a)
        g[0x20978].remove(0x20982)
        self.assertRaises(AssertionError,check)
