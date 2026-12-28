"""X44 #2995, linked heater state in a no-new-Timer1 prefix.
Same inputs and conditions as solo_tx_combined. Active assertions required.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_combined as cohort

chain,dms,heat,off = cohort.chain,cohort.dms,cohort.heat,cohort.off


def last(times,tx,first,prices,phases):
    """Last selection before the first RX gap, or zero on failure."""
    peak=0
    for part,b in zip(chain.grid.geometry(),prices,strict=True):
        region=part & phases
        if not region:
            continue
        valid = dms.pref.allowed(times,b,tx=tx,earliest=first)
        if region & ~valid:
            return 0
        # The complete coverage check above includes the independent
        # order enumeration. Find the latest necessary selection in
        # just the phases which still need a Timer1 condition.
        def visit(used,n,bits):
            nonlocal peak
            if not bits:
                return
            t=tx+times[n+used.bit_count()]+82*n
            t+=233*bool(used&1)+b*bool(used&2)+87*bool(used&4)
            assert t+33 < (n+2)*640 and t+82 < 2560
            peak=max(peak,t)
            if t+82 >= (n+1)*640:
                visit(used,n+1,bits)
            if not used&1 and t>=first:
                visit(used|1,n,bits)
            for event in (2,4):
                if not used&event:
                    visit(used|event,n,bits & chain.phase.visible(event,t))
        visit(0,0,region)
    assert 0<peak<2531
    return peak


def qualify(proof,name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending):
    if name!='recent' or first!=1:
        return
    (caps,plain),reduced = proof
    assert plain==(584,695,653,653) and reduced==(656,742,725,725)
    assert set(caps).isdisjoint(off.PLAIN) and set(adjusted).isdisjoint(caps)
    tables = (table,table | adjusted)
    def remaining(a):
        rest={}
        for empty,entry in ((False,fresh),(True,(short,{}))):
            group={k:b for k,b in pairs.items() if (k[0] in dms.NULL)==empty}
            out=chain.check(group,rows,prices,tables[empty],*entry,costs,gap,pending,
                            allowed=partial(dms.pref.allowed,tx=tx,earliest=a),prefixes=inside)
            rest.update({k:b & group[k] for k,b in out.items() if b & group[k]})
        return rest
    def bound(k,a,bits):
        pc,q=k
        curves=tables[pc in dms.NULL]
        h=cohort.selection.deadlines(k,curves,tx,a,costs,inside,rows)
        if h is not None:
            return h
        t={0xec26:625,0x28454:550}[pc]
        assert costs[pc]=={0:t} and q not in adjusted
        if q in caps:
            cases=((curves,plain),(caps,prices))
        else:
            assert q in off.PLAIN and off.PLAIN[q]<=1
            assert max(curves[q][:off.PLAIN[q]],default=0)<=3
            # No selection inside old Timer1 and at most one before
            # CLI. B cannot win until both heater requests are zero.
            assert tx+625+3<1532 and not chain.COMMON & chain.phase.visible(2,1531)
            cases=((curves,reduced),)
        ends=[last(tuple(t+x for x in c[q]),tx,a,p,bits) for c,p in cases]
        return max(ends)+1 if all(ends) else None
    history=[]
    for base in (1313,1314,1323,1398):
        a=base+tx-84
        rest=remaining(a)
        bounds={k:bound(k,a,v) for k,v in sorted(rest.items())}
        failed=[k for k,h in bounds.items() if not h]
        peak=max(h for h in bounds.values() if h)
        print('SHARED_LIMIT',tx,a,len(rest),len(failed),peak,[(hex(p),hex(q)) for p,q in failed],
              'releaseProof=False',flush=True)
        history.append((len(rest),len(failed),peak))
        if base>1313:
            assert not failed
            print('SHARED_TIMER',tx,a,[(hex(p),hex(q),v)for (p,q),v in bounds.items()],flush=True)
        else:
            assert failed==[(0xec26,0xe438)]
    return tuple(history)


def run(root,observer,archive):
    old_h,old_o=heat.qualify,off.qualify
    data,results={},{}
    def capture(tag,fn,proof,*args,**kwargs):
        data[tag]=proof
        return fn(proof,*args,**kwargs)
    def check(*args):
        result=qualify((data['heat'],data['off'][1]),*args)
        if result is not None:
            results[args[1]]=result
    with patch.object(heat,'qualify',partial(capture,'heat',old_h)), \
         patch.object(off,'qualify',partial(capture,'off',old_o)):
        cohort.run(root,observer,archive,follow=check)
    assert results=={
        84:((36,1,2413),(36,0,2414),(34,0,2414),(22,0,1398)),
        74:((36,1,2403),(36,0,2404),(34,0,2404),(22,0,1388))}
    print('SHARED_WINDOWS',results,flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
