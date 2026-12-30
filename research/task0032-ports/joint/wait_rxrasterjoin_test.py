from unittest import TestCase

import networkx as nx

from joint import wait_rxrasterjoin as t


class RasterJoin(TestCase):
    def test_two_a_displacements(self):
        # Distinct third and fourth prices detect counting a single A slot
        # while charging for both the preceding stop and the new pulse.
        path=dict(minimum=20,old=[194,230,232,345,402,404],fresh=[170,171,172,349,406,408],
                  ret=[215,217,218,219,220,221])
        front=[170,171,173,175,177,179,203]
        service,prices=t.response([path],front,563,85)
        self.assertEqual(prices[:4],[555,557,558,734])
        self.assertEqual(service,dict(compa=1118,compb=1582,overflow=1842))
        self.assertRaises(ValueError,t.response,[path],front,900,85)

    def test_overlap(self):
        paths={'old':dict(minAfterRead=1905),'new':dict(minAfterRead=1923)}
        proof=t.separation(paths,1118)
        self.assertEqual(proof,dict(pulse=1541,minimum=1905,off=7613,nearest=27822))
        paths['old']['minAfterRead']=1541
        self.assertRaises(ValueError,t.separation,paths,1118)
        paths['old']['minAfterRead']=1542
        self.assertEqual(t.separation(paths,1118)['pulse'],1541)

    def test_exact_division(self):
        def op(pc):
            return {0x3c278:('ldi','r26, 0x21'),0x3c27a:('mov','r1, r26'),0x3c282:('rjmp','.+26'),
                    0x3c294:('brcs','.+8'),0x3c2a6:('dec','r1'),0x3c2a8:('brne','.-38')
                    }.get(pc,('adc','r23, r23'))
        t.division(op)
        self.assertRaises(AssertionError,t.division,lambda pc:('adc','r1, r1') if pc==0x3c29e else op(pc))
        self.assertRaises(AssertionError,t.division,lambda pc:('ldi','r26, 0x20') if pc==0x3c278 else op(pc))

    def test_missing_graph(self):
        g=nx.DiGraph()
        nx.add_path(g,[t.w.START,t.w.END])
        self.assertRaises(ValueError,t.restrict,g,'unknown',{})
        for kind in t.NAMES:
            self.assertRaises(AssertionError,t.restrict,g,kind,{})
