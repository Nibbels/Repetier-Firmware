"""Second-byte delay with the no-rearm and terminal return curves.
Use the same inputs as solo_tx_fg_start and solo_tx_second_byte.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_fg_start as fg
import solo_tx_fg_terminal as terminal
import solo_tx_second_byte as second

chain,dms = fg.chain,fg.dms


def qualify(proof,name,tx,first,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending):
    if first != 1:
        return
    assert 64*4096 + second.END + 874 < 65536*256
    assert prices == (739,850,808,808) and chain.COMMON.bit_count() == 10196
    assert all(not (0x2d30e <= pc <= 0x2d32c or 0x312b6 <= pc <= 0x312c8)
               for pc,p in remaining)
    no_terminal,_ = proof
    level = terminal.LEVEL
    assert set(level).isdisjoint(adjusted)

    def left(pairs,s):
        out = {}
        for cleared,entry in ((True,(short,{})),(False,fresh)):
            origin = {k:b for k,b in pairs.items() if (k[0] in dms.NULL) == cleared}
            def check(group,curves):
                if not group:
                    return
                result = chain.check(group,rows,prices,curves,*entry,costs,gap,pending,
                    allowed=partial(second.allowed,tx=tx,delay=s),prefixes=inside)
                for k,v in result.items():
                    if v & group[k]:
                        out[k] = out.get(k,0) | (v & group[k])
            check({k:b for k,b in origin.items() if k[1] not in level},
                  table | adjusted if cleared else table)
            # If no terminal value was published, keep all regular T1
            # entries. Otherwise keep each possible dispatch before CLI.
            caps = {p:tuple(map(min,zip(table[p],r,strict=True))) for p,r in no_terminal.items()}
            check({k:b for k,b in origin.items() if k[1] in caps},caps)
            for n in range(3):
                group = {k:b for k,b in origin.items() if level.get(k[1]) == n}
                with patch.object(chain,'walks',partial(terminal.limited,limit=n)):
                    check(group,table)
        return out

    early = 1403-(84-tx)
    if name == 'recent':
        import solo_tx_timer_window as window
        old = window.old
        wanted = {(pc,p) for p,r in old.ROWS.items() for pc,n in zip(old.PCS,r,strict=True) if n}
        seen = {}
        for flag,entry in ((False,fresh),(True,(short,{}))):
            group = {k:b for k,b in remaining.items() if (k[0] in dms.NULL) == flag}
            result = chain.check(group,rows,prices,table | adjusted if flag else table,*entry,
                costs,gap,pending,allowed=partial(dms.pref.allowed,tx=tx,earliest=early),prefixes=inside)
            seen.update({k:v & group[k] for k,v in result.items() if v & group[k]})
        assert seen.keys() == wanted and len(wanted) == 26
        print('JOINT_WINDOW',tx,len(remaining),early,len(wanted),flush=True)

    result = left(remaining,0)
    assert result.keys() == remaining.keys()
    print('JOINT_FULL',name,tx,len(remaining),chain.counts(result),sum(v.bit_count() for v in result.values()),flush=True)
    lo,hi = 0,3456
    for delay in (64,160,320,640,1280,1920,2560,3200,3456):
        result = left(result,delay)
        print('JOINT_GAP',name,tx,delay,chain.counts(result),flush=True)
        if not result:
            hi = delay
            break
        lo = delay
    assert lo < hi
    while lo+1 < hi:
        mid = (lo+hi)//2
        if left(remaining,mid):
            lo = mid
        else:
            hi = mid
    bad = left(remaining,lo)
    assert bad and not left(remaining,hi)
    print('JOINT_LIMIT',name,tx,hi,[(hex(p),hex(q),b.bit_count()) for (p,q),b in bad.items()],
          'releaseProof=False',flush=True)
    second.allowed.cache_clear()
    return hi


def run(root,observer,archive):
    proofs = []
    cases = {}
    original = terminal.foreground
    def capture(*args):
        proofs.append(original(*args))
        return proofs[-1]
    def check(*args):
        proof, = proofs
        bound = qualify(proof,*args)
        if bound is not None:
            cases[args[:2]] = bound
    with patch.object(terminal,'foreground',capture):
        fg.run(root,observer,archive,follow=check)
    assert cases == {("broad",84):2372,("broad",74):2362,("recent",84):1841,("recent",74):1831}


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
