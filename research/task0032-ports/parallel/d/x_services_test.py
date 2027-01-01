"""Path controls. Optional full graph check with SOURCE 3002.zip 3005.zip."""
from functools import partial
from hashlib import sha256
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import x_services as x


class Paths(unittest.TestCase):
    def test_completed_costs(self):
        g = nx.DiGraph([((1,),(2,)),((2,),(3,)),((1,),(3,))])
        price = lambda a,b: 2 if a==(1,) else 3
        self.assertEqual(sorted(t for path,t in x.paths(g,(1,),(3,),price)),[15,18])
        one, = x.paths(g,(1,),(3,),price,{1:2},{2:21})
        self.assertEqual(one,({1:8,2:10,3:34},39))
        with self.assertRaisesRegex(ValueError,'incomplete'):
            list(x.paths(g,(1,),(3,),price,{1:4}))
        g.add_edge((2,),(1,))
        with self.assertRaisesRegex(ValueError,'loop'):
            list(x.paths(g,(1,),(3,),price))

    def test_coincident_branch_minimum(self):
        g = nx.DiGraph([((100,),(102,))])
        low = x.minimum(g,(100,),(102,),lambda u,v:2,{100:(2,'brne','')})
        self.assertEqual(low,8+1+5)

    def test_rx_publication(self):
        g = nx.DiGraph()
        ins = {20:(4,'lds','r24, 0x00C0'),24:(4,'lds','r18, 0x00C6'),
               30:(4,'lds','r30, 0x1020'),40:(2,'st','Z, r18'),
               42:(4,'sts','0x1020, r24')}
        g.add_nodes_from((p,) for p in ins)
        routes = [({20:27,24:31,30:43,40:51,42:53},82),({20:27,24:31},66)]
        irq = dict(cost=lambda op:2)
        self.assertEqual(x.receive(g,ins,routes,irq),
                         dict(rx=(82,33),rxPublish=82,otherRx=[66]))
        del routes[0][0][42]
        with self.assertRaises(AssertionError):
            x.receive(g,ins,routes,irq)

    def test_open_or_partial_vector(self):
        g = nx.DiGraph([((100,),(102,))])
        irq = dict(cost=lambda op:5,target=lambda arg:int(arg))
        ins = {100:(2,'nop',''),102:(2,'reti','')}
        ins.update({4*i:(4,'jmp','100' if i==23 else '200') for i in x.SERVICES})
        args = (lambda u,v:1,ins,irq)
        self.assertEqual(x.measure(g,set(g),*args),dict(ovf=14))
        with self.assertRaises(AssertionError):
            x.measure(g,set(),*args)
        ins[102] = (2,'ret','')
        with self.assertRaises(AssertionError):
            x.measure(g,set(g),*args)


def controls(source,*archives):
    """Run inventory on the original controls and independently move all A sites."""
    from parallel.d.wrap_graph import source_tools
    _,(_,_,irq) = source_tools(Path(source).resolve())
    from pwm_sample_state import edge_cycles
    pins = {'8b47f4e8edbf6537ed2f4f62ae912f1e442f9608bc302323a9fb4c83cab755c4',
            'c0ececdb8568327de6972c4ee974e52b0837607b796666a97606d966b8f9aaa4'}
    assert archives and __debug__
    for filename in archives:
        assert sha256(Path(filename).read_bytes()).hexdigest() in pins
        result = {}

        def inspect(g,ins):
            blocked = irq['admission_blocked_states'](g,ins)
            root = next(iter(g))[0]
            if any(irq['target'](ins[v*4][2])==root for v in x.SERVICES):
                price = partial(edge_cycles,ins,irq['cost'],irq['target'])
                row = x.measure(g,blocked,price,ins,irq)
                assert not row.keys() & result.keys()
                result.update(row)
                if 'compa' in row:
                    shift = 0x10000
                    moved = nx.relabel_nodes(g,lambda u:(u[0]+shift,*u[1:]))
                    words = {u[0]+shift:ins[u[0]] for u in g}
                    words.update({4*v:ins[4*v] for v in x.SERVICES})
                    resolve = lambda arg:irq['target'](arg)+shift
                    charge = partial(edge_cycles,words,irq['cost'],resolve)
                    trial = x.measure(moved,set(moved),charge,words,dict(irq,target=resolve))['compa']
                    sites = trial.pop('sites')
                    assert all(int(sites[k],16)==int(v,16)+shift for k,v in row['compa']['sites'].items())
                    assert trial=={k:v for k,v in row['compa'].items() if k!='sites'}
            return blocked

        with ZipFile(filename) as z, patch.dict(irq['inventory'].__globals__,
                                               admission_blocked_states=inspect):
            irq['inventory'](z,'RF2000-X44')
        a = result.pop('compa')
        assert result==dict(pwmMin=232,ovf=85,tx=84,rx=(82,33),rxPublish=82,otherRx=[66,66,79])
        assert (a['empty'],a['pulse'],a['minimum'])==(145,231,121)
        assert a['sample']==[101,175,119] and a['tails']==[47,48,48]
        assert a['spacing']==[2470,2544,2744]
        assert a['completed']==dict(wait=1,pulse=4,turn=12,empty=1,stop=21)
        print(filename,'complete',a['sites'],result)


if __name__ == '__main__':
    if len(sys.argv)>2:
        controls(*sys.argv[1:])
    else:
        unittest.main()
