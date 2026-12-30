import struct
from unittest import TestCase

import networkx as nx

from joint import wait_rxrepeatx as x


def raw(n,repeat=0,left=None):
    a=x.cut.plan(n,repeat)
    data=bytearray(65)
    data[:4]=bytes((207,(32,96)[repeat] if n==56 else 0,0,159))
    struct.pack_into('<IIII',data,4,a['dx'],0,0,a['de'])
    struct.pack_into('<IIIHHHHIB',data,40,58874929,a['gain'],228570,7673,a['start'],a['end'],
                     a['advance'],left if left is not None else a['dx'],0)
    return data.hex()


def sample(packet):
    step=x.WINDOWS[packet][0]-1
    n,repeat=x.cut.locate(step)
    motion=x.cut.cadence(n,repeat,step)
    return motion|dict(n=n,step=step,packet=packet,repeat=repeat,pending=0,mask=517,
        drive='46240000000000000001000100',queue=[x.cut.slot(n),(n+5)%40,(n+35)%40,30],
        descriptorNow=raw(n,repeat,motion['remaining']),successor=raw(n+1),following=raw(n+2))


class RepeatX(TestCase):
    def test_windows(self):
        shapes=[x.bind(sample(k)) for k in range(91,98)]
        self.assertEqual([a['base'] for a in shapes],[[2638],[2675],[],[2744],[2775],[2812],[]])
        self.assertEqual([k for a in shapes for k in a['joins']],[2743])
        self.assertEqual(x.name(2743,0),'join')
        self.assertEqual(x.name(2744,1),'baseOld')
        self.assertEqual(x.name(2744,2),'baseNew')
        self.assertEqual(x.name(2850,255),'plain')
        self.assertEqual(x.period(2675),2086)
        self.assertRaises(ValueError,x.name,2851,0)
        self.assertRaises(ValueError,x.name,2638,-1)

    def test_repeat(self):
        for k,after in [(2652,(56,1)),(2682,(57,0))]:
            self.assertEqual(x.actions(k),(False,True))
            self.assertEqual(x.actions(k+1),(True,False))
            self.assertEqual(x.cut.locate(k),after)
            self.assertRaises(ValueError,x.name,k,1)
        for packet in (91,92):
            row=sample(packet)
            other=1-row['repeat']
            self.assertRaises(ValueError,x.bind,row|dict(repeat=other))
            self.assertRaises(ValueError,x.bind,row|dict(descriptorNow=raw(56,other,row['remaining'])))

    def test_binding(self):
        row=sample(94)
        for key in ('entryRate','phase','mask','lead','netE','reserve','remaining','step'):
            self.assertRaises(ValueError,x.bind,row|{key:0})
        self.assertRaises(ValueError,x.bind,row|dict(successor=row['following']))

    def test_minimum(self):
        w=x.h.w
        g=nx.DiGraph()
        mid=(w.START[0]+2,())
        g.add_weighted_edges_from([(w.START,mid,1),(mid,w.END,2),(w.START,w.END,2)])
        branch=lambda pc:('brne','.+0')
        self.assertEqual(x.minimum(g,branch),8+2+5)
        # Even a coincident branch away from the shortest path invalidates
        # use of upper costs for all other lower spans.
        g[w.START][mid]['weight']=2
        self.assertRaises(ValueError,x.minimum,g,branch)
        g.clear()
        g.add_weighted_edges_from([(w.START,mid,1),(mid,w.END,2)])
        self.assertEqual(x.minimum(g,lambda pc:('cpse' if pc==mid[0]-2 else 'brne','')),8+3+5)
