"""X44 #2995, conditional first gap for all three TX origins in the two-slot model."""
from functools import partial
from pathlib import Path
import json
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_early as early, wait_slots as trial

due = early.s.due
A,R,READ,POP = early.A,early.R,early.READ,early.POP
FRAME = 640
SITES = ('old','first','last')


def split(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    rules = due.slots.axes.adc.MOVING
    view = nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    blocked = irq['admission_blocked_states'](g,ins)
    node = partial(due.compare.dms.retire.node,h)
    old,site,end = map(node,(0xec26,trial.SITE,0xe6a2))
    wait = nx.restricted_view(h,[u for u in h if u[0]==0xebf0],[])
    assert ins[old[0]][1]=='cli' and ins[end[0]][1]=='reti'
    assert ins[0xecd6][1]=='cpse' and irq['cost']('reti')==5
    def segment(u,v,count):
        nodes = nx.descendants(wait,u)&nx.ancestors(wait,v)|{u,v}
        m = nx.DiGraph(wait.subgraph(nodes))
        assert nx.has_path(m,u,v) and nx.is_directed_acyclic_graph(m)
        assert len(nodes)==count and nodes-blocked==({old} if u==old else set())
        if v==site:
            assert {x[0] for x in m.pred[v]}=={0xecd6}
        for x,y in m.edges:
            m[x][y]['ticks'] = edge_cycles(ins,irq['cost'],irq['target'],x,y)
        return nx.dag_longest_path_length(m,'ticks')
    prefix,tail = segment(old,site,125),segment(site,end,393)+5
    assert (prefix,tail)==(140,509)
    return prefix,tail


def cases(site,tx,prefix,tail,heater):
    """Charge at most one A. Only continue with another RX if a gap is not proved."""
    assert site in SITES and 0<tx<=84 and (A,R,READ,POP)==(231,82,33,2)
    if site=='old':
        # SEI and one NOP. The pending byte outprioritizes another TX or ADC.
        q = tx+prefix+2
        assert q+A+1+R<FRAME+1
        return [(q,),(q+A+1,)]
    rows = []
    def foreground(t,used,picks):
        if not used:
            foreground(t+A+POP,True,picks)
        picks = picks+(t,)
        assert len(picks)<=3 and t+READ<1+(len(picks)+1)*FRAME
        if t+R<1+len(picks)*FRAME:
            rows.append(picks)
        else:
            foreground(t+R+POP,used,picks)
    if site=='first':
        # After TX, resume NOP. RX wins here or A takes this last selection.
        q = tx+1
        assert q+R<FRAME+1
        rows.append((q,))
        foreground(q+A+1+tail+heater,True,())
    else:
        # After TX, resume CLI. No additional choice before the foreground.
        foreground(tx+1+tail+heater,False,())
    return rows


def bounds(tx,prefix,tail,heater):
    orders = {site:cases(site,tx,prefix,tail,heater) for site in SITES}
    first = {site:max(seq[0] for seq in rows)+READ for site,rows in orders.items()}
    last = max(seq[-1] for rows in orders.values() for seq in rows)
    assert max(first.values())<=1280 and last<1532 and last+R<1921
    # When the first gap still needs the return to the heater, the old TX
    # cannot be the origin. Both new origins are downstream of the Z test.
    reti = tx+1+A+1+tail
    floor = last+1
    assert reti+179<1025 and reti<floor<2470
    assert all((65536-65531)*256-phase>reti+179 for phase in range(256))
    counter = due.bound(floor)['tx']
    return dict(first=first,lastSelection=last,timer=floor,tcnt1=counter,
                agePlusCounter=counter+due.age_limit(counter,floor),
                phases=early.phase_count(floor),orders=orders,lastTimer3Test=reti+179)


def nested(tx,prefix,*,conditional):
    """Old TX only. A positive retest excludes TX even at the last selection."""
    if type(conditional) is not bool or not 1<=tx<=84:
        raise ValueError('Expected old TX and an explicit choice of tests')
    # Positive RXC path from solo_guard_hits: LDS, skip a one-word RJMP,
    # SEI and NOP. The following CLI runs after the selected ISR.
    lead = 6 if conditional else 2
    first = tx+prefix+lead
    last = first+A+1+(lead if conditional else 0)
    assert last+R<FRAME+1
    return dict(firstSelection=first,lastSelection=last,firstRead=last+READ,
                firstGap=last+R,timer0Floor=last+1,phases=early.phase_count(last+1))


def linked(g,start,ins,irq,*_,archive):
    prefix,tail = split(g,start,ins,irq)
    assert early.w.g.grant_clock.linked(ins,irq)==[392,501,516]
    assert early.s.stop.zmove_wait.linked(ins,irq)['paths']==[61,74,78,84]
    due.anchors(ins,irq)
    assert due.cadence()[0]==6002
    for p,op in zip(range(trial.WINDOW[2],0xec16,2),('sei','nop','nop','cli'),strict=True):
        assert ins[p][1]==op and irq['cost'](op)==1
    # Repeat the ownership and pulse-store checks on the original graph.
    table = due.slots.bounds(g,start,ins,irq,unrestricted=True)
    assert due.wait.bounds(g,start,ins,irq,table,archive)[0xec26]=={0:625}
    rows = {tx:bounds(tx,prefix,tail,392) for tx in (61,74,78,84)}
    assert rows[84]['first']==dict(old=491,first=1251,last=1252)
    assert rows[84]['timer']==1388 and rows[84]['phases']==10772
    old = {key:nested(84,prefix,conditional=(key=='tested')) for key in ('fixed','tested')}
    assert old['fixed']['firstRead']==rows[84]['first']['old']
    assert old['tested']['firstRead']==501 and old['tested']['phases']==14448
    return dict(prefix=prefix,tail=tail,byTX=rows,oldOnly=old,firstGapOnly=True,conditional=True,
                scheduleExperiment=True,compiledChange=False,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


def check(root,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    root,archive = (Path(s).resolve() for s in (root,archive))
    reports = []
    def observe(*args):
        reports.append(linked(*args,archive=archive))
    due.solo_tx_phase.run(root,archive,follow=observe)
    result, = reports
    return result


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('wait_slot_bound.py SOURCE 2995.zip')
    print('WAIT_SLOT_BOUND',json.dumps(check(*sys.argv[1:]),sort_keys=True))
