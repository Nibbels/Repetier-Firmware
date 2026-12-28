"""X44 #2995, conditional first COMPA price from the state at TX.
Same three inputs and conditions as solo_tx_combined. Keep I=36 and
the full spacing to the second autonomous A even on the wait branch.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_balance as timer
import solo_tx_balance_cut as cut
import solo_tx_combined as prior
import solo_tx_fg_balance as fg

chain,dms = prior.chain,prior.dms


def qualify(proof,name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending,*,observe=None):
    if first!=1:
        return
    safe,(charges,limits) = proof
    zero,wait,_,_,turn = charges
    assert (zero,wait,turn)==(147,158,188) and limits==(turn,164)
    assert chain.COMMON.bit_count()==10196
    assert {q for p,q in pairs} <= fg.START and {p for p,q in pairs} <= timer.ORIGINS
    if name=='broad' and tx==84:
        assert {q for p,q in pairs} == fg.START and {p for p,q in pairs} == timer.ORIGINS
    kept = {k:b for k,b in pairs.items() if k[1] not in safe}
    assert len(kept)=={('broad',84):11,('broad',74):10,('recent',84):5,('recent',74):4}[name,tx]
    def left(price):
        # No foreground credit if a lead update can change the balance.
        bad = kept.copy()
        for empty,entry in ((False,fresh),(True,(short,{}))):
            group = {k:b for k,b in pairs.items() if k[1] in safe and (k[0] in dms.NULL)==empty}
            out = chain.check(group,rows,prices,table | adjusted if empty else table,
                              *entry,costs,gap,pending,prefixes=inside,
                              allowed=partial(dms.pref.allowed,tx=tx,a=price,earliest=1))
            for k,b in out.items():
                if b & group[k]:
                    assert k not in bad
                    bad[k] = b & group[k]
        return bad
    last = pairs
    counts = []
    for price in (233,*limits,wait,zero):
        residual = left(price)
        assert all(not b & ~last[k] for k,b in residual.items())
        if price==233:
            assert residual == pairs
        full,strain,*_ = chain.counts(residual)
        counts.append((full,strain))
        print('E_AT_TX',name,tx,price,len(kept),full,strain,
              sum(b.bit_count() for b in residual.values()),'releaseProof=False',flush=True)
        if observe:
            observe(name,tx,price,residual)
        last = residual
    return tuple(counts)


def run(root,observer,archive,*,observe=None,follow=None):
    old = dms.moving.timer
    timers,results = [],{}
    def capture(*args):
        timers.append((timer.timer(archive,*args),cut.cap(args[2],args[3])))
        return old(*args)
    def check(safe,*args):
        prices, = timers
        assert len(safe)==104 and len(fg.START)==112
        if answer:=qualify((safe,prices),*args,observe=observe):
            assert args[:2] not in results
            results[args[:2]]=answer
        if follow:
            follow(*args)
    with patch.object(dms.moving,'timer',capture):
        fg.run(root,observer,archive,follow=check)
    assert results=={
        ('broad',84):((418,55),(321,41),(276,28),(262,26),(250,22)),
        ('broad',74):((379,51),(296,38),(253,23),(247,22),(240,22)),
        ('recent',84):((313,55),(222,41),(172,28),(162,26),(150,22)),
        ('recent',74):((282,51),(198,38),(157,23),(149,22),(142,22))}
    print('E_AT_TX_DONE',len(results),'releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
