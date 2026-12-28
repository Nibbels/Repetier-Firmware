"""RF2000-X44 #2995, no skipped ADC conversion in a running queue window.

After solo_timer_carry.py, solo_m400_timing.py and solo_steady_timer0.py.
Arguments as for solo_tx_grid.py. Preserve all conditional entry premises.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

import solo_steady_timer0 as steady
import solo_tx_grid as grid
import solo_tx_queue as queue

ARM = grid.carry.ARM
OPEN = 0xe7a0
# Keep queued motion but do not restrict nominal Z.
MOVING = {k:v for k,v in queue.PRINT.items() if k != 0x2d248}


def arm_groups(g, blocked):
    """Two arm writes with an intervening A require an enabled boundary.

    From the first write up to a third A, at most two guaranteed openings
    can pass. Delayed I=1 instructions are included as possible A sites.
    """
    starts = [u for u in g if u[0] == ARM]
    assert len(starts) == 19 and all(not u[-1] for u in starts)
    seen = set()
    todo = [(v,0,False) for u in starts for v in g[u]]
    found = set()
    while todo:
        u,n,enabled = todo.pop()
        state = (u,n,enabled)
        if state in seen:
            continue
        seen.add(state)
        if u[0] == ARM:
            found.add((u[1][-1],n,enabled))
            continue
        n += int(u not in blocked)
        if n <= 2:
            todo.extend((v,n,enabled or bool(u[-1])) for v in g[u])
    assert found == {(0x2d4fe,0,False)}


def finish(g, ins, irq, choices):
    """Maxima from an arbitrary interrupted or resumed instruction in T1.

    A path ends either just before its next guaranteed admission or at
    the old RETI. Keep paths with and without a possible arm separate.
    No extra closed work after RETI is hidden in this part of the proof.
    """
    from pwm_sample_state import edge_cycles

    blocked = irq['admission_blocked_states'](g,ins)
    arm_groups(g,blocked)
    reverse = list(reversed(list(nx.topological_sort(g.subgraph(blocked)))))
    entries, forced = queue.edges.implications(g,ins,irq,reverse)
    queue.extend(choices,g,ins,irq,reverse,entries,forced)
    costs = {u:[(v,edge_cycles(ins,irq['cost'],irq['target'],u,v))
                for v in g[u] if choices.get(u[0],v[0]) == v[0]] for u in g}
    assert {ins[u[0]][1] for u in g if not costs[u]} == {'reti'}
    first, = (u for u in g if u[0] == OPEN)
    assert not any(u[0] == ARM for u in nx.ancestors(g,first))
    assert sorted(u[0] for u in g if OPEN<=u[0]<=OPEN+8 and u not in blocked)==[
        0xe7a4,0xe7a6,0xe7a8]
    reached = {first}
    todo = [first]
    while todo:
        for v,_ in costs[todo.pop()]:
            if v not in reached:
                todo.append(v)
                reached.add(v)
    assert len(reached)==(30284 if choices is MOVING else 30239)
    last = {u:{(False,False):0} for u in reached}
    totals = []
    for k in range(3):
        now = {u:last[u] for u in reached if u not in blocked}
        marked = {}

        def step(u, restrict=False):
            if not costs[u]:
                return {(True,False):5}
            result = {}
            for v,c in costs[u]:
                values = now[v]
                if restrict:
                    test,child = forced[u]
                    if u[0]==test and v[0]!=child:
                        continue
                    if forced.get(v)==forced[u]:
                        values = marked[v]
                for (ret,arm),time in values.items():
                    key = (ret,arm or u[0]==ARM)
                    result[key] = max(result.get(key,-1),time+c)
            assert result
            return result

        for u in reverse:
            if u not in reached:
                continue
            if u in forced:
                marked[u] = step(u,True)
            now[u] = marked[u] if u in entries else step(u)
        last = {u:now[u] if u in blocked else step(u) for u in reached}
        maximum = {}
        for result in last.values():
            for key,t in result.items():
                maximum[key] = max(maximum.get(key,0),t)
        # No returning path can arm, even if two selections intervened.
        assert maximum.keys()=={(False,False),(False,True),(True,False)}
        totals.append((max(maximum[False,False],maximum[False,True]),maximum[True,False]))
    assert totals == ([(1127,676),(1138,877),(1140,878)] if choices is MOVING else
                      [(1127,676),(1138,681),(1140,683)])
    print('ADC_T1',len(reached),totals,flush=True)
    return totals


def cuts(costs, wait, fg):
    # No foreground E-arm. If T1 returns, it has not armed A either.
    # Otherwise one extra selection may follow an E-arm inside T1.
    assert grid.A==236 and grid.GRID==4096
    normal = max(costs)
    stay = 111+max(wait[k][0]+k*grid.A for k in range(3))
    leave = 111+max(wait[k][1] for k in range(2))+grid.A+fg+404
    plain = 111+grid.A+1006+404
    selection = max(stay,leave,plain)
    assert selection+236 < 101+64*37+1 == 2470
    return (stay,leave,plain),selection+normal,4096+153+72-14*128-selection-normal


def coverage(rows, full, light):
    # Classify by n modulo 32 at the next B. For each of the 16,384
    # overflow phases each of the eight possible epochs is counted once.
    parts = grid.geometry()
    for pos,region in enumerate(parts):
        for p in range(1,grid.PERIOD+1):
            if not (region >> (p-1)) & 1:
                continue
            b = 1+((p+63) % grid.GRID)
            events = [(4*epoch+(b-p-64)//grid.GRID)%32 for epoch in range(8)]
            assert set(events)==set(range(pos,32,4))
    assert len(rows)==197
    result = []
    for price in (full,(full[0],*light[1:]),light):
        ok = [sum(region & grid.allowed(t,b) for region,b in zip(parts,price,strict=True))
              for t in rows.values()]
        result.append((sum(x==grid.FULL for x in ok),sum(x.bit_count() for x in ok)))
    # n=0 for one of the eight epochs when the next B is in class 0.
    # In all other classes remove ADC publication for every epoch.
    old,aligned,ordinary = result
    assert old[1] <= aligned[1] <= ordinary[1]
    gained = aligned[1]+7*ordinary[1]-8*old[1]
    print('ADC_TX',len(rows),result,gained,flush=True)
    return gained


def run(root,observer,archive):
    waits, tables = [], []

    def inspect(g,start,ins,irq,gate,prior,passed):
        assert gate['entryBeforeGateUpperCycles']==390 and gate['gateEntry']==hex(OPEN)
        waits.extend(finish(g,ins,irq,c) for c in (MOVING,queue.PRINT))
        for choices in (queue.READY,queue.PRIMARY):
            current = queue.edges.prefixes(g,ins,irq,prior,gate,refine=partial(queue.extend,choices))
            relevant = queue.reachable(g,start,ins,choices)
            assert len(relevant)==2661
            tables.append({pc:current[pc] for pc in relevant-passed})

    grid.phase.run(root,archive,follow=inspect)
    nominal, planar = waits
    prior = grid.pwm
    polls = []

    def pwm(g,start,ins,target,q):
        prior(g,start,ins,target,q)
        grid.carry.adc(g,start,ins,target,q['eventCostDiagnostic'])
        polls.append(steady.pwm(g,start,ins))

    with patch.object(grid,'pwm',pwm):
        extra = grid.profile(root,observer,archive)
    assert polls == [(153,72)]
    full,light = grid.prices(extra),grid.prices(extra,adc=False)
    assert full == (724,835,793,793) and light == (356,467,425,425)
    price = (full[0],*light[1:])
    for wait,cap in ((nominal,176),(planar,372)):
        for fg in (cap-47,cap):
            times,end,slack = cuts(price,wait,fg)
            print('ADC_READY',fg,times,end,slack,flush=True)
            assert end<4096 and slack==1+cap-fg
        assert cuts(price,wait,cap+1)[2]==0
        assert cuts(full,wait,cap-47)[2]<0
    assert [coverage(rows,full,light) for rows in tables] == [596397,559658]
    print('ADC_GRID',grid.m.COMMIT,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
