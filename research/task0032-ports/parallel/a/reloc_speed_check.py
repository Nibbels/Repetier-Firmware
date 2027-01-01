"""Reconcile X44 Long raw output and its separate manifest. Assertions required."""
from argparse import ArgumentParser
from bisect import bisect_right
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from unittest.mock import patch
import json
from pathlib import Path

from joint.solo_speed_split import PERIOD
from solo_group_long_check import inspect
from solo_joint_cpu import partition
from solo_pair_audit_watchdog_3000 import ARDUINO

SHIFT={hex(k):hex(k+8) for k in (0x809,0x8bf,0x8c0,0x4d7,0x89e,0x168f,0xa35,0x7da)}


def read(path,kind,pins):
    meta=json.loads(Path(str(path)+'.json').read_bytes())
    raw=path.read_bytes()
    assert meta['trace']==sha256(raw).hexdigest() and meta['kind']==kind
    assert meta['releaseProof'] is False and meta['observers']==SHIFT
    assert meta['map']['pilotOnly']==(kind=='pilot')
    if kind=='pilot':
        assert not pins and not meta['input'] and meta['report']==ARDUINO
        assert meta['image']['ELF']=='9c95d83b6f60111159ab09180e8d5e2f6fdc7f74720c48c096e717f2be4af375'
    else:
        build,a,n=pins
        assert len(build)==40 and len(a)==len(n)==64 and a!=n and meta['report']==a
        assert meta['input']==dict(BUILD=build,ARCHIVE=a if kind=='arduino' else n)
    return meta,raw


def match(args):
    # Rebuild identities from the actual archives, not from sidecar values.
    import contour_check as cc
    import reloc_sites as site
    previous,arduino,native=args.archives
    site.VERIFY(previous,site.BASE)
    ref=site.route.s.candidate_image(previous)
    def sites(img,unused,gates):
        return site.preflight(ref,img,gates)
    with patch.object(cc,'image_sites',sites), redirect_stdout(StringIO()):
        left,right=cc.programs([arduino,native],args.local,args.pins)
    p,q=args.paths
    assert not p.samefile(q)
    if args.local:
        a,raw=read(p,'pilot',None)
        # cc.programs checks the two complete decoded memories, code,
        # symbols, sizes, initial SRAM and current IRQ gates point by point.
        assert len(left)==2 and left[0]['map']==left[1]['map']
        left[1]['map']=dict(left[1]['map'],pilotOnly=True)
    else:
        a,raw=read(p,'arduino',args.pins)
    n,other=read(q,'native',args.pins)
    for meta,want in ((a,left[-1]),(n,right[0])):
        for key in ('input','image','map','report'):
            assert meta[key]==want[key],key
    assert raw==other
    return raw


def normalize(d):
    # Only feed the old ledger decoder the address labels it expects.
    # All actual data, times, PCs and peripherals stay unchanged.
    for row in d['marks']:
        if row[2]!=0x71:
            assert row[2] in (0x811,0x8c7,0x8c8,0x4df)
            row[2]-=8
    for row in d['eLog']['writes']:
        a=row[2]
        if a not in (0x47,0x6e,0x35):
            assert 0xa3d<=a<0xa4e or 0x7e2<=a<0x7ea
            row[2]-=8
    for key in ('begin','end'):
        _,e,c,*_=d['eLog'][key]
        assert len(bytes.fromhex(e))==17 and len(bytes.fromhex(c))==8
    return d


def split(d):
    stats=inspect(d)
    core=stats['core']
    x=[t for t,a,s,r,p,n in d['pulses'] if t>d['commands'][7] and a==0 and r][1000:-1000]
    rows=d['rows']['17']
    selected=[s for f,s,e in rows]
    first=bisect_right(selected,x[0])-1
    calls=rows[first:first+len(x)]
    assert len(x)==len(calls)==core['calls']==10191 and stats['group']==1
    assert all(f<=s<=t<e for (f,s,e),t in zip(calls,x))
    assert x[-1]-x[0]==core['time']
    # As in joint/solo_speed_split, split the part beyond the reference
    # period by flag, selection and X. Charge each nested service once.
    extra=delay=entry=0
    for prev,t,(f,s,e) in zip(x[:-1],x[1:],calls[1:],strict=True):
        assert prev+PERIOD<=f<=s<=t
        extra+=f-prev-PERIOD
        delay+=s-f
        entry+=t-s
    before=Counter()
    usage=Counter()
    for start,end,v in partition(d['rows'],x[0],x[-1]):
        usage[v]+=end-start
        j=bisect_right(selected,start)-1-first
        if 0<j<len(x) and start<x[j]:
            assert v and calls[j][1]<=start<end
            if v!=17:
                assert end<=x[j]
            before[v]+=min(end,x[j])-start
    own=before.pop(17)
    assert entry==own+sum(before.values())
    assert usage=={0:core['free'],17:core['own'],**core['services']} and not usage[25]
    target=PERIOD*(len(x)-1)
    assert core['time']==sum(usage.values())==target+extra+delay+entry
    return dict(observed=stats,reference=target,extraToFlag=extra,selection=delay,
                beforeEdgeOwn=own,beforeEdgeNested=before)


def controls(raw):
    # Operate on fresh copies, behind the identity and raw equality checks.
    for case in ('address','booking','edge','flag','final'):
        d=json.loads(raw)
        x=[p for p in d['pulses'] if p[0]>d['commands'][7] and p[1]==0 and p[3]]
        if case in ('address','booking'):
            store=next(w for w in d['eLog']['writes'] if w[2]==0xa3d and w[-1]==17)
            if case=='address':
                store[2]=0xa35
            else:
                store[3]^=1
        elif case=='edge':
            x[1000][3]=False
        elif case=='flag':
            rows=d['rows']['17']
            j=bisect_right([s for _,s,e in rows],x[1001][0])-1
            rows[j][0]=x[1000][0]+PERIOD-1
        else:
            d['checkpoints'][-2][5]+=1
        try:
            split(normalize(d))
        except AssertionError:
            continue
        raise AssertionError('unexpectedly accepted '+case)


if __name__=='__main__':
    if not __debug__:raise SystemExit('active assertions required')
    arg=ArgumentParser(description=__doc__)
    arg.add_argument('paths',nargs='+',type=Path)
    mode=arg.add_mutually_exclusive_group(required=True)
    mode.add_argument('--pilot',action='store_true')
    mode.add_argument('--pins',nargs=3,metavar=('BUILD','ARDUINO_SHA','NATIVE_SHA'))
    arg.add_argument('--archives',nargs=3,type=Path,metavar=('BASE','ARDUINO','NATIVE'))
    arg.add_argument('--local',nargs=2,type=Path,metavar=('X44_DIR','AVR_OBJDUMP'))
    arg.add_argument('--controls',action='store_true')
    args=arg.parse_args()
    if args.pilot:
        assert not args.archives and not args.local
        p,=args.paths
        _,raw=read(p,'pilot',None)
    else:
        assert args.archives
        raw=match(args)
    result=split(normalize(json.loads(raw)))
    if args.controls:
        controls(raw)
    print(json.dumps(result,sort_keys=True))
