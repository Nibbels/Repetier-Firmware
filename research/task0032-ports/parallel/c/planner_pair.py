"""X44 V1. Compare both N58 starts at every physical retirement and XY rise.

Call as parallel.c.planner_pair EARLY LATE after planner and transport.
Pinned trace bytes for the two trajectories. No mechanically measured rates.
"""
from bisect import bisect_left
from hashlib import sha256
from itertools import accumulate
import json
from pathlib import Path
import sys

from joint.solo_contour_e import bookings
from . import planner as p

PINS = {
    144000000: '43641a8784050942f293efcfbe9e39b27e676fb5d90878fd293ffc65fa2dbe64',
    146001721: '8c106bb72f0a25e410a53f772e35e8af23906d6c007177d299cbc309b20422e4',
}


def load(path, start):
    raw = Path(path).read_bytes()
    assert sha256(raw).hexdigest() == PINS[start]
    d = json.loads(raw)
    assert d['focus'] == str(start) and d['packets'][43][1] == start
    return d


def events(d):
    t0 = d['states'][4]['at']
    xyz = [(t, a, up) for t,a,up,high,*_ in d['pulses'] if high and t > t0]
    rises = [(t, sign) for t,sign,high,_ in d['extruder'] if high]
    assert all(t > t0 and sign in (-1,1) for t,sign in rises)
    assert all(x[0] < y[0] for seq in (xyz,rises) for x,y in zip(seq,seq[1:]))
    times, dirs = zip(*rises)
    motor = list(accumulate(dirs, initial=0))
    assert motor[-1] == d['finalE'] == 842
    base, extra = bookings(d['book'])
    assert (len(base),len(extra)) == (840,2)
    offsets = []
    for row in d['retired']:
        t = row[0]
        i = bisect_left(times, t)
        offsets.append(i)
        assert motor[i] == row[5]
        assert row[5]+row[6]-row[7] == bisect_left(base,t)+bisect_left(extra,t)
    # No ambiguous tie. Independently count E by event order and bisection.
    i, net, xy = 0, 0, []
    for t,axis,_ in xyz:
        while i < len(rises) and times[i] < t:
            net += dirs[i]
            i += 1
        assert i == len(rises) or times[i] > t
        assert net == motor[bisect_left(times,t)]
        if axis < 2:
            xy.append(net)
    return [(a,s) for _,a,s in xyz], dirs, offsets, xy


def compare(early, late):
    # The first changed UART completion is the earliest possible influence.
    before = min(PINS)+640
    for key in ('book','pulses','extruder','retired','guards','depths','storage','txevents','received'):
        assert [x for x in early[key] if x[0] < before] == [x for x in late[key] if x[0] < before]
    for key, n in (('commands',50), ('packets',43), ('acks',43)):
        assert early[key][:n] == late[key][:n] and early[key][n] != late[key][n]
    q, r = p.Queue(early), p.Queue(late)
    assert {n:[i for _,i in rows] for n,rows in q.add.items()} == {
        n:[i for _,i in rows] for n,rows in r.add.items()}
    xyza, ea, ia, xa = events(early)
    xyzb, eb, ib, xb = events(late)
    assert xyza == xyzb and len(xyza) == 19734
    assert [row[1:] for row in early['book']] == [row[1:] for row in late['book']]
    assert len(ia) == len(ib) == 206
    different = []
    for i, (a,b) in enumerate(zip(q.releases,r.releases,strict=True)):
        assert a[2:5] == b[2:5] and a[8:] == b[8:]
        if a[5:8] != b[5:8]:
            different.append(i)
        assert a[5]+a[6]-a[7] == b[5]+b[6]-b[7]
    assert different == [q.add[n][-1][1] for n in (57,59,60,61,62)] == list(range(44,49))
    assert ea[:ia[43]] == eb[:ib[43]] and ea[ia[49]:] == eb[ib[49]:]
    assert len(ea[ia[49]:]) == 933
    counts = [(x.count(1), x.count(-1)) for x in (ea[ia[43]:ia[49]], eb[ib[43]:ib[49]])]
    assert counts == [(32,4), (39,11)]
    # At equal XY position in sequence, compare signed E already on the pins.
    delta = [y-x for x,y in zip(xa,xb,strict=True)]
    peak = max(map(abs, delta))
    pos, locations, spans = 0, [], []
    for n,(axis,size) in p.geometry(p.profile()).items():
        if axis in p.GAP:
            for j in range(size):
                if abs(delta[pos+j]) == peak:
                    locations.append((n,j+1,delta[pos+j]))
            pos += size
        if n in (55,62,69,228):
            spans.append(pos)
    assert pos == len(delta) == 17416
    assert locations == [(59,2,-7), (60,1,-7), (60,2,-7)]
    stats = []
    for start, stop in zip([0]+spans, spans):
        part = delta[start:stop]
        stats.append((len(part), sum(d != 0 for d in part), min(part), max(part)))
    assert stats == [(6366,0,0,0), (362,288,-7,1), (488,15,-2,1), (10200,152,-1,1)]
    first, second = [x for x in early['guards'] if x[1] == 60 and x[2] in (p.FIRST[0],p.SECOND[0])]
    assert first[0] < q.protection(57) < second[0] < q.protection(59)
    assert (first[3], second[3]) == (4,3)
    return dict(samePositions=len(ia), eDifferent=different, to63=counts, sameAfter63=len(ea)-ia[49],
                xyz=len(xyza), xy=len(delta), atXY=stats, peak=locations, releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(json.dumps(compare(*(load(path,start) for path,start in zip(sys.argv[1:],PINS,strict=True))),
                     sort_keys=True))
