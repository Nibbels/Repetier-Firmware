"""Check RX busy prefixes for shifted first M105 in three Solo V1 histories.

As parallel.a.restart_check from research/task0032-ports. CPython with NumPy.
Supply the Arduino directory from restart.py and optionally the Native one.
No argument runs controls only. These pins belong to c48c392c.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from joint import solo_native_check as native
from .restart import FRAME, READ, interval, NAMES

BOUND = 2*FRAME
TRAINS = {
    'ack': '99cba2c2b3b009097b685dfeac35bad1d8d72dc6b80b41c869ac3382f4ed3f18',
    'gap': '2643402f998845bbd1b81740e742b8784fd90446f92072fdd3fdaa65e8dc8b18',
    'pause': '3d9d0054bf4120111575b16ae64234daf068329579f3ff6687f9b28261692565',
}


def split(first, stop, q, reads):
    """Enumerate the interval lengths analytically, then cross-check per tick."""
    assert first <= stop <= q and stop == min(stop, q+READ-FRAME)
    assert 2 <= len(reads) < 7 and reads[0] == q+READ
    assert all(t<u for t,u in zip(reads,reads[1:]))
    end = stop
    counts = Counter()
    worst = []
    for i,t in enumerate(reads):
        assert first <= end and end+i*FRAME <= t < first+i*FRAME+BOUND
        worst.append(t-first-i*FRAME)
        busy = min(end, t-(i+1)*FRAME)
        if busy<end:
            counts[i+1] += end-max(first-1,busy)
        end = busy
    assert end < first and 1 not in counts and sum(counts.values())==stop-first+1
    other = Counter()
    for s in range(first,stop+1):
        for i,t in enumerate(reads):
            if t < s+(i+1)*FRAME:
                other[i+1] += 1
                break
        else:
            raise AssertionError('missing continuation')
    assert counts==other
    return counts,worst


def controls():
    assert interval(0,607,1,607)==(1,607,0)
    assert interval(0,608,1,608)==(1,608,1)
    assert interval(0,700,17,45)==(17,45,45)
    assert interval(0,1247,1,1247)==(1,1247,640)
    assert split(1,11,618,[651,1286,1400])==({2:5,3:6},[650,645,119])
    cases=[(interval,(0,1248,1,1248)), (interval,(5,9,10,15)),
           (split,(1,12,618,[651,740])), (split,(1,11,618,[651,1286])),
           (split,(1,11,618,[651,1921,2000,2070])),
           (split,(1,11,618,[651,800,900])),(split,(1,11,618,[652,800]))]
    for f,args in cases:
        try:
            f(*args)
        except AssertionError:
            continue
        raise AssertionError(('accepted mutation',args))


def profile(left,right,name,pins=None):
    if pins is None:
        pins=(native.timing.PINS|native.WINDOW, native.GRIDS, TRAINS)
    assert len(pins)==3
    def read(suffix,pin):
        data=(left/(name+suffix)).read_bytes()
        if right is not None:
            assert not left.samefile(right)
            assert data==(right/(name+suffix)).read_bytes()
        assert sha256(data).hexdigest()==pin
        return json.loads(data)
    run=read('',pins[0][name])
    grid=read('.gaps',pins[1][name])
    assert run['focus']==name
    info=native.admission.check(run,grid)
    if name=='pause':
        lo,hi=run['hold']+FRAME,run['hold']+FRAME+32000000
        assert (lo,hi)==(info['N58']['earliest'],info['N58']['latest'])
    else:
        lo,hi=run['waits'][0]+FRAME,run['waits'][1]+2*FRAME
        native.first_after_wait(run,grid)
    assert max(t for u,t,_ in run['reads'] if u<lo)<lo
    assert min(u for u,t,_ in run['reads'] if u>=lo)==hi
    drained,=[t for t,q,*_ in run['retired'][:-1] if q==0]
    assert lo<drained<hi
    rec=read('.trains',pins[2][name])
    assert (name,lo,hi)==(rec['name'],rec['lo'],rec['hi'])
    assert 0<rec['intervals']<=hi-lo+1
    assert rec['peak']<=native.admission.upper(grid['rxIrq'],lo,hi)<BOUND
    counts=Counter({1:hi-lo+1})
    by_state=Counter()
    age=Counter()
    last=lo-1
    for first,stop,q,pc,queued,mask,target,applied,times in rec['trains']:
        assert last<first<=stop==min(hi,q+READ-FRAME)
        assert not pc%2 and 0<=queued<=40 and mask in (5,7)
        last=q
        detail,worst=split(first,stop,q,times)
        counts[1]-=stop-first+1
        counts.update(detail)
        for k,t in enumerate(worst,1):
            age[k]=max(t,age[k])
        key=(bool(queued),mask==7,target!=applied)
        by_state[str(tuple(int(v) for v in key))]+=stop-first+1
    assert age[1]==rec['peak'] and min(counts.values())>0
    assert sum(counts.values())==hi-lo+1 and max(age.values())<BOUND
    return dict(name=name,first=lo,last=hi,positions=hi-lo+1,retire=drained,
                selections=rec['intervals'],trains=len(rec['trains']),
                lengths=dict(counts),ages=dict(age),states=dict(by_state))


if __name__=='__main__':
    if not __debug__ or len(sys.argv) not in (1,2,3):
        raise SystemExit(__doc__)
    controls()
    if len(sys.argv)>1:
        left=Path(sys.argv[1])
        right=Path(sys.argv[2]) if len(sys.argv)==3 else None
        print('Arduino and Native' if right else 'Arduino only')
        for name in NAMES:
            print(json.dumps(profile(left,right,name),sort_keys=True))
    print('Seven controls passed. First busy prefix only. releaseProof=False')
