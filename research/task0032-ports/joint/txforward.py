"""X44 #2995, first TX after entering Timer1 with UDR0 still full."""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import later_pwm as pwm

later,again = pwm.later,pwm.again
late,ready = later.late,later.txready
BYTE,AFTER = later.BYTE,later.AFTER
BEFORE = later.WRITE+BYTE-1
ENTRY = later.WRITE+32+1+8+118
PRIOR_A = later.WRITE+32+1+121
LONG = {late.BRANCH,late.LONG,late.END}


def linked(g,start,ins,irq,*_):
    """Use with later.check and later_again.linked on the same image."""
    from pwm_sample_state import edge_cycles
    # later.check also checks the six PUSH instructions, the whole
    # Timer1 envelope, the active slot and the B/O phasing.
    later.late_clock.history(g,start,ins,irq,20)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    view = nx.subgraph_view(g,filter_edge=lambda u,v:ready.adc.MOVING.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    first, = (u for u in h if u[0]==ready.ENTRY)
    sites = {u for u in h if u[-1] and any(ins[v[0]][1]!='sei' for v in h.pred[u])}
    for u,v in h.edges:
        lo,hi = late.cycles(ins,irq,u,v),cost(u,v)
        assert 1<=lo<=hi
        h[u][v].update(lo=lo,hi=hi)
    assert nx.shortest_path_length(h,start,first,weight='lo')==118
    assert (ENTRY,BEFORE,BEFORE+1-ENTRY)==(201,681,481)
    low = nx.single_source_dijkstra_path_length(h,first,weight='lo')
    tails = later.suffixes(h,first,sites,blocked,cost,depth=137)
    clocks = {}
    for p,n in ready.PRIOR.items():
        targets = [u for u in sites if u[0]==p]
        # Earliest time excluding every ISR and latest local cost
        # through each mandatory opening, including optional sites.
        earliest = [min(low[v] for v in targets)]
        for k in range(1,min(n,8)+1):
            t,own = late.preceding(h,blocked,low,targets,k)
            assert own==tails[p][k]
            earliest.append(t)
        assert earliest==sorted(earliest,reverse=True)
        clocks[hex(p)] = dict(low=earliest,tail=tails[p])
    return clocks


def whole(pc,clock,price,*,without_a=False):
    """Envelope from the previous TX selection to the first in this Timer1."""
    assert price in (74,84)
    t = clock['tail']
    prefix = later.PREFIX.get(pc)
    top = 58785+BEFORE
    iterations = []
    while True:
        a = 0 if without_a else 1+(top-ENTRY)//ready.GAP
        b = 1+(top-1)//4096
        o = 1+(top-1)//16384
        r = (top+price-1)//BYTE
        grid = 850*b+87*o
        if top<4032:
            grid = 850
            # The next A needs a whole autonomous gap and at least
            # 121 clocks to return. For short corridors also bound
            # all work preceding a second A, omitting its own cost.
            if top<ENTRY+ready.GAP+121 or (
                    prefix and prefix[0]+233+111+grid+82*r<ready.GAP):
                a = min(1,a)
        k = 1+a+b+o+r
        # From clock 682 each mandatory opening consumes a senior.
        # If fewer than k exist, the tail reaches the first NOP.
        own = min(t[k],prefix[0]) if prefix else t[k]
        upper = BEFORE+own+111+233*a+grid+82*r
        if b>1 and upper-850<1+(b-1)*4096:
            upper -= 850
        iterations.append([top,k,own])
        if upper>=top:
            break
        top = upper
    assert ENTRY<=top<4032 and a<=1 and b==o==1 and k<=8
    return dict(maxElapsed=top,rx=r,slots=k,iterations=iterations)


def suffix(clock,price,r,a,b):
    """From the last mandatory vacancy or Timer3, both clear B, O and RX."""
    assert price in (74,84) and a in (0,1) and b in (0,1)
    while True:
        k = 1+a+2*b+r
        own = clock['tail'][k]
        top = 111+own+233*a+850*b+82*r
        allowed = (top+price-1)//BYTE
        if r<=allowed:
            return dict(slots=k,rx=r,own=own,maxElapsed=top)
        r = allowed


def site(pc,clock,price):
    initial = whole(pc,clock,price)
    absent = whole(pc,clock,price,without_a=True)
    r = initial['rx']
    if initial['slots']>ready.PRIOR[pc]:
        # At these two sites a TX can win without a single vacancy.
        assert pc in (ready.THIRD,ready.STEP)
        # The extra STEP opening at e7ba would require A itself.
        # With one A in Timer1 it is either that last opening or
        # absent, leaving at most two selections after A. At the
        # third NOP only one selection could follow A.
        assert later.PREFIX[ready.STEP]==(179,4)
        own = later.PREFIX[pc][0]
        two = pc==ready.STEP
        age = own+850+111*two
        after = own+111+87*two
        # With the last A before the first NOP, e7ba is unavailable.
        # Even if B occurred after A but before Timer1, count O once.
        # The most expensive three remaining charges are Timer3, O, RX.
        prior = BEFORE-PRIOR_A+own+111+87+82*two
        return dict(whole=initial,earliestA=AFTER-age,
                    orderedA=AFTER-max(after,prior),offerBy=0,offerByWithoutA=0)
    # At least one earlier mandatory opening could not be occupied by
    # a senior. Take the LAST such opening or a still later Timer3.
    # No earlier RX carry can cross it, even for an arbitrarily early
    # reoffer. All subsequent mandatory openings must charge seniors.
    all_work = suffix(clock,price,r,1,1)
    no_a = suffix(clock,price,r,0,1)
    no_b = suffix(clock,price,r,1,0)
    neither = suffix(clock,price,r,0,0)
    # A before the vacancy must return by 681. Otherwise discard A
    # and Timer3 itself from the post-A age. With B before that last
    # A only O can still be waiting. No B after vacancy implies no O.
    early = BEFORE-ENTRY-121
    age = max(early+no_a['maxElapsed'],all_work['own']+850+82*all_work['rx'])
    clean = no_b['own']+82*no_b['rx']
    if pc in later.PREFIX:
        # Even with a vacancy, no time before the initial opening
        # can belong to the age of an A dispatched at or after it.
        running = later.PREFIX[pc][0]+111+82*r
        age = min(age,running+850)
    # Also allow the last A before the vacancy, even before the
    # first NOP. Only a B AFTER the vacancy could invalidate this
    # branch. Any O and older RX are cleared by that opening.
    clean = max(clean,BEFORE-PRIOR_A+neither['maxElapsed'])
    ordered = max(clean,all_work['own']+87+82*all_work['rx'])
    return dict(whole=initial,vacancy=all_work,earliestA=max(1,AFTER-age),
                orderedA=max(1,AFTER-ordered),cleanA=max(1,AFTER-clean),
                nextB=4097-all_work['maxElapsed'],
                offerBy=clock['low'][all_work['slots']],
                offerByWithoutA=clock['low'][suffix(clock,price,absent['rx'],0,1)['slots']])


def phase_check(case,split,pc,s,price):
    """A B after the last vacancy must have been flagged strictly after it."""
    key = pc,pwm.HEAT
    assert case[2]==1 and set(case[10][pc])=={0}
    assert price<=case[10][pc][0] and s['nextB']>0
    bits = case[3][key]
    allowed = bits & ~pwm.phase.visible(2,s['nextB']-1)
    amended = (*case[:10],case[10]|{pc:{0:price}},*case[11:])
    bad = again.faults.independent(again.timer.Proof({}).rectangles,amended,key,split,verify=True)
    def need(mask):
        return 1+max((a for (a,_),m in bad.items() if m&mask),default=0)
    thresholds = need(allowed),need(bits)
    return dict(requiredA=list(thresholds),withB=allowed.bit_count(),phases=bits.bit_count(),
                covered=thresholds[0]<=s['orderedA'] and thresholds[1]<=s['cleanA'])


def qualify(case,split,caps,clocks,rows):
    """Independent conditional profiles. The unconditional mask is unchanged."""
    if not __debug__:
        raise RuntimeError('Assertions required')
    if case[2]!=1:
        return None
    assert {int(x,16) for x in clocks}==ready.PRIOR.keys()
    late.check(case,split)
    sites = {s:site(int(s,16),v,case[1]) for s,v in clocks.items() if int(s,16) not in LONG}
    assert all(r[0] in clocks for r in rows)
    active = [r for r in rows if r[0] in sites]
    def profile(field):
        return {s:dict(earliestA={again.PROFILE:v[field]}) for s,v in sites.items()}
    def count(items):
        return [len(items),sum(r[2] for r in items)]
    remaining = later.residual(active,profile('earliestA'),again.PROFILE)
    peer = dict(model=case[:3],sites=profile('orderedA'))
    checked = again.qualify(case,split,caps,peer,active,check_margins=False)
    assert checked.pop('margins')==[] and checked.pop('profile')==again.PROFILE
    phase = {}
    for name,prices in (('settled',again.SETTLED),('noClockNoPauseStablePins',again.STABLE)):
        kept = checked[name].copy()
        for row in checked[name]:
            pc = int(row[0],16)
            if pc in (pwm.WAIT,again.RESUME) and int(row[1],16)==pwm.HEAT:
                p = phase_check(case,split,pc,sites[row[0]],prices[pc])
                phase.setdefault(name,{})[row[0]] = p
                if p['covered']:
                    kept.remove(row)
        checked[name+'AfterPhase'] = kept
    def offers(field):
        limits = sorted({v[field] for v in sites.values() if v[field]>0})
        return [[n,*count([r for r in active if sites[r[0]][field]<n])] for n in limits]
    return dict(firstTX=True,offerBy=BEFORE+1-ENTRY,sites=sites,any=count(active),
                earlier=offers('offerBy'),earlierWithoutA=offers('offerByWithoutA'),
                withA=count(remaining),ordered=checked,phase=phase,releaseProof=False)
