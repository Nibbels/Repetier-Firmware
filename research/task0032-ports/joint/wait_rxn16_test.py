from unittest import TestCase

import networkx as nx

from joint import wait_rxn16 as n


class N16(TestCase):
    def test_motion(self):
        plan=n.trajectory()
        self.assertEqual(plan['base'],[1403,1413,1423])
        self.assertEqual(plan['advance'],[1404,1407,1411,1416])
        self.assertEqual((plan['x'],plan['lead'],plan['phase'],plan['remaining']),(60,6,3,1))
        self.assertEqual(plan['firstReuse'],1422)
        self.assertEqual([n.period(k) for k in (1403,1420,1421,1422,1432)],
                         [12452,5272,5269,5269,5269])
        for k in (1402,1433,1403.0,True):
            self.assertRaises(ValueError,n.period,k)

    def test_roles(self):
        kinds={n.name(k,d) for k in range(n.FIRST,n.LAST+1) for d in (0,1,2,255)}
        self.assertEqual(kinds,set(n.NAMES))
        self.assertEqual(n.name(1403,1),'baseOld')
        self.assertEqual(n.name(1404,2),'leadNew')
        self.assertEqual(n.name(1423,0),'reuseOld')
        for d in (-1,256,False,1.0):
            self.assertRaises(ValueError,n.name,1403,d)

    def test_separation(self):
        paths={'plain':dict(anchor=[572,626]),
               'baseOld':dict(anchor=[684,742],read=[527,577],minAfterRead=1203),
               'baseNew':dict(anchor=[702,760],read=[527,577],minAfterRead=1221)}
        for suffix in ('Old','New'):
            paths['reuse'+suffix]=dict(anchor=[684,742],read=[527,577],minAfterRead=901)
            paths['lead'+suffix]=dict(anchor=[572,622],read=[916,966],minAfterRead=772)
        data=n.separation(paths,1599)
        self.assertEqual(data['off'],6096)
        self.assertEqual(data['margin'],1906)
        self.assertEqual(min(data['restarts']),2574)
        self.assertEqual(data['gaps'][3],772+n.period(1412)+572-4)
        self.assertRaises(ValueError,n.separation,paths,3963)
        paths['leadOld']['minAfterRead']=667
        self.assertRaises(ValueError,n.separation,paths,1599)
        paths['leadOld']['minAfterRead']=772
        paths['baseOld']['read'][1]=685
        self.assertRaises(ValueError,n.separation,paths,1599)

    def test_missing_graph(self):
        graph=nx.DiGraph()
        nx.add_path(graph,[n.w.START,n.w.END])
        self.assertRaises(ValueError,n.restrict,graph,'short',{})
        for kind in ('reuse','leadNew'):
            self.assertRaises(AssertionError,n.restrict,graph,kind,{})

    def test_timing_needs_every_path(self):
        self.assertRaises(ValueError,n.timing,{})
        self.assertRaises(ValueError,n.timing,{k:dict(minimum=4) for k in n.NAMES})
