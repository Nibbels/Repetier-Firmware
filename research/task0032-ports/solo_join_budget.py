"""Price both successful joins from one origin, holding each #2995 service trace fixed."""
from pathlib import Path
import sys
from unittest.mock import patch
import solo_dual_cost_check as base
from solo_queue_reserve import clocks

# Own cycles from dispatch to the *start* of the second load, then
# from that load to publication. Price only observed successful paths.
CHECK=(24971,24697)
PUBLISH=497
PREP=(11881,11827)


def price(d,p,stats):
    a,b=stats
    for j,r in enumerate((a,b)):
        assert r['n']==238+j and r['toPrepare']==PREP[j]
        if r['result']=='join':
            assert r['toFirst']+r['pair']==CHECK[j] and (j==1 or r['tail']==PUBLISH)
    # The second packet is on the wire already, even if all the work
    # before prepareCheckedMove vanished on the first successful path.
    origin=d['reads'][21][0]
    pub=[t for t,q,nextq,_ in d['queue'] if nextq>q]
    cuts=[t for t,q,nextq,_ in d['queue'] if nextq<q][1:3]
    assert d['reads'][43][0]-origin==14080<a['wait']+CHECK[0]+PUBLISH-PREP[0]
    assert d['reads'][43][0]<pub[0]
    assert not a['clipped'] and (not b['clipped'] or b['result']=='join')
    # Independently integrate the foreground timeline from the same
    # packet end to each retirement (or last recorded publication).
    windows=tuple(clocks(p['rows'],origin,min(c,pub[1]))[0] for c in cuts)
    path=a['wait']+a['toFirst']+a['pair']+a['tail']
    assert windows==(a['fromWire'],path+b['fromWire'])
    first=a['wait']+CHECK[0]
    second=first+PUBLISH+b['wait']+CHECK[1]
    # The load must START strictly before the time runs out. An exact
    # tie puts the next instruction after retirement. These are cycle
    # budgets, not a claim that arbitrary instruction costs are feasible.
    need1=first-windows[0]+1
    need2=second-windows[1]+1
    assert (need1<=0)==(a['result']=='join')
    assert (need1<=0 and need2<=0)==(a['result']==b['result']=='join')
    if not d['index']:
        assert windows==(19990,70096) and (first,second)==(31088,85818)
        assert (need1,need2)==(11099,15723)
    return d['index'],need1,need2,first,second,*windows


def report(rows):
    assert len(rows)==len(set(row[0] for row in rows))==151
    assert {row[0] for row in rows}==set(range(-100,51))
    # Compare direct deadlines and the composed pair of inequalities.
    for (u,v),expected in (((0,0),(38,17)),((3255,0),(61,34)),((3255,3256),(61,61)),
                           ((11098,4625),(102,102)),((11099,4623),(103,95)),
                           ((11099,4624),(103,103)),(PREP,(103,103))):
        assert 0<=u<=PREP[0] and 0<=v<=PREP[1]
        one=both=0
        for index,a,b,f,s,x,y in rows:
            assert (u>=a)==(f-u<x) and (u+v>=b)==(s-u-v<y)
            one+=u>=a
            both+=u>=a and u+v>=b
            if index==0:
                assert (u>=a and u+v>=b)==((u,v) in ((11099,4624),PREP))
        print(u,v,'first',one,'both',both)
        assert (one,both)==expected
    print('151 pairs, releaseProof=False')


def main(*paths):
    records=[]
    profile=base.profile
    def capture(d,p,ins):
        stats=profile(d,p,ins)
        records.append(price(d,p,stats))
        return stats
    with patch.object(base,'profile',capture):
        base.main(*paths)
    report(records)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=7:
        raise SystemExit('Supply OBJDUMP reference-build stop275.json dual join costs')
    main(*(Path(x).resolve() for x in sys.argv[1:]))
