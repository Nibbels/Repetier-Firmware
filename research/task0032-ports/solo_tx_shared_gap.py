"""One delayed byte, shared Timer3 history, and regular Timer1 entry.
Use the same inputs as solo_tx_combined and the additional spacing
conditions in solo_tx_return_gap. X44 #2995 only.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import solo_tx_combined as cohort
import solo_tx_return_gap as earlier

terminal,second = earlier.terminal,earlier.second
chain,dms,scan,heat = cohort.chain,cohort.dms,cohort.scan,cohort.heat


def endings(pc,costs,inside):
    if pc==0xe7a8:
        assert costs[pc]=={1:561,2:563} and inside[pc]==(175,177)
        assert costs[pc][1]==175+costs[0x2d216][0]
        yield {pc:{1:561}},175
        yield {pc:{2:563}},0
    else:
        direct = pc in terminal.DIRECT and costs[pc].keys()=={0}
        yield costs,costs[pc][0] if direct else 0


def qualify(proof,name,tx,first,pairs,table,adjusted,short,fresh,rows,prices,
            costs,inside,gap,pending):
    if first!=1:
        return
    assert prices==(739,850,808,808) and chain.COMMON.bit_count()==10196
    assert all(not (0x2d30e<=p<=0x2d32c or 0x312b6<=p<=0x312c8) for p,q in pairs)
    assert 64*4096 + second.END + 874 < 65536*256
    assert second.END + 1567 + 691 < 2*4096
    assert 691+(12500+1)*256+2*4096 < 65536*256
    ordinary,rejected,(caps,plain) = proof
    level = terminal.LEVEL | scan.LEVEL
    assert level.keys().isdisjoint(caps) and adjusted.keys().isdisjoint(level.keys()|caps.keys())
    assert terminal.LEVEL.keys().isdisjoint(scan.LEVEL)
    limited = {p:tuple(map(min,zip(table[p],r,strict=True))) for p,r in (ordinary|rejected).items()}
    assert limited.keys()<=level.keys()
    assert ({q for p,q in pairs} & level.keys()) <= limited.keys()
    def left(group,delay):
        out = {}
        for pc in sorted({p for p,q in group}):
            empty = pc in dms.NULL
            entry = (short,{}) if empty else fresh
            branch = [k for k in group if k[0]==pc]
            def check(keys,curves,b):
                if not keys:
                    return
                for tails,skip in endings(pc,costs,inside):
                    def allow(times,charge):
                        # A still running old Timer1 has no return credit.
                        common = 0 if times==rows[pc] else skip
                        return second.allowed(times,charge,tx=tx,delay=delay,tail=common)
                    result = chain.check(keys,rows,b,curves,*entry,tails,gap,pending,
                                         allowed=allow,prefixes=inside)
                    for k,v in result.items():
                        if v & group[k]:
                            out[k] = out.get(k,0) | (v & group[k])
            check([k for k in branch if k[1] not in level and k[1] not in caps],
                  table | adjusted if empty else table,prices)
            # Foreground and COMPB must share Timer3. Include either
            # order, a full foreground without B synchronization, and
            # a synchronized B even with the longest discontinuity path.
            heater = [k for k in branch if k[1] in caps]
            check(heater,table,plain)
            check(heater,caps,prices)
            check([k for k in branch if k[1] in limited],limited,prices)
            for n in range(3):
                with patch.object(chain,'walks',partial(terminal.limited,limit=n)):
                    check([k for k in branch if level.get(k[1])==n],table,prices)
        return out
    lo,hi = 0,1958 if name=='broad' else 1647
    seen = []
    active = last = pairs
    for s in (0,320,640,1280,1600,1920):
        trial = left(active,s)
        seen.append(len(trial))
        print('SHARED_CUT',name,tx,s,chain.counts(trial),flush=True)
        if trial:
            lo,last = s,trial
        else:
            hi = min(hi,s)
        active = trial
    assert lo < hi
    while lo+1<hi:
        mid = (lo+hi)//2
        if trial:=left(last,mid):
            lo,last = mid,trial
        else:
            hi = mid
    bad = left(pairs,lo)
    assert bad and bad==last and not left(pairs,hi)
    assert {k:v.bit_count() for k,v in bad.items()}=={
        ('broad',84):{(0xe7f6,0xe438):10},('broad',74):{(0xec24,0x27812):214},
        ('recent',84):{(0xe7a8,0xe438):39},('recent',74):{(0xe7a8,0xe438):29}}[name,tx]
    print('SHARED_GAP',name,tx,hi,seen,[(hex(p),hex(q),b.bit_count()) for (p,q),b in bad.items()],
          'releaseProof=False',flush=True)
    second.allowed.cache_clear()
    return hi,tuple(seen)


def run(root,observer,archive):
    old_t,old_f,old_s,old_h = dms.moving.timer,terminal.foreground,scan.qualify,heat.qualify
    data,results = {},{}
    def timer(*args):
        earlier.retry(*args)
        return old_t(*args)
    def fg(*args):
        result=old_f(*args)
        assert 'fg' not in data
        data['fg']=result[0]
        return result
    def capture(tag,fn,proof,*args,**kwargs):
        data[tag]=proof
        return fn(proof,*args,**kwargs)
    def check(*args):
        result = qualify((data['fg'],data['scan'],data['heat']),*args)
        if result is not None:
            results[args[:2]]=result
    with patch.object(terminal,'foreground',fg),patch.object(dms.moving,'timer',timer), \
         patch.object(scan,'qualify',partial(capture,'scan',old_s)), \
         patch.object(heat,'qualify',partial(capture,'heat',old_h)):
        cohort.run(root,observer,archive,follow=check)
    assert results=={
        ('broad',84):(1800,(409,117,68,20,2,0)),
        ('broad',74):(1584,(376,103,63,10,0,0)),
        ('recent',84):(1329,(306,57,27,5,0,0)),
        ('recent',74):(1319,(279,53,27,5,0,0))}
    print('SHARED_RESULTS',results,flush=True)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
