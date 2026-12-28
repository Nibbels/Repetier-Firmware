"""X44 #2997 and #1433, preserve every RX selection through M114.

Run after solo_build_check.py. Supply the reference and delayed folders
for Arduino, then the reference and delayed folders for Native.
"""
from hashlib import sha256
from itertools import accumulate, product
import json
from pathlib import Path
import sys

import solo_build_check as paired
from solo_build_delay import latest, MS
from solo_queue_reserve import clocks, queue


def count(bounds):
    # Number of histories ending at each offset from this byte's lower
    # bound. Consecutive completions need at least one full frame.
    before, ways = bounds[0][0]-640, [1]
    for lo,hi in bounds:
        gap = lo-before-640
        assert lo <= hi
        totals = list(accumulate(ways))
        ways = [0 if gap+j < 0 else totals[min(gap+j,len(ways)-1)] for j in range(hi-lo+1)]
        before = lo
    return sum(ways)


def validate(bounds,wire):
    assert all(lo <= t <= hi for (lo,hi),t in zip(bounds,wire,strict=True))
    assert all(b-a >= 640 for a,b in zip(wire,wire[1:]))


def proof(d):
    ms = d['ms']
    bounds = [(t,s) for t,s,e in d['rows']['25'][68:]]
    late = latest(d)
    nominal = tuple(t for t,s in bounds)
    assert len(bounds) == len(nominal) == 5666
    validate(bounds,nominal)
    validate(bounds,late)
    # Forward and reverse counts must agree. Intersecting with the
    # backward envelope must leave every admissible schedule in place.
    ways = count(bounds)
    assert count([(-s,-t) for t,s in reversed(bounds)]) == ways
    assert count(list(zip(nominal,late))) == ways
    width = [z-a for a,z in zip(nominal,late)]
    assert all(width[22*i] == 0 for i in range(256))
    assert width[223*22-1] == 0
    assert len(d['packets']) == 259
    i,changed = 0,0
    for j,(n,first,stop) in enumerate(d['packets']):
        assert n == j+15
        size = (stop-first)//640
        assert size == (22 if j<256 else (10 if j<258 else 14))
        assert nominal[i:i+size] == tuple(range(first+640,stop+1,640))
        if j >= 5:
            assert late[i]-640 >= first >= d['acknowledgements'][j-5][1]+640
        if j < 256 and any(width[i:i+size]):
            changed += 1
        i += size
    assert i == len(bounds)
    delta = sum(bool(x) for x in width)
    largest = max(width)
    # Every genuinely smaller upper bound is sharp: adding one clock
    # either misses that RX selection or overlaps the following byte.
    for i,((lo,hi),t) in enumerate(zip(bounds,late,strict=True)):
        if t < hi:
            assert t+640 == late[i+1]
    reads = d['reads'][68:]
    assert all(v == t and l == s+33 and l < t+1280 for (t,s),(v,l,b) in zip(bounds,reads,strict=True))
    for k in range(len(nominal)):
        assert reads[k][0] == nominal[k] and reads[k][2] == d['received'][68+k][1]
    result = (changed,delta,largest,len(str(ways)),ways.bit_length()-1)
    assert result == {0:(158,399,453,339,1125),200:(153,399,453,326,1081),
                      275:(144,365,453,302,1000),500:(149,377,453,316,1047)}[ms]
    digest = sha256(str(ways).encode()).hexdigest()
    assert digest == {
        0:'749198fa6714e08679757c094043cfdab65daea3a2b0c80fb070ef8c81bd6ca2',
        200:'e38b1a0788b0663ec635f1048ccaac114997595433e1061c64f90c630f72e33a',
        275:'cad576cc55b3b664c53387e1e6185f270f5d662499c460be60f05647b93f7ca8',
        500:'b2ed3aa489d847fe1fc8e3c77d3c594b6cf05dad083c51a296a337d525e72f0e'}[ms]
    print('DELAY_PROOF',ms,result,digest,flush=True)
    return late


def transitions(d, guards):
    pos,pubs,end,empty = queue(d)
    ms = d['ms']
    cases = []
    for n in (238,239):
        events = [r for r in guards if r[1] == n]
        pcs = tuple(r[2] for r in events)
        last = d['commands'][n-8]
        assert pcs[:2] == (0x170ee,0x170f2)
        for t,cmd,p,q,r,exit_speed,ptr,irq in events:
            assert last < t < pubs[n][-1] and not irq
            assert next(z for u,_,z,_ in reversed(d['depths']) if u <= t) == q
            if p in (0x170f2,0x175e8):
                assert q == r and t == last+2
            last = t
        q = events[0][3]
        if q < 3 or len(pubs[n]) > 1:
            assert pcs[2:] == (0x171f4,)
            state = 'protected' if q < 3 else 'restart'
        else:
            assert pcs[2:4] == (0x175e4,0x175e8)
            if events[2][3] < 3:
                assert pcs[4:] == (0x17600,0x17604)
                state = 'changed'
            else:
                assert pcs[4:] == (0x175ec,) and events[-1][5] > 0
                state = 'joined'
        cases.append((state,q))
        if ms == 275:
            assert state == 'protected' and q == 2 and not empty
            begin = d['commands'][n-8]
            cut = end[n-3]
            assert begin < cut < events[0][0]
            before = clocks(d['rows'],begin,cut)[0]
            after = clocks(d['rows'],cut,events[0][0])[0]
            assert (before,after) == {238:(13873,6430),239:(13782,6489)}[n]
    assert cases == {0:[('joined',39)]*2,200:[('joined',14)]*2,
                     275:[('protected',2)]*2,500:[('restart',4),('joined',4)]}[ms]
    print('DELAY_DECISIONS',ms,cases,flush=True)


def check(original, delayed, ms):
    def load(folder,key):
        return json.loads((folder/f'{key}{ms}.json').read_bytes())

    d = load(original,'stop')
    late = proof(d)
    actual = load(delayed,'stop')
    evidence = load(delayed,'delay')
    assert tuple(evidence['wire']) == late
    assert load(original,'arrivals') == load(delayed,'arrivals')
    transitions(actual,evidence['guards'])
    # Trace-only diagnostic at the SPH/SREG/SPL sequence. If RX
    # arrives later the protected instruction still executes, but the
    # observer may no longer see a waiting byte at SREG restoration.
    gone = [row for row in d['deferred'] if row not in actual['deferred']]
    assert gone == ([[149370674,212350,8537,8523]] if ms == 200 else [])
    for tick,*_ in gone:
        i, = (i for i,(before,_,_) in enumerate(d['reads'])
              if i >= 68 and before <= tick < late[i-68])
        assert (i,d['reads'][i][0],late[i-68]) == (5719,tick-1,tick+1)
        assert tick < late[i-68] == d['rows']['25'][i][1]
    d['deferred'] = [row for row in d['deferred'] if row not in gone]
    print('DELAY_RESTORES',ms,gone,flush=True)
    for i,t in enumerate(late,68):
        d['rows']['25'][i][0] = t
        d['received'][i][0] = t
        d['reads'][i][0] = t
    assert actual == d, [k for k in actual if d.get(k)!=actual[k]]
    print('DELAY_EXECUTION',ms,max(r-t for t,r,_ in actual['reads']),flush=True)


def controls():
    checked = 0
    for first,g1,g2 in product(range(4),range(-2,3),range(-2,3)):
        for w,y in product(range(4),repeat=2):
            bounds = [(0,first),(640+g1,640+g1+w),(1280+g1+g2,1280+g1+g2+y)]
            expected = sum(a+640 <= b and b+640 <= c for a,b,c in
                           product(*(range(lo,hi+1) for lo,hi in bounds)))
            assert count(bounds) == count([(-hi,-lo) for lo,hi in reversed(bounds)]) == expected
            checked += 1
    assert checked == 1600
    for example in ((1,640),(0,642),(-1,640)):
        try:
            validate([(0,2),(640,641)],example)
        except AssertionError:
            continue
        raise AssertionError('invalid byte timing accepted')
    print('DELAY_CONTROLS',checked,3,flush=True)


def run(a, shifted_a, b, shifted_b):
    controls()
    paired.pair(a,b)
    for ms in MS:
        for stem in ('stop','arrivals','delay'):
            name = f'{stem}{ms}.json'
            left,right = shifted_a/name, shifted_b/name
            assert not left.samefile(right) and left.read_bytes() == right.read_bytes()
        check(a,shifted_a,ms)
    assert (shifted_a/'replay.json').read_bytes() == (shifted_a/'stop0.json').read_bytes()
    assert (shifted_b/'replay.json').read_bytes() == (shifted_b/'stop0.json').read_bytes()
    print('DELAY_BOTH',len(MS),'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
