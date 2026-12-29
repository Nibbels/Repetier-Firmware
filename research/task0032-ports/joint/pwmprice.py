"""X44 #2995, consistent heater edges and sample state in Timer0 COMPB."""
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_sample as sample
import solo_tx_heat_off as off
import solo_tx_heater as heater
from joint import timer

grid = off.grid
# Includes the same ten entry clocks as timer.B. Dispatch removes two once.
B = ((730,839,799,799),(584,693,653,653),(656,740,725,725))
SYNC = {0xde56,0xde74,0xde8a}
ACTIVE = {0xd160,0xd18a,0xdbda,0xdbfc}
# Label the conflicting events, irrespective of how a path reaches them.
EVENTS = {0xdf4e:1,0xdf6a:2,0xdf5c:4,0xdf7c:8,0xd20a:16,0xd21a:32,
          0xd22a:64,0xd1ee:128,0xd202:256,0xd212:256,0xd222:256}


def compatible(bits):
    # A rising edge requires nonzero duty. In the same frame the old
    # counter is zero. Only one of the first two samples can be reserved.
    # BatchPrevious implies SampleValid -> SamplePrevious on every channel.
    return not any(bits & pair == pair for pair in (3,12,48,64,384))


def anchors(g,ins):
    def op(pc):
        return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()
    assert [op(pc) for pc in (0xdf48,0xdf4c,0xdf4e,0xdf56,0xdf5a,0xdf5c)]==[
        ('sts','0x04f8, r24'),('cpse','r24, r1'),('sbi','0x05, 4'),
        ('sts','0x04f9, r24'),('cpse','r24, r1'),('sbi','0x0e, 2')]
    for pc,addr in ((0xdf5e,0x4f8),(0xdf70,0x4f9)):
        assert [op(pc+d) for d in (0,4,8,12)]==[
            ('lds',f'r24, 0x{addr:04x}'),('lds','r25, 0x04fb'),
            ('cpse','r24, r25'),('cpi','r24, 0xfe')]
    # No intervening store, call or interrupt enable before either read.
    line = [op(p)[0] for p in sorted(ins) if 0xdf48<=p<=0xdf78]
    assert line==['sts','cpse','sbi','lds','andi','sts','cpse','sbi',
                  'lds','lds','cpse','rjmp','cpi','breq','cbi','lds','lds','cpse']
    assert [op(pc) for pc in (0xde66,0xde72)]==[('sbic','0x18, 0')]*2
    assert [op(pc) for pc in (0xd206,0xd216,0xd226)]==[('sbrs','r24, 3')]*3
    assert [op(pc) for pc in (0xd1fe,0xd20e,0xd21e)]==[('sbrs','r24, 0')]*3
    pred = {pc:set() for pc in EVENTS}
    pred.update((pc,set()) for pc in (0xdf4c,0xdf5a,0xdf62,0xdf66,0xdf74,0xdf78))
    for u in g:
        pc = u[0]
        if pc in (0xdf4c,0xdf5a,0xd1ec):
            assert dict(u[4])[1]==0
        if pc in pred:
            pred[pc].update(v[0] for v in g.pred[u])
    for pc,previous in pred.items():
        assert previous=={pc-(2 if pc in (0xdf4e,0xdf5c,0xd1ee) else 4)}
    for pc in (0xdf4e,0xdf5c):
        todo = [u for u in g if u[0]==pc]
        assert todo
        seen = set()
        while todo:
            u = todo.pop()
            if u in seen or u[0]==0xdf3a:
                continue
            assert g.pred[u]
            seen.add(u)
            todo.extend(g.pred[u])


def tables(rows,entry,reti,*,blocked=(),test=compatible):
    """Propagate only to original RETI nodes. Never terminate at a cut."""
    paths,ends = {0:{(0,0,0):entry}},{}
    for index,(pc,edges) in enumerate(rows):
        current = paths.pop(index,{})
        if pc is None or pc in blocked:
            continue
        for (m,n,seen),t in current.items():
            n += pc in SYNC
            if test:
                seen |= EVENTS.get(pc,0)
            if n>1 or test and not test(seen):
                continue
            # Frame and key tags, retry and active-channel checks.
            m |= {0xdf3a:1,0xe14a:8,0xde68:2}.get(pc,0)
            if pc in ACTIVE:
                m |= 4
            if not edges:
                ends[m,n] = max(ends.get((m,n),0),t+reti)
            for dst,d in edges:
                nxt = paths.setdefault(dst,{})
                key = m,n,seen
                nxt[key] = max(nxt.get(key,0),t+d)
    assert not paths and ends
    # No TOV3 consumption is possible between de66 and de72.
    def prices(omit,limit):
        return tuple(max(t for (m,n),t in ends.items() if not m&omit and
                         n<=limit and m&9 in opts) for opts in ({0},{0,1},{8},{8}))
    return prices(0,1),prices(2,0),prices(4,1)


def independent(rows,entry,reti):
    """Union of fixed subgraphs, without remembering individual events."""
    # Forbid either end of each incompatible pair. For the three sample
    # updates, forbid d1ee or all the updates that require old bit 5 clear.
    values = []
    for a,b,c,d in product((0xdf4e,0xdf6a),(0xdf5c,0xdf7c),(0xd20a,0xd21a),
                           ({0xd1ee},{0xd202,0xd212,0xd222})):
        values.append(tables(rows,entry,reti,blocked={a,b,c,0xd22a}|d,test=None))
    return tuple(tuple(map(max,zip(*group,strict=True))) for group in zip(*values,strict=True))


def linked(g,root,ins,cost,target,q,tags):
    from pwm_sample_state import edge_cycles
    assert heater.publication(g,root,ins,target,q)==0xe0c8
    anchors(g,ins)
    order = list(nx.topological_sort(g))
    assert order[0]==root and len(order)==17013
    rank = {u:i for i,u in enumerate(order)}
    # Retain exactly the old key, fan, ADC channel and lease exclusions.
    mask = grid.pair.KEYS|grid.pair.FAN|grid.pair.LOW_MUX
    # Here we receive the adc_phase tags immediately before solo_pair
    # separates the retry, X24 and low-MUX paths. Check the same split.
    assert tags[0xde68]==tags[0xdf9c]==grid.pair.KEYS and 0xe122 not in tags
    tags = tags|{0xde68:grid.pair.RETRY,0xdf9c:grid.pair.FAN,0xe122:grid.pair.LOW_MUX}
    omit = {p for p,t in tags.items() if t&mask}
    omit |= {u[0] for u in g if ins[u[0]][1]=='call' and any(
        name in ins[u[0]][2] for name in ('failHeaterLease()','PrintLine::stopDirectMove()'))}
    assert {u[0] for u in g if ins[u[0]][1]=='call' and
            'synchronizeHeaterSamples()' in ins[u[0]][2]}==SYNC
    assert not omit & (EVENTS.keys()|SYNC|ACTIVE|{0xde68})
    rows = []
    for u in order:
        assert g[u] or ins[u[0]][1]=='reti'
        rows.append((u[0],[(rank[v],edge_cycles(ins,cost,target,u,v)) for v in g[u]]))
    # Drop entire excluded states, keeping edges to those states intact.
    # A deleted state can never become an accidental new RETI.
    rows = [(None,[]) if pc in omit else (pc,edges) for pc,edges in rows]
    entry,reti = grid.pair.rx_chain.ENTRY,cost('reti')
    assert (entry,reti)==(10,5)
    assert tables(rows,entry,reti,test=None)==timer.B
    actual = tables(rows,entry,reti)
    assert actual==B
    assert independent(rows,entry,reti)==actual
    return actual


def check(root,observer,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    sample.ownership(archive)
    tools = root/'tools'
    saved = sys.path[:]
    sys.path[:0] = [str(tools/'task0034'),str(tools/'task0032')]
    original = grid.pair.adc_phase.prices
    visits = []
    def probe(analyze,*args):
        def observe(*data,stream,profile):
            z,board,g,start,ins,cost,target,q = data
            def tags(*values):
                marks = stream['sites'](*values)
                visits.append(linked(g,start,ins,cost,target,q,marks))
                assert ACTIVE.isdisjoint(marks)
                return marks|dict.fromkeys(ACTIVE,8192)
            return analyze(*data,stream={'sites':tags},profile=profile)
        return original(observe,*args)
    try:
        with patch.object(grid.pair.adc_phase,'prices',probe):
            extra = grid.profile(root,observer,archive)
    finally:
        sys.path[:] = saved
    assert off.charges(extra)==timer.B[2]
    assert grid.prices(extra,sync=0)==timer.B[1]
    result, = visits
    return result


def tighten(charge):
    row = B[timer.B.index(tuple(charge))]
    assert all(x<=y for x,y in zip(row,charge,strict=True))
    return tuple(t-timer.RESERVE for t in row)


class Proof(timer.Proof):
    def __init__(self,base):
        self.base = base

    def timelines(self,case,key,split):
        for prices,*rest in self.base.timelines(case,key,split):
            yield tighten(tuple(t+timer.RESERVE for t in prices)),*rest


if __name__=='__main__':
    if len(sys.argv)!=4 or not __debug__:
        raise SystemExit('pwmprice.py SOURCE OBSERVER 2995.zip')
    print('PWM_PRICE',check(*(Path(s).resolve() for s in sys.argv[1:])), 'releaseProof=False')
