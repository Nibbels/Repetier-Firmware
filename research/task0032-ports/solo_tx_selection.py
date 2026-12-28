"""X44 #2995, trade a first COMPA condition for a per-pair Timer1 bound.
Use the same inputs and invocation classes as solo_tx_fg_drain.
"""
from functools import cache, partial
from pathlib import Path
import sys

import solo_tx_fg_drain as prior

chain, dms = prior.chain, prior.dms


@cache
def before_b(times,tx,first):
    """Last necessary selection, counting even one immediate COMPA.
    Fail conservatively once B or overflow can also become visible.
    """
    @cache
    def latest(n,used):
        t = tx + times[n+used] + 82*n + 233*used
        if t>=1532 or t+33>=(n+2)*640:
            return None
        # RX can run here. In the other branch A gets this selection.
        end = t if t+82<(n+1)*640 else latest(n+1,used)
        if not used and t>=first:
            other = latest(n,1)
            if other is None or end is None:
                return None
            return max(end,other)
        return end
    answer = latest(0,0)
    # Independent enumeration by the position of A. Include its absence.
    peaks = []
    for ahead in (0,1,2,3,None):
        paid,n = tx,0
        for i,cpu in enumerate(times):
            t = paid+cpu
            if i==ahead:
                if t<first:
                    break
                paid+=233
                continue
            if t>=1532 or t+33>=(n+2)*640:
                peaks.append(0)
                break
            paid+=82
            n+=1
            if t+82<n*640:
                peaks.append(t)
                break
        else:
            raise AssertionError(times)
    assert answer == (None if 0 in peaks else max(peaks))
    if answer is not None:
        assert answer<1532 and answer+82<2560
        for region,b in zip(chain.grid.geometry(),(739,850,808,808),strict=True):
            valid = dms.pref.allowed(times,b,tx=tx,earliest=first)
            assert not region & chain.COMMON & ~valid
    return answer


def deadlines(k,curves,tx,first,costs,inside,rows):
    pc,q = k
    # Charge all selections before old RETI, including a possible
    # A before the foreground. All later ones are in the foreground
    # if the first new Timer1 cannot win until the stated deadline.
    limits = []
    for j,t in costs[pc].items():
        prefix = tuple(min(x,y,t-5) for x,y in
                       zip(rows[pc][:j],inside.get(pc,rows[pc])[:j],strict=True))
        times = prefix + tuple(t+x for x in curves[q][:7-j])
        assert len(times)==7 and tuple(sorted(times))==times
        peak = before_b(times,tx,first)
        if peak is None:
            return None
        limits.append(peak+1)
    return max(limits)


def qualify(name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending):
    if name!='recent' or first!=1:
        return
    assert len(pairs)=={84:354,74:322}[tx]
    assert prices==(739,850,808,808) and chain.COMMON.bit_count()==10196
    tables = (table,table | adjusted)
    def remaining(a):
        if a==1:
            return pairs
        rest = {}
        for empty,entry in ((False,fresh),(True,(short,{}))):
            group = {k:b for k,b in pairs.items() if (k[0] in dms.NULL)==empty}
            out = chain.check(group,rows,prices,tables[empty],*entry,costs,gap,pending,
                              allowed=partial(dms.pref.allowed,tx=tx,earliest=a),prefixes=inside)
            rest.update({k:b & group[k] for k,b in out.items() if b & group[k]})
        return rest

    history = []
    for base in (1,900,1100,1200,1339,1397,1398,1403,1450,2531):
        a = max(1,base+tx-84)
        rest = remaining(a)
        bounds = {}
        for k in sorted(rest):
            curves = tables[k[0] in dms.NULL]
            h = deadlines(k,curves,tx,a,costs,inside,rows)
            if h is not None:
                bounds[k] = h
        failed = rest.keys()-bounds.keys()
        peak = max(bounds.values())
        history.append((len(rest),len(failed),peak))
        print('SELECTION',tx,a,len(rest),len(bounds),len(failed),peak,
              'releaseProof=False',flush=True)
        if base==1339:
            assert failed == {(0xec26,0xe436),(0xec26,0xe438)}
        if base==1397:
            assert failed == {(0xec26,0xe438)}
        if base>=1398:
            assert not failed
        if base in (1,1398):
            print('SELECTION_ROWS',tx,a,[(hex(p),hex(q),h) for (p,q),h in bounds.items()],flush=True)
            print('SELECTION_GROUP',tx,a,[(hex(p),sum(pc==p for pc,q in bounds),
                  max(h for (pc,q),h in bounds.items() if pc==p))
                  for p in sorted({pc for pc,q in bounds})],flush=True)
    return tuple(history)


def run(root,observer,archive):
    results = {}
    def check(*args):
        data = qualify(*args)
        if data:
            results[args[1]] = data
    prior.run(root,observer,archive,follow=check)
    assert results == {
        84:((354,59,1511),(105,15,1512),(60,10,1512),(41,8,1194),(30,2,1323),
            (24,1,1397),(24,0,1398),(22,0,1398),(16,0,1398),(9,0,1398)),
        74:((322,51,1531),(97,15,1502),(59,10,1502),(40,8,1184),(30,2,1313),
            (24,1,1387),(24,0,1388),(22,0,1388),(16,0,1388),(9,0,1388))}


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
