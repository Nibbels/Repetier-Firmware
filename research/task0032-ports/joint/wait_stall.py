"""X44. Bound disjoint UDRE-ready delays with one shared selection budget."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_outlay as old, wait_overlap_rx as rx, wait_supply as s

age,chain = rx.age,old.chain
N = 38
K = 7


def spans(points,end,services=N,runs=K):
    """Cover at most k+m elementary gaps by at most k disjoint runs."""
    if any(type(x) is not int or x<0 for x in (end,services,runs,*points)) or not 1<=end<2**31:
        raise ValueError('Bad clock, duration or budget')
    cuts = [0,*points,end]
    gaps = [b-a for a,b in zip(cuts,cuts[1:])]
    if min(gaps)<1 or not 1<=runs<=K or services>N:
        raise ValueError('Bad opportunities or dimension')
    # best[k,n] allows k runs using n gaps, both upper bounds.
    # tail forces the final gap to be included. A zero is harmless
    # because the alternative opens a new run at nonnegative value.
    best = np.zeros((runs+1,runs+services+1),dtype=np.int64)
    tail = np.zeros_like(best)
    for gap in gaps:
        tail[1:,1:] = np.maximum(tail[1:,:-1],best[:-1,:-1])+gap
        np.maximum(best,tail,out=best)
    return [[int(best[k,k+m]) for m in range(services+1)] for k in range(runs+1)]


def joined(fg,prod,k,other,counts,chars):
    """Upper bound for all long pieces plus the remaining short periods."""
    if not 0<=k<=chars<=K or other<0:
        raise ValueError('Invalid number of long intervals or time')
    if not k:
        return chars*s.F
    timers,high,work = counts
    if not 0<=high<=high+timers<=N:
        raise ValueError('Invalid service budget')
    # A higher service can steal one opening from the foreground OR
    # one from the productive timer. Other timers are charged in full.
    own = fg[k][timers+high]+1716
    if prod is not None:
        own = max(fg[k][timers+i]+prod[k][high-i] for i in range(high+1))
    return (chars-k)*s.F+k*s.shifts.TX+work+other+own


def budget(fg,prod,amounts,advance,chars,window,*,old_b=True):
    # The -15174..-3200 interval is contained in the original one.
    prices = old.service(old.END-old.CUT,(),advance)
    maxrx = prices['rx']
    assert maxrx==22 and (prices['b'],prices['overflow'])==([423,354,354,423],1)
    if not old_b:
        prices['calls'] -= 1
        prices['ticks'] -= prices['b'][0]
    elapsed,reads = [],[]
    for k in range(chars+1):
        n = maxrx
        while True:
            high = prices['calls']+n-maxrx
            work = prices['ticks']+(n-maxrx)*old.w.RX
            wall = joined(fg,prod,k,sum(amounts),(1+len(amounts),high,work),chars)
            # If k=1 all higher RX charged here must fit the one long interval.
            if k!=1:
                break
            length = wall-(chars-1)*s.F
            local = min(maxrx,1+max(old.w.received(length,i) for i in range(4)))
            if local==n:
                break
            assert 0<local<n
            n = local
        elapsed.append(wall)
        reads.append(n if k else 0)
    return dict(times=elapsed,margin=window-max(elapsed),oneRx=reads[1])


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    curves = []
    class Record(age.line.Productive):
        def vector(self,v):
            super().vector(v)
            sample,points = rx.trace(self)
            curves.append(spans(points,sample+91))
    with patch.object(age.line,'Productive',Record):
        d = age.evaluate(root,inputs)
    assert len(curves)==d['cases']==16
    prod = np.max(curves,axis=0).tolist()
    assert prod[1][32]==436 and prod[1][36]==601
    prior = chain.evaluate(root,inputs)
    assert prior['proof']['minimumLate']==21353
    h = chain.prior.Hotend(img)
    pts = [t for t in chain.ack.eligible(img,h.profile('first')) if t<5051]
    fg = spans(pts,5051)
    assert fg[1][33]==232
    history = s.evaluate(root,inputs)
    limits = {}
    for path,(cls,i,length,_) in s.PATHS.items():
        current = []
        for state,end in zip(s.PROFILES,length,strict=True):
            c = cls(img)
            tr = c.profile(state)
            assert c.starts[i]-40==end
            current.append(spans([t for t in s.ack.eligible(img,tr) if t<end],end))
        limits[path] = np.max(current,axis=0).tolist()
    assert s.LEFT>=old.CUT and s.CUT<old.END and s.AGE==11974
    assert min(v['minimumLate'] for x in history['profiles'].values() for v in x.values())>s.AGE
    return dict(foreground=fg,productive=prod,profiles=limits)


def calculate(data):
    fg,pr = data['foreground'],data['productive']
    P,D = old.P,old.D
    extra = (1570,1405)
    assert old.bound(old.w.AGE,(1716,*extra),(P,)*3,214)['margin']==-31
    cr = {}
    for name,p in (('timeOnly',None),('measured',pr)):
        cr[name] = {n:budget(fg,p,extra,(P,)*n,6,old.w.AGE) for n in range(3,7)}
    assert cr['timeOnly'][3]['margin']>0
    lf = {}
    for path,table in data['profiles'].items():
        cases = dict(renew=(extra,(D,P)),three=(extra,(P,)*3),five=(extra,(P,)*5),
                     wait=((1046,1405),(P,)*5),one=((1570,),(P,)*5))
        lf[path] = {name:budget(table,pr,others,a,7,s.AGE)
                    for name,(others,a) in cases.items()}
        lf[path]['fiveNoCarryB'] = budget(table,pr,extra,(P,)*5,7,s.AGE,old_b=False)
    assert [r['margin'] for r in cr['timeOnly'].values()]==[190,-126,-358,-674]
    assert [r['margin'] for r in cr['measured'].values()]==[1300,1067,834,601]
    assert lf['solo']==lf['dualHotend']
    assert [r['margin'] for r in lf['solo'].values()]==[813,528,62,586,1469,487]
    assert [r['margin'] for r in lf['dualBed'].values()]==[457,173,-293,231,1114,132]
    return dict(cr=cr,lf=lf)


def check(root,*paths,jobs=4):
    if not __debug__:
        raise ValueError('Active assertions required')
    rows = age.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==len(age.pair.ORDER) and all(v==rows[0] for v in rows)
    per,pcs = rows[0]
    assert {0xe8fa,0xe438,0x3ba38,0x3121c,0xec26}<=set(pcs)
    return dict(builds=list(age.pair.ORDER),distinctFetchedAddresses=len(pcs),
                bounds=calculate(per),curves=per,conditional=True,
                runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
