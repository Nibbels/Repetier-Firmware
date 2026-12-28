"""X44 #2995, apply the protected queue decision at all eleven wait entries.
Same arguments and entry conditions as solo_tx_prefix. The count must be
nonzero at 0x9fe6 itself. Do not apply to the empty final M400 handoff.
"""
from functools import cache, partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_revoke as rev

pref, wait = rev.drain.pref, rev.drain.wait


def occupied(ins, labels, contexts, closed, sites, cost, target, cumulative):
    from pwm_sample_state import edge_cycles
    nodes = [(u[0][0], c['calls'].get(u), u[1], key)
             for key,c in contexts.items() for u in c['graph']]
    op = lambda pc: rev.drain.idle.operation(ins,pc)
    assert op(0x9fe6) == ('lds','r24, 0x168f') and op(0x9fea) == ('cpse','r24, r1')
    assert ins[0x9fec][1] == 'rjmp' and target(ins[0x9fec][2]) == 0xa08a
    results = []

    def observe(edges,blocked,charge,limit):
        assert len(edges) == len(nodes) == 107545 and limit == 7
        _, possible = wait.fg.calls(edges,blocked,nodes,closed)
        starts = {pc:i for i,(pc,_,on,_) in enumerate(nodes) if on and pc in possible}
        assert len(starts) == sum(on and pc in possible for pc,_,on,_ in nodes) == 11
        touched = set()

        @cache
        def walk(i,k,test):
            if k == 0 and not blocked[i]:
                return 0
            pc,child,_,_ = nodes[i]
            assert pc != 0xa046
            if pc == 0x9fea:
                assert test and {nodes[j][0] for j in edges[i]} == {0x9fec,0x9fee}
                touched.add(i)
            if test:
                assert pc == 0x9fea and blocked[i]
            if pc == 0x9fe6:
                assert blocked[i] and {nodes[j][0] for j in edges[i]} == {0x9fea}
            rest = max(edge_cycles(ins,cost,target,(pc,),(nodes[j][0],)) +
                       walk(j,k-int(not blocked[i]),pc == 0x9fe6)
                       for j in edges[i] if pc != 0x9fea or nodes[j][0] == 0x9fec)
            return rest + closed.get(child,0) + 4*(pc in sites)

        results.append({pc:tuple(walk(i,k,False) for k in range(1,8)) for pc,i in starts.items()})
        assert touched
        return []

    with patch.dict(cumulative.__globals__,bounds=observe):
        cumulative(ins,contexts,cost,closed,limit=7)
    return results[0]


def qualify(cuts, heater, result, residual, null, heating, results, times, tables, rows,
            prices, lower, curves, possible, active, returns, endings, gap, pending):
    merged,steady = tables
    broad,warm,_ = result
    assert (len(broad),len(warm),gap) == (845,641,13)
    assert cuts.keys() == possible[1].keys()
    assert all(cuts[p] == heating[2][p] for p in (0x9fe0,0x9fde))
    before,after = heater
    assert all(steady[1][p] == before[p] for p in after)
    assert all(after[p] == tuple(t-12 for t in before[p]) for p in after)
    base,fresh = times
    inside,costs = pref.combine(base,endings,'base')

    def check(name,pairs,table,tx,first):
        missed = pref.chain.check(pairs,rows,prices,table,*fresh,costs,gap,pending,
                    allowed=partial(pref.allowed,tx=tx,earliest=first),prefixes=inside)
        assert all(bits & ~pairs[key] == 0 for key,bits in missed.items())
        assert not any(u in cuts for p,u in missed)
        counts = pref.chain.counts(missed)
        print('TX_OCCUPIED',name,tx,first,counts,sum(b.bit_count() for b in missed.values()),
              'releaseProof=False',flush=True)
        return counts

    values = []
    for name,pairs,table in (('broad',broad,merged | cuts),('warm',warm,steady[1] | cuts),
                             ('recent',warm,steady[1] | heating[2] | after | cuts)):
        for tx,first in ((84,1),(74,1),(84,1450),(74,1450),(84,2531),(74,2531)):
            values.append(check(name,pairs,table,tx,first))
    assert values == [
        (819,114,556,74),(768,109,534,74),(98,3,67,2),(93,2,63,1),(89,2,55,2),(86,1,52,1),
        (615,114,393,74),(559,109,371,74),(27,3,16,2),(24,2,13,1),(20,2,16,2),(15,1,13,1),
        (612,114,391,74),(558,109,371,74),(27,3,16,2),(24,2,13,1),(20,2,16,2),(14,1,13,1)]
    return values


def run(root,observer,archive):
    moving = pref.capacity.handoff.moving
    old = moving.foreground
    checks = []

    def grab(curves,*args):
        checks.append((occupied(*args),rev.foreground(*args)))
        return old(curves,*args)

    def verify(*args):
        check, = checks
        qualify(*check,*args)

    with patch.object(moving,'foreground',grab):
        pref.run(root,observer,archive,follow=verify)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
