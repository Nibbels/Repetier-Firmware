#!/usr/bin/env python3
"""Check extra PR 281/282 phases, including losses, against raw traces."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import zlib

from g1_rx_high import IMAGES
from g1_rx_uart import margin


def read(folder, merge, series='high'):
    d=json.loads((folder/(series+'.json')).read_bytes())
    assert (d['testedMerge'],d['archiveSha256'],d['releaseProof'])==(merge,IMAGES[merge],False)
    out={}
    for item in d['rows']:
        r,w,u=(item[k] for k in ('result','window','uart'))
        assert r['board']=='RF2000' and r['kind']=='sweep'
        f,a,p=r['feed'],r['advance'],r['offset']
        job=('RF2000','sweep',a,f,940,p)
        path=folder/('RF2000.sweep.%s.%d%s.z'%(a,f,('.p%d'%p if p else '')))
        data=path.read_bytes()
        assert sha256(data).hexdigest()==r['captureSha256']==w['source']
        doc=json.loads(zlib.decompress(data))
        assert (doc['testedMerge'],doc['archiveSha256'])==(merge,IMAGES[merge])
        assert (doc['advance'],doc['work']['feed'],doc['work']['start'])==(a,f,65536+p)
        raw,=doc['rows']
        assert u==margin(raw,job,r)
        assert w['arrivals']-w['consumed']==w['depth']
        if r['status']=='rx-loss':
            v=raw['loss']['reads']
            t=r['loss']
            assert t['cycle']==raw['loss']['cycle']==t['elapsed']+122*16000
            assert r['rejected']==4 and w['rejected']==3 and w['depth']==128
            assert len(v)-108==t['offered']==t['consumed']+128
        else:
            assert r['status']=='completed'
            t=r['transport']
            assert (t['binary'],t['comments'])==(108,10000)
            assert w['depth']==t['udrToCommitBacklog']<=127
            assert r['rejected']==7 and r['rejectedInternal']==6 and w['rejected']==0
            assert (r['motion']['x'],r['motion']['e']['net'],r['motion']['stops'])==(3072,384,[])
            assert r['ledger']['internal']==3066
        assert (f,a,p) not in out
        out[f,a,p]=(t,w,u['gap'])
    assert len(out)==(12 if series=='high' else 8)
    return out


def check(old,new):
    left,right=(read(root,sha) for root,sha in zip((old,new),IMAGES,strict=True))
    offsets=(640,4096,16000)
    assert set(left)==set(right)=={(f,a,p) for f in (60,75) for a in ('off','on') for p in offsets}
    assert len({v[0]['inputSha256'] for d in (left,right) for v in d.values()})==1
    for key in sorted(right):
        f,mode,p=key
        i=offsets.index(p)
        a,v,t=left[key]
        b,w,u=right[key]
        assert v['depth']==128
        if key[:2]==(60,'off'):
            assert v['consumed']==v['backlogAfterLastRead']==0
            assert 20406<=v['window']['owner']['thermal']<=20443
            assert w['depth']==(120,122,121)[i]
            assert w['window']['owner']['thermal']==(18307,18307,18299)[i]
        else:
            assert not v['window']['owner'].get('thermal')
            if key==(60,'on',4096):
                assert v['consumed']==889 and v['visits']==7 and v['reads']['intervals']==882
            else:
                assert v['window']['foreground']<137*v['arrivals']
            assert w['depth']==128 and b['offered']>a['offered'] and b['elapsed']>a['elapsed']
            # JSON histogram keys are strings. Compare costs in numeric
            # order for each of the eight positions, including delimiters.
            assert [min(map(int,phase)) for phase in w['reads']['cyclesByPhase']]==[131,144]+[62]*6
            if f==60:
                assert w['window']['owner']['thermal']==(16635,16400,17210)[i]
            else:
                assert not w['window']['owner'].get('thermal')
        print(*key,a['elapsed'],b.get('elapsed','complete'),a['offered'],b.get('offered',10000),t,u)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    p=ArgumentParser(description=__doc__)
    p.add_argument('old',type=Path)
    p.add_argument('new',type=Path)
    args=p.parse_args()
    check(args.old,args.new)
