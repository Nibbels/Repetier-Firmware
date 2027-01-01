"""Small control graphs exercise layout changes and reject changed timing."""
import unittest
import networkx as nx
from parallel.d import x_topology as t


def sample(at):
    # A conditional edge and the same call return reached by both arms.
    pcs=[at+i for i in (0,2,4,6,8)]
    a,b,c,d,e=[(p,(),1) for p in pcs]
    call=(2*at,(e[0],),0)
    g=nx.DiGraph()
    g.add_edges_from([(a,b),(a,c),(b,d),(c,d),(d,call),(call,e)])
    ins={u[0]:(2,op,'') for u,op in zip((a,b,c,d,call,e),
                      ('brne','rjmp','cli','rcall','ret','reti'),strict=True)}
    return g,{c,call},lambda u,v:1+int(v==c),ins


class Pairs(unittest.TestCase):
    def setUp(self):
        self.x=sample(100)
        self.y=sample(700)
        self.m,self.inv={},{}

    def pair(self):
        return t.pair(self.x,self.y,self.m,self.inv)

    def test_move(self):
        self.assertEqual(len(self.pair()),6)
        self.assertEqual(self.m,{100:700,102:702,104:704,106:706,108:708,200:1400})
        self.assertEqual(self.inv,{y:x for x,y in self.m.items()})

    def test_mask(self):
        self.y[1].clear()
        with self.assertRaisesRegex(ValueError,'mask'):
            self.pair()

    def test_edge(self):
        g,mask,_,ins=self.y
        self.y=g,mask,lambda u,v:1,ins
        with self.assertRaisesRegex(ValueError,'edge'):
            self.pair()

    def test_return(self):
        u,=(u for u in self.y[0] if u[1])
        self.y[1].remove(u)
        self.y[1].add((u[0],(702,),0))
        nx.relabel_nodes(self.y[0],{u:(u[0],(702,),0)},copy=False)
        with self.assertRaisesRegex(ValueError,'function'):
            self.pair()

    def test_op(self):
        self.y[3][704]=(2,'sei','')
        with self.assertRaisesRegex(ValueError,'instruction'):
            self.pair()
