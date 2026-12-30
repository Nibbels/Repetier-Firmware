"""X44. Force an earlier UDRE service in a productive inner X interrupt."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activequiet as quiet

gap,active = quiet.gap,quiet.active
live = gap.live
DEPTH = 15
A,B,O,R = quiet.A,max(gap.GRID),gap.later.carry.O,quiet.R


def bound(depth,own):
    """If UDRE was already visible and never serviced, who could fill the slots?"""
    if type(depth) is not int or type(own) is not int or not 1<=depth<=own<=44:
        raise ValueError('Bad window')
    assert (A,B,O,R,quiet.SPACING,quiet.STEP)==(233,850,87,82,2470,640)
    seq = [own+depth*max(A,B,O,R)]
    while True:
        t = seq[-1]
        # Admit a pending B, O and three pending RX at the first opportunity
        # IN ADDITION to a release of each at time zero. No target RX needed.
        counts = (1+t//quiet.SPACING,2+t//4096,2+t//16384,4+t//quiet.STEP)
        cap = own+sum(x*y for x,y in zip(counts,(A,B,O,R),strict=True))
        if cap>=t:
            break
        seq.append(cap)
    return dict(iterations=seq,counts=counts,slots=sum(counts))


def classify(minimum,own,ready):
    if any(type(x) is not int or x<0 for x in (minimum,own,ready)):
        raise ValueError('Bad clocks')
    return minimum-own>ready and bound(DEPTH,own)['slots']<DEPTH


def linked(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    earlier = gap.linked(g,start,ins,irq)
    upper = partial(edge_cycles,ins,irq['cost'],irq['target'])
    def lower(u,v,_):
        # A coincident taken/fallthrough edge is charged two by edge_cycles.
        # It can cost one. Keep that minimum in the shortest path instead.
        n,op,arg = ins[u[0]]
        if op.startswith('br') and op!='break' and irq['target'](arg)==u[0]+n:
            return 1
        return upper(u,v)
    h = nx.subgraph_view(g,filter_edge=lambda u,v:active.RULES.get(u[0],v[0])==v[0])
    dist = nx.single_source_dijkstra_path_length(h,start,weight=lower)
    pulse = {u for u in dist if u[0]==active.X}
    assert len(pulse)==3
    after = set().union(*(nx.descendants(h,u) for u in pulse))
    blocked = irq['admission_blocked_states'](g,ins)
    out = {}
    for site,shift in ((active.CLI,0),(active.JUMP,2)):
        end, = (u for u in after-blocked if u[0]==site)
        rev = nx.single_source_dijkstra_path_length(h.reverse(copy=False),end,
                                                   weight=lambda v,u,d:lower(u,v,d))
        ways = sorted((dist[u],rev[u]) for u in pulse)
        assert ways==[(x,315-shift) for x in (381,416,421)]
        minimum = min(a+b for a,b in ways)
        # Without the pulse, short paths exist. Never use an unrestricted
        # entry-to-exit distance as evidence for an inner step or vice versa.
        assert dist[end]==277-shift
        suffix = gap.suffix(h.subgraph(after),{end},blocked,upper,DEPTH)
        assert suffix[-1]==24 and earlier['suffix'][DEPTH-1]==24
        assert classify(minimum,suffix[-1],quiet.STEP)
        out[hex(site)] = dict(viaX=ways,unfiltered=dist[end],minimum=minimum,own=suffix[-1],
                              first=minimum-suffix[-1],**bound(DEPTH,suffix[-1]))
    return out


def graph(args):
    rows = []
    base = live.entry.linked
    def inspect(g,start,ins,irq):
        rows.append(linked(g,start,ins,irq))
        return base(g,start,ins,irq)
    with patch.object(live.entry,'linked',inspect):
        _,pcs = live.linked(*args)
    row, = rows
    return row,pcs


def run(root,*paths,jobs=4):
    if not __debug__ or type(jobs) is not int or not 1<=jobs<=4:
        raise ValueError('Active assertions and one to four jobs required')
    root,*paths = [Path(p).resolve() for p in (root,*paths)]
    live.pair.bind(paths)
    args = [(root,paths[0],i,path) for i,path in enumerate(paths)]
    with ProcessPoolExecutor(jobs) as pool:
        rows = list(pool.map(graph,args))
    live.pair.bind(paths)
    entry,pcs = rows[0]
    assert len(rows)==4 and all(row==rows[0] for row in rows)
    return dict(images=live.pair.ORDER,vectorAddresses=len(pcs),sites=entry,window=DEPTH,
                entryOffer=quiet.STEP,conditional=True,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('source')
    parser.add_argument('images',nargs=4,metavar='ZIP')
    parser.add_argument('--jobs',type=int,default=4)
    arg = parser.parse_args()
    print(json.dumps(run(arg.source,*arg.images,jobs=arg.jobs),sort_keys=True))
