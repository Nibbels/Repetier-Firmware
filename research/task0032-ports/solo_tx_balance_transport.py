"""X44 #2995, conditional first COMPA after the transport checks.
Same inputs, assumptions and conditional price classes as solo_tx_balance_rx.
"""
from functools import partial
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import solo_tx_balance_rx as balance
import solo_tx_fg_inhibit as inhibit
import solo_tx_fg_transport as transport
import solo_tx_reentry_clock as clock


def run(root,observer,archive):
    masks,results,seen = {},{},set()
    def observe(name,tx,price,residual):
        key = name,tx,price
        assert key not in masks
        masks[key] = residual
    def report(name,tx,first,pairs,*args):
        key = name,tx,first
        assert key not in seen
        seen.add(key)
        if first!=1:
            return
        held = {k:b for k,b in pairs.items() if k[1] in balance.fg.DRAIN}
        assert len(held)=={('broad',84):10,('broad',74):10,('recent',84):4,('recent',74):4}[name,tx]
        counts = []
        last = pairs
        for price in (233,188,164,158,147):
            # Two independent sufficient checks for each (PC, PC, phase).
            # A phase stays open only if neither check covers it.
            old = masks.pop((name,tx,price))
            joint = {k:b & old[k] for k,b in pairs.items() if b & old.get(k,0)}
            assert all(joint[k]==b for k,b in held.items())
            # On the remaining stable E sites, also price the shorter
            # Timer1 reentry and this first COMPA together.
            group = {k:b for k,b in joint.items() if k not in held}
            with patch.object(clock.dms.pref,'allowed',partial(clock.dms.pref.allowed,a=price)):
                rest = held | clock.qualify(f'{name}_A{price}',tx,first,group,*args)
            assert all(not b & ~last[k] for k,b in rest.items())
            assert all(rest[k]==b for k,b in held.items())
            if price==233:
                assert rest==pairs
            full,strain,*_ = balance.chain.counts(rest)
            counts.append((full,strain,sum(b.bit_count() for b in rest.values())))
            print('E_TRANSPORT',name,tx,price,len(held),*counts[-1],'releaseProof=False',flush=True)
            last = rest
        results[name,tx] = tuple(counts)
    # Retain all original controls and forward the unmodified combined
    # inputs to inhibit, reentry_clock and transport exactly once.
    assert inhibit.prior is balance.prior
    stage = SimpleNamespace(run=partial(balance.run,observe=observe))
    with patch.object(inhibit,'prior',stage):
        transport.run(root,observer,archive,follow=report)
    assert not masks and seen=={(n,t,f) for n in ('broad','recent') for t in (84,74) for f in (1,1450,2531)}
    assert results=={
        ('broad',84):((384,54,2944114),(295,41,2262668),(257,28,1910959),(243,26,1747229),(229,22,1633066)),
        ('broad',74):((351,50,2704571),(273,36,2083764),(235,23,1652276),(228,22,1610410),(221,22,1567832)),
        ('recent',84):((299,54,2363580),(213,41,1692855),(171,28,1290603),(161,26,1177600),(149,22,1084218)),
        ('recent',74):((272,50,2166867),(193,36,1537272),(157,23,1126146),(149,22,1084411),(141,22,1011461))}
    print('E_TRANSPORT_DONE',len(seen),len(results),'releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
