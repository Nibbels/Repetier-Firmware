#!/usr/bin/env python3
"""Check the additional PR 280/281 phase results against their raw traces."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import zlib

from g1_rx_high import IMAGES


def read(folder,merge):
    d=json.loads((folder/'high.json').read_bytes())
    assert (d['testedMerge'],d['archiveSha256'],d['releaseProof'])==(merge,IMAGES[merge],False)
    out={}
    for item in d['rows']:
        r,w,u=(item[k] for k in ('result','window','uart'))
        assert r['board']=='RF2000' and r['kind']=='sweep' and r['status']=='rx-loss'
        f,a,p=r['feed'],r['advance'],r['offset']
        path=folder/f'RF2000.sweep.{a}.{f}.p{p}.z'
        data=path.read_bytes()
        assert sha256(data).hexdigest()==r['captureSha256']==w['source']
        doc=json.loads(zlib.decompress(data))
        assert (doc['testedMerge'],doc['archiveSha256'])==(merge,IMAGES[merge])
        raw,=doc['rows']
        v=raw['loss']['reads']
        assert u['gap']==min(y['complete']-x['readComplete'] for x,y in zip(v,v[2:]))>0
        t=r['loss']
        assert t['cycle']==raw['loss']['cycle']==t['elapsed']+122*16000
        assert r['rejected']==4 and w['rejected']==3
        assert len(v)-108==t['offered']==t['consumed']+128
        assert w['arrivals']-w['consumed']==w['depth']==128
        assert (f,a,p) not in out
        out[f,a,p]=(t,w,v[-1]['complete'])
    assert len(out)==12
    return out


def check(old,new):
    left,right=(read(root,sha) for root,sha in zip((old,new),IMAGES,strict=True))
    assert left.keys()==right.keys()
    assert len({v[0]['inputSha256'] for d in (left,right) for v in d.values()})==1
    earlier=[]
    for key in sorted(right):
        a,_,t=left[key]
        b,w,u=right[key]
        shift=b['elapsed']-a['elapsed']
        assert b['offered']>=a['offered']
        if shift<0:
            assert b['offered']==a['offered']==255 and t==u
            earlier.append((key,shift))
        if key[:2]==(60,'off'):
            assert w['consumed']==w['backlogAfterLastRead']==0
            assert 20406<=w['window']['owner']['thermal']<=20443
        else:
            assert not w['window']['owner'].get('thermal')
            if key==(60,'on',4096):
                assert w['consumed']==889 and w['visits']==7 and w['reads']['intervals']==882
            else:
                assert w['window']['foreground']<137*w['arrivals']
        print(*key,a['elapsed'],b['elapsed'],shift,a['offered'],b['offered'])
    assert earlier==[((75,'on',640),-121),((75,'on',16000),-2)]


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path)
    p.add_argument('new',type=Path)
    args=p.parse_args()
    check(args.old,args.new)
