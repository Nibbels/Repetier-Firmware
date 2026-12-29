from itertools import permutations, product
from unittest import TestCase
from unittest.mock import patch

import networkx as nx

from joint import wait_activepath as active


def enumerate_orders(points,fresh,tx,tail,price,spent,floor):
    """Independent linear schedule for each permutation, including unused A or T."""
    if spent and floor>tx+2:
        return True
    services = 'RRR'+('' if spent else 'A')+('T' if fresh else '')
    for order in set(permutations(services)):
        paid,read,front,inside = tx+tail+price*spent,0,0,None
        for service in order:
            if inside is None:
                stamp = paid+points[front]
                front += 1
            else:
                if inside>=len(fresh):
                    return False
                stamp = paid+fresh[inside]
                inside += 1
            if stamp>=1532:
                return False
            if service=='T':
                paid,inside = stamp,0
            elif service=='A':
                if stamp<floor:
                    break
                paid += price
            else:
                read += 1
                paid += 82
                if stamp+33>=(read+1)*640:
                    return False
                if stamp+82<640*read:
                    break
    return True


class Active(TestCase):
    def test_graph(self):
        # The second branch costs more to the first, less to the second point.
        g = nx.DiGraph([(0,1),(0,2),(2,3),(3,4),(1,5),(5,6)])
        cost = lambda u,v:7 if u==5 else 1
        bounds,visited = active.openings(g,{0},{2,5},cost,2)
        self.assertEqual(bounds,(2,9))
        self.assertEqual(visited,{0,1,2,3,5})
        self.assertRaises(AssertionError,active.openings,g,{0},{2,5},cost,3)
        self.assertRaises(ValueError,active.openings,g,set(),set(),cost,1)
        self.assertRaises(ValueError,active.openings,g,{0},set(),cost,True)

    def test_branch_prices(self):
        g = nx.DiGraph([((0,),(1,)),((0,),(2,)),((1,),(3,)),((2,),(3,))])
        omitted = {(2,),(3,)}
        cost = lambda u,v:2 if v==(2,) else 1
        ins = {3:(2,'reti','')}
        self.assertEqual(active.tails(g,{(0,)},omitted,cost,ins,set()),{0:{0:8,1:7}})
        self.assertEqual(active.tails(g,{(0,)},omitted,cost,ins,{2}),{0:{1:7}})

    def test_independent_orders(self):
        for pc,recent,tx,price,new,floor,(spent,tail) in product(
                active.d.BED,(False,True),(74,84),(145,156,231),
                ((),(204,205,206),(204,205,206,224)),(1,86,87,1472,1532),
                ((True,109),(True,490),(False,488),(False,501))):
            points = active.slow.openings(pc,recent)
            args = points,new,tx,tail,price,spent
            self.assertEqual(active.receive(*args,floor=floor)['covered'],
                             enumerate_orders(*args,floor),(*args,floor))

    def test_short_interrupted(self):
        # A wins in the old Timer1 and a new Timer1 wins at any foreground site.
        result = active.receive((537,539,541,543),(204,205,206),84,109,231,True)
        self.assertEqual(result,dict(covered=True,first=1198,selected=1332))
        self.assertEqual(result['selected']+82,1414)
        self.assertEqual(active.early((175,310,312),84)['secondEnd'],791)
        self.assertEqual(active.early((135,137,139),84)['firstEnd'],534)

    def test_read_edge(self):
        for tx,recent,a in ((84,True,156),(74,False,145),(84,False,135),(74,True,166)):
            for site,tail,spent in ((active.JUMP,490,True),(active.CLI,488,False)):
                points = active.slow.openings(0xe438,recent)
                at = active.receive(points,(),tx,tail,a,spent)
                beyond = active.receive(points,(),tx,tail,a+1,spent)
                self.assertTrue(at['covered'],site)
                self.assertEqual(at['first'],1279)
                self.assertFalse(beyond['covered'],site)
                self.assertEqual(beyond['first'],1280)

    def test_spent_earlier(self):
        # At JUMP, failing to consume A before returning would double-count it.
        points = active.slow.openings(0xe436,False)
        self.assertTrue(active.receive(points,(),84,503,231,True)['covered'])
        self.assertFalse(active.receive(points,(),84,503,231,False)['covered'])
        self.assertFalse(active.receive((537,539,541,543),(),84,503,231,True,floor=86)['covered'])
        self.assertTrue(active.receive((537,539,541,543),(),84,503,231,True,floor=87)['covered'])

    def test_bad_inputs(self):
        for points in ((1,1,2,3),(1,2),(0,1,2,3),(1,2,3,4.0)):
            self.assertRaises(ValueError,active.receive,points,(),84,109,231,True)
        self.assertRaises(ValueError,active.receive,(1,2,3,4),(1,2),84,109,231,False)
        self.assertRaises(ValueError,active.receive,(1,2,3,4),(),84,109,231,1)
        self.assertRaises(ValueError,active.d.accept.checked,b'{}',{})
        self.assertRaises(ValueError,active.bundle.read,'dispatch',b'{}')
        self.assertRaises(ValueError,active.check,None,None,[],None)

    def test_different_backlog(self):
        self.assertEqual(active.backlog.w.digest(active.backlog.proof()),active.BACKLOG)
        with patch.object(active.backlog,'FRAME',641):
            self.assertRaises(AssertionError,active.backlog.proof)
