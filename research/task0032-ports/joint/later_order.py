"""X44 #2995, at least one A since both the preceding TX and the last B."""
from copy import deepcopy
from functools import partial
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import later, later_again

B_MIN = 232
PROFILE = later_again.PROFILE


def linked(ins,irq,archive):
    code = later.recheck.cache.builds.inspect(archive).flash[:247316]
    graph,_ = later.timer_phase.irq_graph(code,22)
    start, = (u for u in graph if not graph.pred[u])
    end, = (u for u in graph if not graph[u])
    assert ins[end[0]][1]=='reti'
    cost = partial(later.late.cycles,ins,irq)
    # B contains loops. The reverse distances prove a lower bound
    # edge by edge, including the back edges. Verify attainability too.
    path = nx.shortest_path(graph,start,end,weight=lambda u,v,d:cost(u,v))
    reverse = nx.single_source_bellman_ford_path_length(
        graph.reverse(copy=False),end,weight=lambda v,u,d:cost(u,v))
    assert reverse[end]==0 and len(reverse)==len(graph)
    assert all(reverse[u]<=cost(u,v)+reverse[v] for u,v in graph.edges)
    assert reverse[start]==sum(cost(u,v) for u,v in zip(path,path[1:]))
    assert 8+reverse[start]+5==B_MIN
    return B_MIN


def gap(price,site,trace):
    # The preceding TX wrote UDR0. Allow B before the last A. If A
    # was before the lookback, B and that A have already returned.
    # Otherwise all time following A fits in the suffix itself.
    top = trace['maxElapsed']
    t,k,tail = trace['iterations'][-1]
    assert 0<top==t<4032 and price in (74,84)
    r = (top+price-1)//later.BYTE
    assert k>=2+r and tail>=0
    before = later.WRITE+later.BYTE-1
    oldest = 75+B_MIN+121
    own = max(0,before-oldest)+tail
    if 'own' in site:
        own = min(own,site['own'])
    # One O, at most r earlier RX and a Timer3 can remain after A.
    age = own+87+82*r+111
    known = site['earliestA']
    with_b = max(known['offeredWithA'],later.AFTER-age)
    # Union of cases with B before the last A and no B whatsoever.
    return min(with_b,known[PROFILE])


def qualify(case,split,caps,peer,rows):
    assert case[:3]==tuple(peer['model']) and case[2]==1
    profile = deepcopy(peer)
    gaps = {}
    for pc,site in profile['sites'].items():
        trace = peer['offerBounds'][pc]['lastWithA']
        gaps[pc] = gap(case[1],site,trace)
        site['earliestA'][PROFILE] = gaps[pc]
    result = later_again.qualify(case,split,caps,profile,rows,check_margins=False)
    assert result.pop('margins')==[] and result['pairs']>=len(later.residual(rows,peer['sites'],PROFILE))
    assert result.pop('profile')==PROFILE
    return dict(**result,earliestA=gaps,allowBeforeLastA=True)
