"""X44 Single. Read the six V1 histories, no simulation.

Arguments: tested firmware checkout, local RF2000-X44 directory, trace folder.
Put parallel/a and task0032-ports on PYTHONPATH. Active assertions required.
"""
from bisect import bisect_right
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

import contour_check as cc
from reloc_17_profiles import CAPTURE,ELF

SOURCES={'HAL.cpp':'854d750277444aa849055d4e57768ff2ce4964b34dfe21ecd80cdef3b25601a5',
         'ExtrusionOutput.h':'ee2a36b444032f5aa1cc4af5dbad35a6d1ab37272508bcabc2e96cb26cda2cae',
         'StepExecutor.cpp':'14afefda89d8d8bebd5d199831a4582f22d73e20045d8e344451435f210408de'}


def trace(d,origin,*,early=None):
    # Reconstruct the turns, the signed pulse count and the ECMP ledger
    # without using queue occupancy as a proxy for a standing E motor.
    job=dict(d,case='mesh',checkpoints=d['checkpoints'][:-1])
    assert origin==d['states'][4]['at']
    with patch.object(cc.layers.xyz,'START',origin):
        corners=cc.layers.xyz.check(job)
    base,extra=cc.bookings(d['book'],0x36e7e,0x36f22,False)
    book=sorted(base+extra)
    et,net,width=cc.motor(d)
    assert (len(base),len(extra),net[-1],width)==(840,2,842,31)
    assert not any(s['terminal'] or s['loss'] for s in d['states'])
    tails=[]
    for r in d['retired']:
        t,q,_,_,_,motor,p,h=r[:8]
        assert motor==net[bisect_right(et,t)]
        assert motor+p-h==bisect_right(book,t)
        if h==0:
            assert p in (-1,0)
            if p==-1:
                tails.append(r)
        if not q:
            assert r in tails
    layers=corners[3::4]
    drains=[r for r in d['retired'] if not r[1]]
    assert len(corners)==64 and len(layers)==16 and layers[-1]==drains[-1]==d['retired'][-1]
    assert all(r[1]>0 for r in layers[:-1])
    if early is not None:
        row,=[r for r in layers if r[0]==early]
        assert row[6:8]==[0,0] and row[1]>0
        tails=sorted(tails+[row])
    assert tails==sorted(layers+drains[:-1])
    assert all(r[6:8]==([0,0] if r[0]==early else [-1,0] if r in tails else [0,2]) for r in corners)
    spike=[i for i,r in enumerate(corners,1) if r in drains[:-1]]
    assert spike==([11] if d['focus']=='ack' else [])
    axes=[t for t,axis,_,rise,*_ in d['pulses'] if axis<2 and rise]
    t1=d['rows']['17']
    starts=[s for _,s,e in t1]
    tx=[s for _,s,e in d['rows']['26'] if s>origin]
    assert tx==[t for t,pc,outer in d['txSelections'] if t>origin]
    ends=[]
    for r in tails:
        t=r[0]
        j=bisect_right(axes,t)
        prev,last=axes[j-2:j]
        previous=t1[bisect_right(starts,prev)-1]
        final=t1[bisect_right(starts,last)-1]
        assert previous[1]<prev<previous[2]<final[1]<last<t<final[2]
        slack=last-previous[2]
        assert slack>=26508
        # The previous pulse and its empty service occur before the final
        # axis step. No earlier outstanding service or new booking intervenes.
        i=bisect_right(book,t)
        stop=book[i] if i<len(book) else d['commands'][-3]
        assert book[i-1]<prev
        rises=[u for u,s,high,_ in d['extruder'] if prev<u<stop and high]
        prior,pulse=rises
        assert prev<prior<last<pulse<stop
        if t!=early:assert last<t<pulse
        before,idle,active,off=[z for z in d['rows']['21'] if prior<=z[2]<stop]
        assert before[1]<prior<before[2]<idle[1]<idle[2]<last
        due,selected,end=active
        assert last<due<=selected<pulse<end<off[1]<off[2]<stop
        if t==early:
            assert final[1]<last<due<=selected<pulse<end<t<final[2]<off[1]
        assert end-selected==231 and off[2]-off[1]==idle[2]-idle[1]==145
        assert net[bisect_right(et,off[2])]==i
        assert all(not v&64 for u,v,pc in d['controls'] if prior<=u<=off[2])
        k=bisect_right(tx,last)
        assert tx[k]>off[2]
        ends.append(dict(t=t,remaining=r[1],slack=slack,pulse=pulse-t,
                         empty=off[2]-t,tx=tx[k]-t,margin=tx[k]-off[2]))
    return dict(name=d['focus'],corners=len(corners),moving=sum(r[7]==2 for r in corners),
                tails=len(tails),drains=[r for r in ends if not r['remaining']],
                minSlack=min(r['slack'] for r in ends),maxEmpty=max(r['empty'] for r in ends),
                minTxMargin=min(r['margin'] for r in ends))


def main(source,app,folder):
    raw=(folder/'capture.json').read_bytes()
    assert sha256(raw).hexdigest()==CAPTURE
    meta=json.loads(raw)
    assert meta['kind']=='pilot' and meta['image']['ELF']==ELF and meta['releaseProof'] is False
    assert sha256((app/'build/Repetier.ino.elf').read_bytes()).hexdigest()==ELF
    for name,pin in SOURCES.items():
        data=(source/'Repetier'/name).read_bytes()
        first,sketch=(app/'build/sketch'/name).read_bytes().split(b'\n',1)
        assert first.startswith(b'#line 1 ') and sketch==data and sha256(data).hexdigest()==pin
    totals=Counter()
    for name,pins in sorted(meta['profiles'].items()):
        raw=(folder/name).read_bytes()
        assert sha256(raw).hexdigest()==pins[name]
        row=trace(json.loads(raw),meta['origin'])
        assert row['name']==name and len(row['drains'])==(1 if name in ('steady','fault') else 2)
        totals.update({k:row[k] for k in ('corners','moving','tails')})
        print(json.dumps(row,sort_keys=True),flush=True)
    assert totals==dict(corners=384,moving=287,tails=100)
    print('V1 ENDINGS',dict(totals),'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:raise SystemExit(__doc__)
    main(*(Path(x).resolve() for x in sys.argv[1:]))
