"""X44 #2995, signed Z residual and admissions before the queue decision."""
import unittest
import networkx as nx

from joint import zqueue_entry as q


class ZQueueEntry(unittest.TestCase):
    def test_signed_limits(self):
        for limit in range(1<<16):
            for sign,key in ((1,'positive'),(-1,'negative')):
                p = sign*limit
                self.assertEqual(q.route(1,1-p,True,limit),key if p else 'settled')
                self.assertIsNone(q.route(1,1-p-sign,True,limit))
                self.assertIsNone(q.route(1,1-p-sign,False,65535))
        self.assertEqual(q.route(7,7,False,0),'settled')
        for p in (1,-1,65536,-65536,2**31-1,1-2**31):
            self.assertEqual(q.route(0,p,True,0),'zeroTarget')
            self.assertIsNone(q.route(0,p,False,65535))
        for a,b,n in ((-(1<<31),0,1),(0,-(1<<31),0),(1<<31,1,1),
                      (1,-(1<<31),0),(0,0,-1),(0,0,65536)):
            self.assertRaises(ValueError,q.route,a,b,True,n)

    def test_absolute(self):
        # Independent SUB/SBC byte chain across each carry boundary.
        for n in (1,127,128,255,256,257,32767,32768,65535,65536,1<<24,(1<<31)-1):
            for p in (n,-n):
                raw = p.to_bytes(4,'little',signed=True)
                if raw[3]&128:
                    borrow = 0
                    out = bytearray()
                    for byte in raw:
                        t = -byte-borrow
                        out.append(t&255)
                        borrow = int(t<0)
                    raw = out
                self.assertEqual(int.from_bytes(raw,'little',signed=True),n)
                key = q.route(p,0,True,65535)
                if n<=65535:
                    self.assertEqual(q.ROUTES[key][0xeca2],0xeca6 if p<0 else 0xeca4)
                else:
                    self.assertIsNone(key)

    def test_seven(self):
        # One join reached both before and after the first opening.
        g = nx.DiGraph()
        nodes = [(i,) for i in range(10)]
        nx.add_path(g,nodes)
        g.add_edge(nodes[0],nodes[2])
        g.add_edge(nodes[2],nodes[4])
        blocked = {nodes[3]}
        def cost(a,b):
            return 5 if b[0]-a[0]>1 else 1
        for rules in ({},{0:1},{2:3}):
            expected = [{} for _ in range(7)]
            for path in nx.all_simple_paths(g,nodes[0],nodes[-1]):
                if any(rules.get(a[0],b[0])!=b[0] for a,b in zip(path,path[1:])):
                    continue
                total = i = 0
                for a,b in zip(path,path[1:]):
                    total += cost(a,b)
                    if b not in blocked and i<7:
                        row = expected[i]
                        row[b[0]] = max(total,row.get(b[0],0))
                        i += 1
            self.assertEqual(q.first_seven(g,nodes[0],blocked,cost,rules),expected)
        for rules in ({2:99},{99:1}):
            self.assertRaises(AssertionError,q.first_seven,g,nodes[0],blocked,cost,rules)
        g.add_edge(nodes[3],(11,))
        self.assertRaises(AssertionError,q.first_seven,g,nodes[0],blocked,cost,{})


if __name__=='__main__':
    unittest.main()
