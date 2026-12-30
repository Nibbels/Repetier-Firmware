from unittest import TestCase

import networkx as nx
from joint import wait_rxmotionfg as fg


class MotionForeground(TestCase):
    def test_displacements(self):
        for j,t in enumerate((449,451,502,503,507,509,511)):
            self.assertEqual(fg.bound(j),t+6)
            self.assertEqual(fg.bound(j,'queued'),fg.bound(j,'zeroE'))
            self.assertEqual(fg.bound(j,'queuedBedOff'),fg.bound(j,'zeroEBedOff'))
        self.assertEqual(fg.bound(0,'queued'),398)
        self.assertEqual(fg.bound(0,'queuedBedOff'),383)
        self.assertEqual(fg.bound(2,'queued')-fg.front.bound(2,'zeroE'),106)
        for j in (True,1.0,-1,7):
            self.assertRaises(ValueError,fg.bound,j)
        self.assertRaises(ValueError,fg.bound,0,'bedOff')

    def test_no_stationary_discount(self):
        heat,wait,pc = fg.front.HEAT,fg.front.WAIT,0x9d1e
        null = {pc:(316,)*7,heat:(368,)*7,wait:fg.ZERO}
        active = {pc:(502,)*7}
        self.assertEqual(fg.replace(null,active,None),{pc:active[pc],heat:null[heat]})
        queued = fg.replace(null,active,fg.QUEUE)
        self.assertEqual(queued[wait],fg.QUEUE)
        self.assertEqual(queued[pc][2],502)
        self.assertEqual(null[pc][2],316)
        self.assertRaises(ValueError,fg.replace,null,{},fg.QUEUE)
        self.assertRaises(ValueError,fg.replace,null,active|{wait:fg.ZERO},None)

    def test_tail_entry(self):
        jump,start,call,exit_node = [((p,),1,False) for p in (0x1f610,0x9034,0x9d88,0x9ddc)]
        graph = nx.DiGraph([(start,call),(call,exit_node)])
        service = dict(graph=graph,calls={call:fg.sense.MOVING},entry=start)
        alias = dict(graph=graph.copy(),calls=service['calls'].copy())
        alias['graph'].add_edge(jump,start)
        fg.same_entry(service,alias)
        alias['graph'].add_edge(jump,call)
        self.assertRaises((ValueError,AssertionError),fg.same_entry,service,alias)
        alias['graph'].remove_edge(jump,call)
        alias['calls'][call] = fg.sense.CONTEXT
        self.assertRaises(AssertionError,fg.same_entry,service,alias)
        alias['calls'] = service['calls']
        alias['graph'].remove_edge(call,exit_node)
        self.assertRaises(AssertionError,fg.same_entry,service,alias)
