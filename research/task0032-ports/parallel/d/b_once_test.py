"""Small independent controls for the TOV3 and ADC arguments."""
import unittest
import networkx as nx

from parallel.d import b_once as b


def tiny(extra=None):
    """Two competing paths per word, all merging before RETI."""
    g = nx.DiGraph()
    root, end = (0,), (1,)
    marks = {}
    words = ['C','CLHNIR','CLHNTPR','CLHNTSWPR','CLHNTSWSWPR']
    if extra:
        words.append(extra)
    for i,word in enumerate(words):
        for penalty in (i,3+i):
            previous = root
            for symbol in word:
                node = (len(marks)+2,)
                marks[node[0]] = symbol
                g.add_edge(previous,node,price=1)
                previous = node
            g.add_edge(previous,end,price=penalty)
    return b.costs(g,root,marks,lambda u,v:g[u][v]['price'],lambda u:5)


class Once(unittest.TestCase):
    def test_longest_per_word(self):
        result = tiny()
        self.assertEqual(result,{'C':9,'CLHNIR':15,'CLHNTPR':17,
                                 'CLHNTSWPR':20,'CLHNTSWSWPR':23})

    def test_no_lost_or_extra_clear(self):
        for word in ('CLHNPR','CLHNTSPR','CLHNTWPR','CLHNTSWSWSWPR','CLHNI'):
            with self.assertRaises(AssertionError):
                tiny(word)

    def test_warm_history(self):
        self.assertEqual(b.history(),dict(readyBy=7391,testToEnd=267743,period=16777216))
        self.assertEqual(b.history(conversion=2592)['readyBy'],8191)
        self.assertEqual(b.history(period=267744)['testToEnd'],267743)
        for args in (dict(period=267743),dict(conversion=2593),dict(service=0)):
            with self.assertRaises(ValueError):
                b.history(**args)

    def test_64_consecutive_calls(self):
        # Keep exactly those traces on which no publication has occurred.
        alive = {(i,False) for i in range(32)}
        for calls in range(1,65):
            alive = ({(i,True) for i,missed in alive if not missed} |
                     {(i+1,False) for i,_ in alive if i < 31})
            self.assertEqual(bool(alive),calls<64)
