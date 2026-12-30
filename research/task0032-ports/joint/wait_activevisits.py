"""X44 #2995. Join observed Timer1 sites to X rises, TX intervals and RX reads."""
from bisect import bisect_right
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_margins as margins, wait_visits as visits

PIN = 'fc5c021efe269aec4aceb822649dfa354e43f0e7cfd81444031baca2905a6b18'
SHORT = (0xe7a8,0x2d216,0xe8f4)
LONG = SHORT + (0xe8f6,0xe802)


def owner(t,times,timers):
    i = bisect_right(times,t)-1
    if i<0 or not times[i]<t<timers[i][2]:
        raise ValueError('Expected event strictly inside Timer1')
    return i


def rx_gap(t,u,reads,ends):
    """Distance from TX RETI to the next observed byte end, if any."""
    j = bisect_right(ends,t)
    if t>=u or not j or reads[j-1][1]>=t:
        raise ValueError('Previous byte still pending at TX')
    if j==len(ends):
        return None
    if ends[j]<=u:
        raise ValueError('Byte end in or at TX')
    return ends[j]-u


def pulses(d,times,timers):
    start,last = margins.endpoints(d)
    first = list(start.values())
    x,counts = {},Counter()
    for t,axis,direction,rise,after,*_ in d['pulses']:
        if not (t>d['commands'][7] and axis==0 and rise):
            continue
        i = owner(t,times,timers)
        n = 14+bisect_right(first,t)
        assert i not in x and after==0x2d660 and start[n]<=t<=last[n]
        counts[n] += 1
        x[i] = n,counts[n],t,t==last[n]
    assert len(x)==9174 and counts==margins.FLOW.geometry()
    return x


def classify(d,rows,parent):
    timers = d['rows']['17']
    times = [t for _,t,_ in timers]
    x = pulses(d,times,timers)
    sites = defaultdict(list)
    for row in rows:
        if visits.selected(row):
            sites[owner(row[0],times,timers)].append(row)
    paths,merged,gaps = Counter(),[],[]
    for i,(n,k,rise,final) in x.items():
        events = sites[i]
        pcs = tuple(r[1] for r in events)
        if final:
            assert (0x2ca4e in pcs)==(0x28454 in pcs)
            if 0x28454 not in pcs:
                merged.append(n)
            continue
        assert pcs in (SHORT,LONG) and events[1][0]<rise<events[2][0]
        assert all(r[9] and r[10] for r in events)
        paths[pcs] += 1
        if pcs==LONG:
            t,pc,fg,enabled,skip,mask,*rest,vector = events[-1]
            gaps.append((times[i+1]-t,bool(mask&32),n,k,vector))
    assert paths=={SHORT:2488,LONG:6430} and merged==[56,222,264]
    tight = [(n,k,v) for g,armed,n,k,v in gaps if armed and g<1123]
    assert tight==[(15,94,0),(15,1315,0),(27,11,0),(47,26,0)]
    assert min(g[0] for g in gaps)==232
    matches,empty = [],[]
    for t,pc,fg,i,ptr,count,*_ in parent['events']:
        assert any(r[:3]==[t,pc,fg] and r[9:]==[count,ptr,0] for r in sites[i])
        if not ptr:
            assert not count and i not in x
            empty.append(pc)
            continue
        n,k,rise,final = x[i]
        assert not final and tuple(r[1] for r in sites[i])==LONG
        matches.append((t,pc,fg,i,ptr,count,n,k,t-rise,times[i+1]-t))
    assert len(matches)==parent['active']
    assert empty==([0xe7a8,0xec24,0xec26] if d['ms']==500 else [])
    tx = {t:u for _,t,u in d['rows']['26']}
    a = [t for _,t,_ in d['rows']['21']]
    ends = [r[0] for r in d['reads']]
    before,late,selected = [],[],Counter()
    for i,events in sites.items():
        for t,pc,fg,*_,vector in events:
            if vector!=26:
                continue
            n,k,rise,final = x[i]
            selected[hex(pc)+('Last' if final else '')] += 1
            g = rx_gap(t,tx[t],d['reads'],ends)
            before.append(g)
            if pc==0xe802:
                prior = [p for p in tx if times[i]<p<t]
                assert len(prior)==2 and not final and not any(prior[-1]<j<t for j in a)
                late.append((n,k,t,hex(fg),t-prior[-1],tx[t]-t,g,times[i+1]-t))
    assert len(before)==parent['nested']
    assert [(n,fg,delta,cost) for n,k,t,fg,delta,cost,*_ in late]==[
        (19,'0x8b6a',453,61),(158,'0xf162',640,74)]
    return dict(ms=d['ms'],rises=len(x),short=paths[SHORT],long=paths[LONG],merged=merged,
                matches=matches,empty=empty,selected=selected,late=late,
                afterLast=before.count(None),minRxGap=min(g for g in before if g is not None),
                minTimerGap=min(g[0] for g in gaps),armed=sum(g[1] for g in gaps),tight=tight,
                below={str(c):[sum(g<c for g,*_ in gaps),sum(b and g<c for g,b,*_ in gaps)]
                       for c in (1102,1123,1532)})


def run(root,progress):
    if not __debug__:
        raise ValueError('Assertions required')
    parent = visits.run(root,progress)
    if margins.wire.digest(parent)!=PIN:
        raise ValueError('Unexpected visit result')
    runs = []
    for case in parent['runs']:
        ms = case['ms']
        d = margins.actual.load(Path(root)/f'pause-{ms}.json',margins.actual.PINS[ms][0])
        runs.append(classify(d,visits.checked(root,ms)[1],case))
    hits = [r for case in runs for r in case['matches']]
    unique = {r[:6] for r in hits}
    assert Counter(r[1] for r in hits)=={0xe7a8:3,0xe8f6:3,0xe802:17}
    assert len(unique)==9 and len(set(hits))==9 and len({r[3] for r in unique})==7
    assert [r['minRxGap'] for r in runs]==[1293,273,1687,1687]
    assert [r['afterLast'] for r in runs]==[0,1,2,2]
    return dict(visits=PIN,build=2995,runs=runs,active=len(hits),unique=len(unique),
                selected=sum(sum(r['selected'].values()) for r in runs),
                simulated=True,physicalAcceptance=False,unconditionalPairReduction=0,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True))
