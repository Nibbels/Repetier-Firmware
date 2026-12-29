"""X44 RX service bounds from one expansion of the admissible orders.

The input must already have passed the original joint timer check and
solo_auto_uart / solo_auto_reentry. Bounds restrict *selection* times,
including pending interrupts, from the nested TX origin, in CPU clocks.
"""
from collections import Counter
from functools import cache, partial, reduce
from operator import or_

import solo_auto_cost as cost
import solo_auto_paths as paths
import solo_auto_reentry as reentry
import solo_tx_fg_terminal as terminal

chain, clock, dms = cost.chain, cost.clock, cost.dms
# Successful RX choices must precede 2560 - 82. In [1,2531], the top
# value can therefore encode an event that was not needed for a failure.
LIMIT = 2531


def corners(rectangles):
    """Maximal elements of the downward-closed set of failing lower bounds."""
    result = []
    for a,t in sorted(set(rectangles),reverse=True):
        if not result or t>result[-1][1]:
            result.append((a,t))
    return tuple(reversed(result))


def sufficient(bad, first=1):
    """All minimal sufficient joint lower bounds within the checked domain."""
    result = []
    a = first
    for end,top in (*bad,(LIMIT,0)):
        if a<=end and top<LIMIT:
            result.append((a,top+1))
        a = max(a,end+1)
    return tuple(result)


def covered(bad,a,t):
    assert 1<=a<=LIMIT and 1<=t<=LIMIT
    return not any(a<=x and t<=y for x,y in bad)


@cache
def profiles(row, active, returns, pending, gap, kind, limit=None):
    """Preserve the first Timer1 entry index. Earlier profiles can matter."""
    walk = chain.walks if limit is None else partial(terminal.limited,limit=limit)
    if kind == 'wait':
        walk = partial(reentry.profiles, walk)
    elif kind:
        walk = partial(clock.profiles,walk,kind=kind)
    for_sort = set()
    for seq in walk(row,active,dict(returns),pending,gap):
        index = next((i for i,(f,u) in enumerate(zip(row,seq,strict=True)) if u!=f),7)
        assert all(u>=f for f,u in zip(row[:index+1], seq[:index+1], strict=True))
        for_sort.add((seq,index))
    return tuple(sorted(for_sort))


def e_slots(p, j, i, limit):
    """Eligible A/B/O/R positions for COMPA before a mandatory disarm."""
    if p in (0x33070,0x33072):
        # Bit 3 already set on entry (solo_tx_fg_inhibit).
        return 0
    if limit is not None:
        # Only the KILL branch of solo_auto_heat. The no-cut branch
        # keeps all opportunities, including a pending Timer1.
        assert terminal.LEVEL[p]==limit
        level=limit
    else:
        # Two unconditional revokes (solo_tx_fg_disarm), including
        # the IN just before CLI. Earlier branches may skip the CLI.
        level={0xf08c:0,0x2b4f8:0,0xf08a:1,0x2b4f6:1}.get(p,7)
    # A fresh entry before the CLI can add its own nested slots. Keep
    # every opportunity in that case, even if it later returns early.
    return 7 if i<level else min(7,j+level)


def timelines(case, key, split, limit=None):
    _,tx,first,pairs,table,adjusted,short,fresh,rows,prices,costs,inside,gap,pending = case
    pc,p = key
    empty = pc in dms.NULL
    cap = adjusted.get(p,table[p]) if empty else table[p]
    active, returns = (short,{}) if empty else fresh
    kind = cost.transition(pc,p)
    for row in paths.profiles_for(split,p,cap):
        histories = profiles(row,tuple(active),tuple(returns.items()),tuple(pending),gap,kind,limit)
        for j,t in costs[pc].items():
            prefix = tuple(min(x,y,t-5) for x,y in
                           zip(rows[pc][:j],inside.get(pc,rows[pc])[:j],strict=True))
            for seq,i in histories:
                times = prefix + tuple(t+x for x in seq[:7-j])
                # Column bounds can fall after a fresh invocation ends.
                # Preserve the old checker's entry and return alternatives.
                assert len(times)==7 and min(times)>0
                # A new T1 consumes no A/B/O/R slot. Its selection precedes
                # the first charged instruction of that T1. Add all prior
                # services, including those before the old RETI, below.
                when = (j+i,t+row[i]) if j+i<7 else (7,0)
                yield times,when,e_slots(p,j,i,limit)


def failures(times,when,b,tx,first,mask,slots=7,a_cost=233,o_cost=87):
    """Expand only feasible prefixes. Return a mask for each bad rectangle."""
    found = {}
    i,base = when
    def visit(k,r,used,paid,a,t,bits):
        if not bits:
            return
        if k==i:
            t = base+paid
        tick = times[k]+paid
        if tick+33 >= (r+2)*640 or tick+82 >= 2560:
            # At any such position RX itself is an admissible next choice.
            key = min(a,LIMIT),min(t,LIMIT)
            found[key] = found.get(key,0) | bits
            return
        if tick+82 >= (r+1)*640:
            visit(k+1,r+1,used,paid+82,a,t,bits)
        if not used&1 and tick>=first and k<slots:
            visit(k+1,r,used|1,paid+a_cost,tick,t,bits)
        if not used&2:
            visit(k+1,r,used|2,paid+b,a,t,bits & chain.phase.visible(2,tick))
        if not used&4:
            visit(k+1,r,used|4,paid+o_cost,a,t,bits & chain.phase.visible(4,tick))
    visit(0,0,0,tx,LIMIT,LIMIT,mask)
    return found


def independent(times,when,b,tx,first,mask,slots=7,a_cost=233,o_cost=87):
    """All 210 permutations, using first visibility deadlines, no prefix DP."""
    found = {}
    i,base = when
    charge = dict(A=a_cost,B=b,O=o_cost,R=82)
    for order in chain.grid.ORDERS:
        limits = dict(B=chain.phase.PERIOD, O=chain.phase.PERIOD)
        paid,r,a,t = tx,0,LIMIT,LIMIT
        for k,event in enumerate(order):
            tick = paid+times[k]
            if i==k:
                t = min(LIMIT,base+paid)
            if event=='R':
                r += 1
                if tick+33 >= (r+1)*640 or tick+82 >= 2560:
                    bits = mask & chain.phase.mask(limits['B'],limits['O'])
                    if bits:
                        found[a,t] = found.get((a,t),0) | bits
                    break
                if tick+82 < r*640:
                    break
            elif event=='A':
                if tick<first or k>=slots:
                    break
                a = min(LIMIT,tick)
            else:
                limits[event] = tick
            paid += charge[event]
        else:
            raise AssertionError(order)
    return found


def dominates(left,right):
    # The prefix expansion can stop as soon as RX could miss. A full
    # permutation may have taken more competing interrupts at that point.
    return all(not bits & ~reduce(or_,(b for (u,v),b in left.items()
                                      if u>=a and v>=t),0)
               for (a,t),bits in right.items())


def rectangles(case,key,split,*,verify=False,limit=None,a_cost=233,o_cost=87):
    name,tx,first,pairs = case[:4]
    result = {}
    for region,b in zip(cost.geometry(),case[9],strict=True):
        mask = region & pairs[key]
        if not mask:
            continue
        for times,when,slots in timelines(case,key,split,limit):
            data = failures(times,when,b,tx,first,mask,slots,a_cost,o_cost)
            if verify:
                brute = independent(times,when,b,tx,first,mask,slots,a_cost,o_cost)
                assert dominates(data,brute) and dominates(brute,data)
            for z,bits in data.items():
                result[z] = result.get(z,0) | bits
    return result


def summarize(case, split, *, verify=False, evaluate=rectangles):
    pairs = case[3]
    bound = {}
    masks = {}
    for key in sorted(pairs):
        data = evaluate(case,key,split,verify=verify)
        bits = reduce(or_,data.values(),0)
        assert not bits & ~pairs[key]
        if bits:
            masks[key] = bits
            bound[key] = corners(data)
    aggregate = corners(z for curve in bound.values() for z in curve)
    summary = []
    for a in (1,900,1200,1297,1304,1307,1313,1314,1339,1380,1381,1387,1388,1390,1391,1397,1398,1450,2531):
        if a<case[2]:
            continue
        need = [max((t+1 for x,t in bad if x>=a),default=1) for bad in bound.values()]
        possible = [t for t in need if 1<t<=LIMIT]
        summary.append([a,need.count(1),len(possible),sum(t>LIMIT for t in need),
                        max(possible,default=None)])
    sites = Counter(pc for pc,p in masks)
    return masks,dict(conditional=True,releaseProof=False,
                      allSufficient=sufficient(aggregate,case[2]),rows=summary,
                      bySite=[[hex(p),n] for p,n in sites.most_common()],
                      byPair=[[hex(pc),hex(p),masks[pc,p].bit_count(),sufficient(curve,case[2])]
                              for (pc,p),curve in bound.items()])
