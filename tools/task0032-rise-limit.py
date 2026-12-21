"""Read one RF2000 timeline and its accompanying period trace.

Frozen-delay sensitivity only. Synthesize no new foreground admissions,
IRQ phases or profiles. Count pairs that would lose a shared cap. Units are CPU cycles per primary X edge.
"""
from pathlib import Path
import json
from statistics import mean,pstdev
from math import isclose,ceil
import sys

HZ=16_000_000


def load(path):
    row,=[json.loads(line[9:]) for line in Path(path).read_text().splitlines() if line.startswith('JUNCTION ')]
    return row


def pairs(values):
    return zip(values,values[1:])


def metrics(speeds):
    jumps=sorted(abs(y-x) for x,y in pairs(speeds))
    assert len(jumps)==120
    return [mean(speeds),100*pstdev(speeds)/mean(speeds),jumps[ceil(.95*len(jumps))-1],max(jumps)]


def report(path_a,path_b):
    first,second=map(load,(path_a,path_b))
    periods=first['motion'][-1].pop('ticks8')
    table=second['motion'][-1].pop('supplyTimeline')
    assert first==second
    m=first['motion'][-1]
    assert m['board']=='RF2000' and m['window']=='N79-206'
    events={v[0]:v for v in table}
    assert [v[0] for v in table]==list(range(16,271))
    assert all(l[1]<r[1] and l[7:9]==r[4:6] for l,r in pairs(table))
    assert all(v[3]==first['segments'][v[0]-15][0] and v[6]==v[9] for v in table)
    assert all(v[10] is None or events[v[10]][6]==v[6] for v in table)
    seq=[events[n] for n in range(79,207)]
    assert sum(e[3] for e in seq)==m['rises']
    print(m['mode'],'repeats',sum(e[10] is not None for e in seq),'depth',min(e[2] for e in seq),max(e[2] for e in seq),
          'cap updates',sum(x[6]!=y[6] for x,y in pairs(seq)),
          'max cap jump',max(abs(y[6]-x[6]) for x,y in pairs(seq)))
    assert all(e[6]==(9*e[4])//8 and e[5] and e[2]>=32 and e[4]>e[3]*8 for e in seq)
    print('basis divisor mean8_mm_s cv8_pct p95_delta_mm_s max_delta_mm_s changed_pairs')
    trials=[('observed',0)]
    trials.extend((kind,d) for kind in ('command','slot') for d in (128,256,512,1024))
    for kind,divisor in trials:
        # Reconstruct a causal rise limit only for admissions with the deep
        # reserve. Never increase a published maximum or slow a downshift.
        previous=None
        observed={}
        for n,cy,depth,k,prior,count,rate,new_rate,new_count,published,repeat in table:
            assert published==rate
            active=depth>=32 and count and prior>k*8 and rate==prior*9//8
            if divisor and active and previous:
                rate=min(rate,previous+max(1,previous//divisor))
            # The second pass uses the earlier cap for a pair that actually
            # shared a slot. This does not predict packing in a new replay.
            if kind=='slot' and repeat is not None:
                rate=observed[repeat]
            assert 0<rate<=published
            observed[n]=rate
            previous=rate if active else None
        speeds=[]
        for start,row in enumerate(periods['windows'],79):
            ids=range(start,start+8)
            weights=[events[n][3]-(n==start) for n in ids]
            count=sum(weights)
            original=sum(k*HZ/events[n][6] for n,k in zip(ids,weights))/count
            assert isclose(original,row[0],abs_tol=1e-8)
            changed=sum(k*HZ/observed[n] for n,k in zip(ids,weights))/count
            assert changed>=original
            speeds.append(HZ/(m['X_Hz']/m['X_mm_s'])/(row[-1]+changed-original))
        values=metrics(speeds)
        if not divisor:
            assert isclose(values[1],m['cv8_pct'],abs_tol=1e-9)
        conflicts=sum(e[10] is not None and observed[e[0]]!=observed[e[10]] for e in seq)
        assert not conflicts or kind=='command'
        print(kind,divisor,*(round(x,5) for x in values),conflicts)


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    report(*sys.argv[1:])
