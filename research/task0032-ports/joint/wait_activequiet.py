"""X44 #2995. Exclude a nearby prior TX without COMPB, on the linked inner X."""
from functools import partial
import json
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activecut as cut, wait_activegap as gap

active = gap.active
STEP,WRITE,SPACING = gap.later.BYTE,gap.later.WRITE,gap.later.txready.GAP
A,U,R = 233,84,82


def limit(depth,own,old):
    """Count previous writes and reads. The target byte ends during the final TX."""
    if type(depth) is not int or type(own) is not int or not 1<=depth<=95 or not depth<=own<=179:
        raise ValueError('Unverified depth or cost')
    if type(old) is not int or old not in range(4):
        raise ValueError('At most three pending RX bytes')
    assert (STEP,WRITE,SPACING)==(640,42,2470)
    seq = [own+depth*max(A,U,R)]
    while True:
        t = seq[-1]
        a = 1+t//SPACING
        # The first byte cannot enter the shifter before the UDR store.
        # All previous writes must have entered before the final choice.
        p = 0 if t<WRITE else 1+(t-WRITE)//STEP
        new = (t+U-1)//STEP
        cap = own+a*A+p*U+(old+new)*R
        if cap>=t:
            break
        seq.append(cap)
    assert a<=1 and p<=2 and new<=1 and t<=908
    # From an earlier TX or a free opening the receiver was clear.
    two = own+A+2*U+new*R
    assert two<WRITE+STEP
    # No second earlier TX. A free opening before P implies the
    # shifter could not be ready again at T until at least F+640.
    free = own+A+U+new*R
    assert free<STEP
    # One A, at most old+new RX prior to P. A free opening is
    # unavoidable if there is at least one further opportunity.
    reserve = a+old+new+1
    return dict(depth=depth,own=own,old=old,iterations=seq,earlierTX=p,
                two=two,free=free,reserve=reserve,excluded=max(0,depth-reserve))


def linked(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    earlier = gap.linked(g,start,ins,irq)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    rules = active.RULES
    view = nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    pulse = {u for u in nx.descendants(view,start) if u[0]==active.X}
    assert len(pulse)==3
    after = set().union(*(nx.descendants(view,u) for u in pulse))
    branch = view.subgraph(after)
    def back(pc,n):
        end, = (u for u in after-blocked if u[0]==pc)
        return gap.suffix(branch,{end},blocked,cost,n)
    cli = back(active.CLI,95)
    jump = back(active.JUMP,94)
    assert cli[:25]==earlier['suffix'] and cli[-1]==179
    assert jump==[t-2 for t in cli[1:]]
    return {hex(active.CLI):cli,hex(active.JUMP):jump}


def run(root,archive):
    if not __debug__:
        raise ValueError('Enable assertions')
    rows = []
    def inspect(g,start,ins,irq,*args):
        rows.append(linked(g,start,ins,irq))
    cut.resume.d.solo_tx_phase.run(root,archive,follow=inspect)
    times, = rows
    return dict(archive=cut.s.fault.m.ARCHIVE,times=times,
                bounds={key:[limit(n,costs[n-1],old) for n in (24,25,len(costs))
                             for old in (2,3)] for key,costs in times.items()},
                conditional=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVEQUIET',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
