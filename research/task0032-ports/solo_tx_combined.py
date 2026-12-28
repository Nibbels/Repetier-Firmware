"""One X44 #2995 graph, same initial states, shared RX masks.
Use the three inputs of solo_tx_fg_stop. No shortcut past its assertions.
"""
from collections import Counter
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_strain_retry as strain
import solo_tx_heat_clock as clock
import solo_tx_heat_shared as heat
import solo_tx_heat_off as off
import solo_tx_watchdog as wd
import solo_tx_scan_arm as scan
import solo_tx_selection as selection

chain,dms = scan.chain,scan.dms


def deadlines(name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,
              costs,inside,gap,pending):
    if name!='recent' or first!=1:
        return
    tables = (table,table | adjusted)
    history = []
    for base in (1,1339,1397,1398):
        a = max(1,base+tx-84)
        if a==1:
            rest = pairs
        else:
            rest = {}
            for empty,entry in ((False,fresh),(True,(short,{}))):
                group = {k:b for k,b in pairs.items() if (k[0] in dms.NULL)==empty}
                out = chain.check(group,rows,prices,tables[empty],*entry,costs,gap,pending,
                                  allowed=partial(dms.pref.allowed,tx=tx,earliest=a),prefixes=inside)
                rest.update({k:b & group[k] for k,b in out.items() if b & group[k]})
        bounds={}
        for k in sorted(rest):
            curves = tables[k[0] in dms.NULL]
            h = selection.deadlines(k,curves,tx,a,costs,inside,rows)
            if h is not None:
                bounds[k] = h
        failed = rest.keys()-bounds.keys()
        peak=max(bounds.values())
        print('COMBINED_LIMIT',tx,a,len(rest),len(bounds),len(failed),peak,flush=True)
        history.append((len(rest),len(bounds),len(failed),peak))
        if base>1:
            print('COMBINED_LAST',tx,a,[(hex(p),hex(q))for p,q in sorted(failed)],flush=True)
        if base==1398:
            print('COMBINED_T1',tx,[(hex(p),hex(q),v)for (p,q),v in bounds.items()],flush=True)
            assert not failed
        if base==1397:
            assert failed == {(0xec26,0xe438)}
        if base==1339:
            assert failed == {(0xec26,0xe436),(0xec26,0xe438)}
    assert history=={
        84:[(313,258,55,1532),(30,28,2,1323),(22,21,1,1397),(22,22,0,1398)],
        74:[(282,231,51,1523),(30,28,2,1313),(22,21,1,1387),(22,22,0,1388)]}[tx]


def run(root,observer,archive,*,follow=None):
    counts={}
    def report(*args):
        name,tx,first,pairs = args[:4]
        key=(name,tx,first)
        assert key not in counts and all(v and not v & ~chain.COMMON for v in pairs.values())
        freq=Counter(p for p,q in pairs)
        fg={q for p,q in pairs}
        counts[key]=(chain.counts(pairs),sum(b.bit_count()for b in pairs.values()),len(freq),len(fg))
        print('COMBINED',name,tx,first,counts[key],'releaseProof=False',flush=True)
        if first==1:
            if name=='broad' and tx==84:
                assert (freq[0xec26],freq[0xec24])==(95,54)
            print('COMBINED_ROOT',name,tx,[(hex(p),n) for p,n in freq.most_common()],flush=True)
        if follow:
            follow(*args)
        deadlines(*args)
    assert off.prior is heat and heat.prior is clock
    assert strain.prior.stop is wd.prior is clock.prior is scan.prior
    with patch.object(scan,'prior',wd),patch.object(wd,'prior',off),patch.object(clock,'prior',strain):
        scan.run(root,observer,archive,follow=report)
    assert counts=={
        ('broad',84,1):((418,55,305,45),3176099,14,112),
        ('broad',74,1):((379,51,279,45),2905437,14,102),
        ('broad',84,1450):((39,0,21,0),232864,5,14),
        ('broad',74,1450):((37,0,19,0),211068,5,14),
        ('broad',84,2531):((23,0,21,0),214784,5,9),
        ('broad',74,2531):((21,0,19,0),194312,5,9),
        ('recent',84,1):((313,55,241,45),2486086,12,96),
        ('recent',74,1):((282,51,219,45),2258761,12,86),
        ('recent',84,1450):((16,0,8,0),87472,4,6),
        ('recent',74,1450):((14,0,8,0),85702,4,6),
        ('recent',84,2531):((8,0,8,0),81568,4,3),
        ('recent',74,2531):((8,0,8,0),81568,4,3)}
    print('COMBINED_DONE',len(counts),'releaseProof=False',flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
