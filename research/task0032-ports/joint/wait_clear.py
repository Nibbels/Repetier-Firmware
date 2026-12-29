"""X44. Empty queue and already settled correction at the heater boundary."""
from contextlib import redirect_stdout
from functools import partial
from pathlib import Path
import json
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_adc_idle as idle
from joint import grant_clock, wait_live as live, wait_replay, wait_reverse

entry = live.entry
ORIGINAL = entry.linked
TIGHT = idle.FRESH|{0xe716:0xe780,0xe796:0xe798}
SETTLED = idle.IDLE|entry.ROUTES['settled']|{0x30f8e:0x30f90}


def path(g,origin,destination,choices,cost,initial):
    view = nx.subgraph_view(g,filter_edge=lambda u,v:choices.get(u[0],v[0])==v[0])
    nodes = nx.descendants(view,origin)|{origin}
    if destination:
        nodes &= nx.ancestors(view,destination)|{destination}
    cut = view.subgraph(nodes)
    longest = {origin:initial}
    for u in nx.topological_sort(cut):
        for v in cut[u]:
            longest[v] = max(longest.get(v,0),longest[u]+cost(u,v))
    assert set(longest)==nodes
    return longest


def verify(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    assert idle.idle(g,ins,irq)==(662,676)
    assert grant_clock.linked(ins,irq)==[392,501,516]
    blocked = irq['admission_blocked_states'](g,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    source, = (u for u in g if u[0]==0xec26)
    finish, = (u for u in g if u[0]==0xe7a8)
    assert ins[0xe716][1]=='breq' and irq['target'](ins[0xe716][2])==0xe780
    assert [ins[t][1] for t in (0xe6fe,0xe702,0xe706,0xe70a,0xe70e,0xe710,0xe712,0xe714)]==[
        'lds','lds','lds','lds','cp','cpc','cpc','cpc']
    assert ins[0xe796][1]=='sbis' and ins[0xe798][1]=='rjmp'
    assert ins[0x30f8e][1]=='brne' and irq['target'](ins[0x30f8e][2])==0x30fb0
    old = path(g,source,None,SETTLED,cost,0)
    assert len(old)==211 and set(old)-{source}<=blocked
    assert {0xec84,0xebf0,0x30f8e,0x30f90}<={u[0] for u in old}
    leaves = [(u[0],t) for u,t in old.items() if not g[u]]
    assert leaves==[(0xe6a2,312)] and ins[0xe6a2][1]=='reti'
    assert all(any(v in old for v in g[u]) for u in old if g[u])
    fresh = []
    for choices in (idle.FRESH,TIGHT):
        prefix = path(g,start,finish,choices,cost,8)
        opened = sorted((u[0],t) for u,t in prefix.items() if u not in blocked)
        assert [p for p,t in opened]==[0xe7a4,0xe7a6,0xe7a8]
        fresh.append([t for p,t in opened])
    assert fresh==[[202,203,204],[168,169,170]]
    return dict(suffix=leaves[0][1]+5,states=len(old),fresh=fresh)


def limits(grant,prefix,a,tx=84):
    """Force an RX gap using at most three consecutive fresh openings."""
    if min(grant,prefix,tx)<=0 or a<0 or tx>84:
        raise ValueError('Bad bound')
    # Once RX is pending only A and one Timer1 can precede it in
    # these phases. Charge all resume gaps at two clocks, also in T1.
    base = tx+317+grant+prefix+a
    first = base+2*bool(a)+33
    count = 3-bool(a)
    last = base+(count-1+bool(a))*2+count*82
    return dict(first=first,last=last,count=count,
                covered=first<1280 and last<min(count*640,1532))


def check(root,*paths):
    if not __debug__ or len(paths)!=4:
        raise ValueError('Expected four images and active assertions')
    observed = []
    def observe(g,start,ins,irq):
        result = ORIGINAL(g,start,ins,irq)
        observed.append(verify(g,start,ins,irq))
        return result
    with patch.object(entry,'linked',observe),redirect_stdout(sys.stderr):
        occupied = live.check(root,*paths,jobs=1)
    assert wait_replay.digest(occupied)=='0858e32d3c98708926ac6a6bb5130c851320b2f1f92ee7d284fcf831831d377e'
    assert len(observed)==4 and all(v==observed[0] for v in observed)
    old = observed[0]
    assert old['suffix']==317 and wait_reverse.COST['empty']==145
    off = limits(516,old['fresh'][0][-1],0)
    empty = limits(392,old['fresh'][1][-1],145)
    assert off['covered'] and empty['covered']
    return dict(builds=list(live.pair.ORDER),timer=old,off=off,empty=empty,
                conditional=True,firstGapOnly=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
