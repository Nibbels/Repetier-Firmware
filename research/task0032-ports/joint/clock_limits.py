"""Recompute the acceptable COMPA ages from every remaining X44 pair curve."""
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import ages

# The parent RX supplement checks these three I=36 rows on both images.
GAPS = (('wait',2470,2322),('step',2544,2321),('dir',2744,2577))


def limits(pairs,group,floor):
    """Check all corners by sweeping T first, including unresolved cases."""
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    assert all(n>0 for _,_,n,_ in pairs) and len(pairs)==group['pairs']
    assert len({(p,q) for p,q,n,curve in pairs})==len(pairs)
    empty = [[p,q] for p,q,n,curve in pairs if not curve]
    assert empty==group['unresolved']
    active = [r for r in pairs if r[-1]]
    points = ages.envelope(active) if active else [[floor,1]]
    assert points==group['sufficientExceptUnresolved']
    out = []
    if not active:
        return out
    for a,t in points:
        assert floor<=a and 1<=t
        need = [min(x for x,y in row[-1] if y<=t) for row in active]
        assert a==max(need)
        assert t==1 or any(all(x>a or y>=t for x,y in row[-1]) for row in active)
        values = {}
        for kind,start,end in GAPS:
            values[kind] = []
            for gap in (start,end):
                left = gap-a
                assert left==min(gap-x for x in need)
                if left>=0:
                    assert all(gap-left>=x for x in need)
                    assert any(gap-left-1<x for x in need)
                else:
                    assert any(gap<x for x in need)
                values[kind].append(left if left>=0 else None)
        out.append((a,t,values))
    return out


def audit(data):
    groups = points = empty = 0
    for model in data['models']:
        name,price,floor = model['model']
        for label in ('regular','conditionalZ15'):
            r = model[label]
            pairs = r['timerBounds']['byPair']
            assert r['open']==[len(pairs),sum(n for _,_,n,_ in pairs)]
            g = r['timingGroups']
            assert set(g['perTimerSite'])=={p for p,q,n,curve in pairs}
            for pc,entry in {None:g['common'],**g['perTimerSite']}.items():
                rows = pairs if pc is None else [x for x in pairs if x[0]==pc]
                checked = limits(rows,entry,floor)
                if not checked:
                    empty += 1
                    continue
                groups += 1
                points += len(checked)
                if pc is None and (price,floor,label)==(84,1,'regular'):
                    a,t,values = next(row for row in checked if row[0]==row[1])
                    print('AGE_36',name,'T',t,'selection/RETI',values,
                          'except',len(entry['unresolved']))
    assert (groups,points,empty)==(188,396,4)
    print('AGE_GROUPS',groups,'corners',points,'checks',points*6,'onlyUnresolved',empty)
    return points*6


def linked(arduino,native):
    spacing = ages.spacing
    pair = arduino,native
    for code in spacing.codes_for(pair):
        spec = spacing.prefixes(code)
        rows = tuple((k,s,r) for i,k,s,r in spacing.gaps(*spec) if i==36)
        assert rows==GAPS
    assert tuple(map(ages.recheck.joint.digest,pair))==spacing.inventory.DURABLE


if __name__=='__main__':
    if len(sys.argv)!=4 or not __debug__:
        raise SystemExit('clock_limits.py 2995.zip 1431.zip VERIFIED_PROGRESS.json')
    from joint import accept
    arduino,native,report = (Path(s).resolve() for s in sys.argv[1:])
    data = accept.checked(report.read_bytes(),accept.p.sources())
    linked(arduino,native)
    audit(data)
    print('AGE_CLOCKS',accept.RESULT,'conditional=True','releaseProof=False')
