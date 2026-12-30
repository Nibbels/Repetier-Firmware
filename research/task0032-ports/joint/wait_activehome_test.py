"""X44 #2995, independent checks of the one-home restriction."""
from itertools import product
from unittest import TestCase

from joint import wait_activehome as d


class ActiveHome(TestCase):
    def test_reference_orders(self):
        # The two-slot FIFO permits any ordering of nested appends and
        # retires. Include canceled fronts that never enter the dispatcher.
        todo,seen = [(0,(),0)],set()
        while todo:
            state = todo.pop()
            if state in seen:
                continue
            seen.add(state)
            n,queue,homes = state
            self.assertLessEqual(homes+queue.count((4,28)),1)
            if n<len(d.EXPECTED) and len(queue)<2:
                todo.append((n+1,queue+(d.EXPECTED[n],),homes))
            if queue:
                todo.append((n,queue[1:],homes+int(queue[0]==(4,28))))
                todo.append((n,queue[1:],homes))
        self.assertIn((266,(),0),seen)
        self.assertIn((266,(),1),seen)
        self.assertEqual(d.EXPECTED.count((4,1)),258)

    def test_changing_targets(self):
        # Explicit signed targets and step directions. Observe only
        # outside a motor shutdown and permit arbitrary fresh work.
        for homes in (0,1,2):
            todo,seen = [(homes,False,0,0,False)],set()
            while todo:
                state = todo.pop()
                if state in seen:
                    continue
                seen.add(state)
                left,on,target,applied,earlier = state
                if left:
                    todo.append((left-1,True,0,0,earlier or applied!=0))
                if on:
                    for value in range(-2,3):
                        todo.append((left,True,value,applied,earlier))
                if target!=applied:
                    step = 1 if target>applied else -1
                    todo.append((left,on,target,applied+step,earlier))
                todo.append((left,False,0,0,earlier or applied!=0))
            exposed = any(old and target!=applied for _,_,target,applied,old in seen)
            self.assertEqual(exposed,homes==2)
            self.assertEqual(exposed,bool(d.witness(homes)))

    def test_premises(self):
        self.assertEqual(d.witness(2),['enable','publish','extra','enable','publish'])
        self.assertEqual(d.witness(1,clean=False),['extra','enable','publish'])
        self.assertEqual(d.witness(1,clears=False),['enable','publish','extra'])
        for bad in (-1,3,True,1.,None):
            self.assertRaises(ValueError,d.witness,bad)
        for key in ('clean','clears'):
            self.assertRaises(ValueError,d.witness,1,**{key:1})

    def test_unwind_bypass(self):
        # A new return before the clear, or a call to transport while
        # inside the loop, must break the local proof.
        g = {p:set() for p in (d.EXTRA,d.STOP,0x7f22,0x7db8,0x7dc4,0xd884,0x16ae2,
                                0x16ada,0x1fefe,0x2780a,0x27812)}
        g.update({d.OFF:{0x7c0a},0x7c0a:{0x7c0e},0x7c0e:{0x7cd8},0x7cd8:{0x7cdc},
                  0x7cdc:{0x7d7a},0x7d7a:{0x7d7c},0x7d7c:{0x7d7e},0x7d7e:{0x7d82},
                  0x7d82:{0x7d84},0x7d84:{0x7d86,0x7d88},0x7d86:{0x7f22},
                  0x7db8:{0x7dba},0x7dba:{0x7dbc},0x7dbc:{0x7dbe},0x7dbe:{0x7dc0},
                  0x7dc0:{0x7dc4},0x16ad0:{0x16ad4},0x16ad4:{0x16ad6},
                  0x16ad6:{0x16ad8},0x16ad8:{0x16ada,0x16ae2},d.SET:{0x5614},
                  0x5614:{d.poll.CMP},d.poll.CMP:{0x1feda},0xd850:{0xd884},0xd884:{0x1fefe},
                  0x1feda:{0x1fefe,d.EXTRA}})
        g.update({p:{p+4} for p in range(0x7d88,0x7db8,4)})
        calls = {0x7c0a:d.SET,0x7cd8:d.SET,0x7dc0:d.SET,0x1fed0:0xd850}
        def verify(edges):
            rev = {v:set() for v in edges}
            for p,nexts in edges.items():
                for q in nexts:
                    rev[q].add(p)
            d.unwind((None,edges,rev,calls))
        verify(g)
        for start,end in product((0x7c0e,0x7cdc),(0x7f22,d.STOP)):
            self.assertRaises(AssertionError,verify,g|{start:g[start]|{end}})
