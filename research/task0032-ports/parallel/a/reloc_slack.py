"""X44 V2 N15–273. Existing inputs and argument order of reloc_cruise.py."""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import sys
import reloc_cruise as cruise


def schedule(d):
    packets = d['packets']
    acks = d['acknowledgements']
    rx = d['rows']['25'][68:]
    assert len(packets) == len(acks) == 259 and len(rx) == 5666
    assert [n for n,_ in acks] == list(range(15,274))
    assert all(a[1] < b[1] for a,b in zip(acks,acks[1:]))
    for (t,s,e),(end,read,value),wire in zip(rx,d['reads'][68:],d['received'][68:],strict=True):
        assert wire == [t,value] and t == end <= s and e == s+82
        assert read == s+33 < t+1280
    hi,_ = cruise.choices(rx,rx[-1][1]+640)  # No byte after N273.
    groups = []
    previous = d['reads'][67][0]
    i = 0
    for j,(n,start,stop) in enumerate(packets):
        ready = d['states'][4]['at']+10000 if j < 5 else acks[j-5][1]+640
        first = max(previous,ready)
        if n == 238:
            assert first == d['before'] == 143644506
            first += d['ms']*16000
        assert n == 15+j and start == first and stop < acks[j][1]
        k = i+(22 if n <= 270 else 10 if n <= 272 else 14)
        assert [r[0] for r in rx[i:k]] == list(range(start+640,stop+1,640))
        assert start+640*(k-i) == stop
        # A rigid packet cannot move even one cycle later.
        assert min(s-t for t,s,e in rx[i:k]) == hi[i] == 0
        if start > previous:
            groups.append((n,i))
        else:
            assert start == previous
        if n == 237:
            assert stop+hi[k-1] <= acks[218][1]+640  # Fixed pause origin.
        i,previous = k,stop
    assert i == len(rx)
    assert [n for n,_ in groups if n < 238] == [15,*range(22,238)]
    tail = [(n,i) for n,i in groups if n >= 238]
    assert [n for n,i in tail] == [238,*range(239 if not d['ms'] else 244,274)]
    assert sum(h>0 for h in hi[:tail[0][1]]) == 408
    advance = 0
    if d['ms']:
        # If the pause itself is shortened, an earlier RX-ready byte
        # must still arrive strictly AFTER the last preceding TX selection.
        tx = [r[1] for r in d['rows']['26']]
        assert tx == sorted(tx) and tx[0] < rx[0][0]
        burst = rx[tail[0][1]:tail[1][1]]
        limits = [(t,tx[bisect_right(tx,t)-1]) for t,s,e in burst]
        advance = min(t-last-1 for t,last in limits)
        assert all(t-advance > last for t,last in limits)
        assert any(t-advance-1 == last for t,last in limits)
        assert 0 < advance < min(packets[j][1]-acks[j-5][1]-640 for j in range(223,229))
    return len(groups),len(tail),sum(h>0 for h in hi),max(s+33-t for t,s,e in rx),advance


def main(arduino,native_zip,short,v2,short_native,v2_native):
    cruise.gates(arduino,'b324bad2661b31782bf024d73192efb81e17c0f8624a6db87d28c78119c7ffcb')
    cruise.gates(native_zip,cruise.NATIVE.decode())
    for ms,expected in [(0,(253,36,464,835,0)),(200,(248,31,458,815,89)),
                        (275,(248,31,435,784,57)),(500,(248,31,427,784,164))]:
        root,native = (short,short_native) if ms < 275 else (v2,v2_native)
        name = f'{ms}.json'
        raw = (root/name).read_bytes()
        assert sha256(raw).hexdigest() == cruise.PINS[str(ms)] and raw.count(cruise.PILOT) == 1
        assert (native/name).read_bytes() == raw.replace(cruise.PILOT,cruise.NATIVE)
        d = json.loads(raw)
        assert d['ms'] == ms and d['case'] == str(ms) and d['elf'].encode() == cruise.PILOT
        actual = schedule(d)
        assert actual == expected
        print('X44 V2',ms,*actual)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 7:
        raise SystemExit('Use assertions. Supply ZIP3007 ZIP1443 SHORT V2 SHORT_NATIVE V2_NATIVE.')
    main(*map(Path,sys.argv[1:]))
