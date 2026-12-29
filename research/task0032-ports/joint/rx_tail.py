"""X44 #2995, certify a late first RX gap for selected Timer1 continuations."""
from functools import cache, partial
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_dms_null as null
from joint import pending

f = pending.run.front
LIMIT = f.LIMIT
SHORT = (172,173,174,239,240,861,862,863)
POSITIVE = (204,205,206,224,225,226,227)


def linked(g,start,ins,irq,*_):
    """Price the eighth opening with a zero wait and null active slot."""
    from pwm_sample_state import edge_cycles
    assert null.timer(g,start,ins,irq)[0]==SHORT[:7]
    gates = null.axes.adc.MOVING | null.retire.spacing.fresh.solo_adc_idle.FRESH | {
        0xe610:0xe61e,0xe716:0xe780,0xe7c4:0xe7c6,0xebea:0xec0e}
    mask = irq['admission_blocked_states'](g,ins)
    view = nx.subgraph_view(g,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    @cache
    def longest(u,left):
        assert view[u] and ins[u[0]][1]!='reti' and u[0]!=0x2ee72
        tails = []
        for v in view[u]:
            n = left-int(v not in mask and v[0]!=0xe7ba)
            tails.append(cost(u,v)+(longest(v,n) if n else 0))
        return max(tails)
    assert tuple(longest(start,k)+10 for k in range(1,9))==SHORT
    assert null.retire.pending_entry(g,start,ins,irq)==POSITIVE
    assert 8<34 and 6*640<4096<2*2470
    return SHORT


def window(pc,times,when,tx,zone):
    """The first three reads still need the exact original order check.

    Price the rest at the full warm rates. The new T1 cannot retire
    within the required number of openings. Use the original upper
    bound for its selection, without any further shared credits.
    """
    i,base = when
    if not 2<=i<=6:
        return None
    d = times[i]-base
    base = max(base,*times[:i])
    if d in (198,199,201,202):
        # Positive remainder. At most seven more openings are needed.
        row,n = POSITIVE,5
    elif pc in null.NULL and d in (167,169,170):
        # Zero remainder, null active slot. Up to eight more openings.
        row,n = SHORT,6
    else:
        return None
    assert all(v<=base+u for v,u in zip(times[i:],row))
    assert len(row)>=n+4-i and zone in range(4) and tx in (74,84)
    b = (737,848,806,806)[zone]
    o = 0 if zone else 85
    # Until 3840 only zone zero can have both B and O. A second
    # autonomous A cannot win by slot seven if even the largest
    # possible cost before it is below TX + 2470.
    peers = 2*231+b+o
    end = tx+base+row[n+4-i-1]+peers+n*82
    if end>=n*640:
        return None
    fourth_slot = 8 if o else 7
    if o and base+row[6-i]+231+b+o+3*82<2470:
        fourth_slot = 7
    read = tx+base+row[fourth_slot-i-1]+peers+3*82+33
    if read>=5*640:
        return None
    # RX5 (and RX6 where necessary) read no later than end,
    # before their strict deadlines. RXn completes before byte n+1.
    return n,read,end


def geometry():
    regions = f.cost.geometry()
    assert len(regions)==4
    for z,region in enumerate(regions):
        if z:
            assert not region & f.chain.COMMON & f.chain.phase.visible(4,3839)
    return regions


def first_three(times,when,b,tx,first,mask,slots,a_cost,o_cost):
    """Prefix search stopping exactly after three successful reads."""
    bad = {}
    i,base = when
    def visit(k,r,used,paid,a,t,bits):
        if r==3 or not bits:
            return
        if k==i:
            t = base+paid
        tick = times[k]+paid
        if tick+33 >= (r+2)*640:
            key = min(a,LIMIT),min(t,LIMIT)
            bad[key] = bad.get(key,0)|bits
            return
        assert tick<=2526<2531
        if tick+82 >= (r+1)*640:
            visit(k+1,r+1,used,paid+82,a,t,bits)
        if not used&1 and tick>=first and k<slots:
            visit(k+1,r,used|1,paid+a_cost,tick,t,bits)
        for tag,price in ((2,b),(4,o_cost)):
            if not used&tag:
                visit(k+1,r,used|tag,paid+price,a,t,bits & f.chain.phase.visible(tag,tick))
    visit(0,0,0,tx,LIMIT,LIMIT,mask)
    return bad


def orders(times,when,b,tx,first,mask,slots,a_cost,o_cost):
    bad = {}
    i,base = when
    charge = dict(A=a_cost,B=b,O=o_cost,R=82)
    for order in f.chain.grid.ORDERS:
        limits = dict(B=f.chain.phase.PERIOD,O=f.chain.phase.PERIOD)
        paid,r,a,t = tx,0,LIMIT,LIMIT
        for k,event in enumerate(order):
            tick = times[k]+paid
            if k==i:
                t = min(LIMIT,base+paid)
            if event=='R':
                r += 1
                if tick+33 >= (r+1)*640:
                    bits = mask & f.chain.phase.mask(limits['B'],limits['O'])
                    if bits:
                        bad[a,t] = bad.get((a,t),0)|bits
                    break
                if r==3 or tick+82 < r*640:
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
    return bad


def rectangles(clock,case,key,split,*,verify=False):
    result = {}
    for prices,times,when,slots,a,o in clock.timelines(case,key,split):
        assert a<=231 and o==85
        for z,(region,b) in enumerate(zip(f.cost.geometry(),prices,strict=True)):
            mask = case[3][key] & region
            if not mask:
                continue
            args = times,when,b,case[1],case[2],mask,slots,a,o
            previous = f.failures(*args)
            if not previous:
                continue
            if window(key[0],times,when,case[1],z):
                data = first_three(*args)
                assert f.dominates(previous,data)
                if verify:
                    brute = orders(*args)
                    assert f.dominates(data,brute) and f.dominates(brute,data)
            else:
                data = previous
            for point,bits in data.items():
                result[point] = result.get(point,0)|bits
    return result


if __name__=='__main__':
    import solo_tx_phase
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit('rx_tail.py SOURCE_1b16d032 2995.zip with assertions')
    geometry()
    solo_tx_phase.run(*(Path(s).resolve() for s in sys.argv[1:]),follow=linked)
    print('RX_TAIL',SHORT,'releaseProof=False')
