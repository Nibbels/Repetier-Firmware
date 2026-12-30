"""X44 #2995. COMPB with the compensation tick and watchdog pulse, no ADC reset."""
from contextlib import redirect_stdout
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxpoll as poll

q = poll.q
NUMBER = 26937


def phase(n):
    """Require the ordinary sample class apart from the 62/63 tick."""
    if type(n) is not int or n<1:
        raise ValueError('Expected a positive COMPB number')
    old = 2*(n-1)%256
    if n%125 not in (0,62) or not old or (old+2)&4 or n%32==0:
        raise ValueError('Expected compensation without frame, keys or publication')
    return old


def longest(g,start,edge,exit_cost,blocked):
    """Count complete paths only. A filtered successor does not create an exit."""
    best,done = {start:8},[]
    for u in nx.topological_sort(g):
        if u not in best or u[0] in blocked:
            continue
        if not g[u]:
            done.append(best[u]+exit_cost(u))
        for z in g[u]:
            best[z] = max(best.get(z,0),best[u]+edge(u,z))
    return max(done)


def price(g,start,ins,cost,target):
    from pwm_sample_state import edge_cycles
    assert phase(NUMBER)==112 and len(g)==17013
    assert poll.paths(g,start,ins,cost,target)==(poll.NORMAL,poll.QUIET)
    op = partial(q.steady.op,ins)
    assert [op(p) for p in (0xdf14,0xdf16)]==[('ldi','r24, 0x01'),('sts','0x04fc, r24')]
    for p,dest in ((0xdf1a,0xde32),(0xde3a,0xd294)):
        assert ins[p][1]=='call' and target(ins[p][2])==dest
    assert {z[0] for u in g if u[0]==0xdef8 for z in g[u]}=={0xdefa,0xdefc}
    # Normal warm conversion, X24 off, no heater frame, keys or publication.
    skip = q.SYNC|q.STOP|{0xde68,0xe020,0xdf9c,0xdf26,0xe14a,0xe102}
    assert skip<={u[0] for u in g}
    def finish(u):
        assert ins[u[0]][1]=='reti'
        return cost('reti')
    edge = partial(edge_cycles,ins,cost,target)
    ordinary,tick = [longest(g,start,edge,finish,skip|{p}) for p in (0xdefc,0xdefa)]
    assert (ordinary,tick)==(poll.QUIET[0],354)
    return tick


def bound(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    img = q.steady.Image(Path(archive))
    assert img.name=='2995' and img.z is not None
    with img.z, redirect_stdout(sys.stderr),patch.object(sys,'path',sys.path.copy()),patch.object(q,'prices',price):
        return q.linked(Path(root),img)


if __name__=='__main__':
    print('WAIT_RXCOMP',NUMBER,bound(*sys.argv[1:]))
