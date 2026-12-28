"""X44 #2995, nested RX after warm-up with unsettled Z and both retries.
Use the same inputs and preconditions as solo_tx_dms_tail.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch
import solo_tx_dms_tail as tail

dms = tail.dms
pref = dms.pref


def qualify(heat,slots,tx,remaining,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending):
    plain,wrapped,regular = heat
    assert plain[0xe438] == tuple(range(392,405,2))
    assert set(plain) == {0x9fe0,0x9fde,0xe436,0xe438}
    assert all(table[p] == regular[p] for p in plain)
    assert all(all(a <= b for a,b in zip(plain[p],table[p],strict=True)) for p in plain)
    assert len(remaining) == {84:511,74:460}[tx]
    expected = {
        'quiet': ((301,0,0),(273,0,0)), 'wrap': ((304,6,3),(276,6,3)),
        'ordinary': ((255,4,2),(237,4,2)), 'settled': ((99,0,0),(89,0,0)),
        'quiet_old': ((382,6,4),(349,3,3)), 'quiet_wait': ((429,12,9),(383,10,5))}
    assert adjusted.keys().isdisjoint(plain)
    assert slots['dispatch'][0xec26][1] == {0:522}
    assert slots['ordinary'][0xec26][1] == {0:364}
    assert slots['after_warmup'][0x28454][1] == {0:281}


    def case(name,groups,cool):
        prefixes,times = pref.combine(slots,costs,*groups)
        current = table | plain if cool else table
        assert all(t <= costs[p][j] for p,paths in times.items() for j,t in paths.items())
        assert all(inside[p][i] >= seq[i] for p,seq in prefixes.items() if p in inside
                   for i in range(max(times[p],default=0)))

        def run(pairs,first):
            result = {}
            for cleared,entry in ((False,fresh),(True,(short,{}))):
                subset = {k:b for k,b in pairs.items() if (k[0] in dms.NULL)==cleared}
                curves = current | adjusted if cleared else current
                result.update(tail.chain.check(subset,rows,prices,curves,*entry,times,gap,pending,
                    allowed=partial(pref.allowed,tx=tx,earliest=first),prefixes=inside|prefixes))
            assert all(b & ~pairs[k] == 0 for k,b in result.items())
            return result

        active = run(remaining,1)
        late = run(active,1450)
        distant = run(late,2531)
        print('DISPATCH',tx,name,len(active),len(late),len(distant),
              [(hex(pc),hex(p),b.bit_count()) for (pc,p),b in distant.items()],flush=True)
        assert (len(active),len(late),len(distant)) == expected[name][tx==74]
        if name in ('wrap','ordinary'):
            origins = {0xe7f6,0xe802} | ({0xec26} if name=='wrap' else set())
            assert set(distant) == {(p,0xe438) for p in origins}
            assert all(b.bit_count()==10196 for b in distant.values())
            assert set(late) == {(p,q) for p in origins for q in (0xe436,0xe438)}
        if late:
            return
        low,high = 1,1450
        while high-low>1:
            mid = (high+low)//2
            result = run(active,mid)
            if result:
                active = result
                low = mid
            else:
                high = mid
        assert not run(remaining,high)
        witness = run(remaining,low)
        if name=='quiet':
            assert high == 1424-(84-tx)
            expected_keys = {(0xec26,0xf08a),(0xec26,0x2b4f6)}
            count = 504-4*(84-tx)
        else:
            assert name=='settled' and high == 1369-(84-tx)
            expected_keys = {(0x2d216,0xe438)}
            count = 284-4*(84-tx)
        assert set(witness)==expected_keys and all(b.bit_count()==count for b in witness.values())
        print('BOUND',tx,name,high,[(hex(pc),hex(p),b.bit_count()) for (pc,p),b in witness.items()],flush=True)

    for label,groups,cool in [
            ('quiet',('dispatch','after_warmup'),True),
            ('wrap',('dispatch','after_warmup'),False),
            ('ordinary',('ordinary','after_warmup'),False),
            ('settled',('ordinary','after_warmup','settled'),False),
            ('quiet_old',('dispatch',),True),
            ('quiet_wait',('after_warmup',),True)]:
        case(label,groups,cool)


def run(root,observer,archive):
    controls = []
    original = dms.qualify
    def audit(*args,**kwargs):
        controls.append((args[7],args[9][0]))
        return original(*args,**kwargs)
    def follow(name,tx,first,*args):
        if name=='recent' and first==1:
            data, = controls
            qualify(*data,tx,*args)
    with patch.object(dms,'qualify',audit):
        tail.run(root,observer,archive,follow=follow)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
    print('All dispatch bounds checked, releaseProof=False')
