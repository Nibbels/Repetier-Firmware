"""Cross-check global admission gaps with the vector log and prior RX-only grid."""
from collections import Counter
from copy import deepcopy
import json
from hashlib import sha256
from pathlib import Path
import sys
from solo_joint_cpu import PINS,VECTORS,witness,partition


def check(d,h,previous):
    lo,hi=d['commands'][7],d['commands'][-2]
    first,last=h['origin'],h['last'][0]
    gaps={int(k):v for k,v in h['gaps'].items()}
    assert first<lo<hi<last
    assert min(gaps)>0 and min(gaps.values())>0
    assert sum(k*v for k,v in gaps.items())==last-first==h['total']
    selected={s:int(v) for v,calls in d['rows'].items() for due,s,*_,e in calls}
    assert len(selected)==sum(map(len,d['rows'].values()))
    count=Counter(n for t,n in selected.items() if first<=t<last)
    if previous is not None:
        assert (first,last)==(previous['origin'],previous['last'])
        # RX opportunities omit exactly the higher-priority selections.
        assert sum(gaps.values())-sum(previous['raw'])==sum(count[v] for v in (17,21,22,23))
        assert sum(i*v for i,v in enumerate(previous['raw']))==h['total']
        assert len(previous['rx'])==count[25] and len(previous['picks'])==count[26]
    m=h['maximum']
    assert max(gaps)==max(m['print'][0],m['other'][0])
    for key in ('print','other'):
        assert m[key]==m[key+'-'+str(m[key][5])]
        for v in (0,*VECTORS):
            k=key+'-'+str(v)
            if k not in m:
                assert v and not any(first<=t<last and n==v and (lo<=t<hi)==(key=='print')
                                     for t,n in selected.items())
                continue
            width,a,b,pc,endpc,choice,after,outer,endouter=m[k]
            assert choice==v and b-a==width<=m[key][0] and width in gaps
            assert selected.get(a,0)==v and selected.get(b,0)==after
            assert first<=a<b<=last
            assert not any(a<t<b for t in selected)
            if key=='print':
                assert lo<=a<b<=hi
            else:
                assert a<lo or b>hi
    n,a,b,*_=m['print']
    free=sum(e-s for s,e,v in partition(d['rows'],a,b) if not v)
    detail=witness(d['rows'],a,n,free)
    assert m['print'][5]==22 and detail['carry']==[17]
    assert detail['inside']==detail['own'][2]
    return dict(boundaries=sum(gaps.values())+1,print=n,other=m['other'][0],
                maxima=[m['print-'+str(v)][0] for v in (0,*VECTORS)],detail=detail)


def controls(d,h,previous):
    for case in range(4):
        altered=deepcopy(h)
        if case==0:
            altered['total']+=1
        elif case==1:
            altered['maximum']['print-22'][2]-=1
        elif case==2:
            altered['maximum']['print-25'][5]=22
        else:
            altered['maximum']['print-0'][6]=100
        try:
            check(d,altered,previous)
        except AssertionError:
            continue
        raise AssertionError(('accepted damaged histogram or witness',case))


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('Supply RX trace root, RX opportunities directory and measured gaps')
    root,prior,folder=map(Path,sys.argv[1:])
    for dose in PINS:
        ms=dose//16000
        label={1986084:200,3690019:275}.get(dose)
        src=root/'peaks'/f'peak{label}.json' if label else root/f'stop{ms}.json'
        raw=src.read_bytes()
        assert sha256(raw).hexdigest()==PINS[dose]
        stats=json.loads((folder/f'gap{dose}.json').read_bytes())
        prev=None if label else json.loads((prior/f'opportunities{ms}.json').read_bytes())
        d=json.loads(raw)
        print(dose,check(d,stats,prev))
        controls(d,stats,prev)
