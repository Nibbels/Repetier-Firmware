"""Timer5 and conditional PA7 windows on the six native Solo jobs. Run after reloc_six and reloc_bound.

Pass the bound six-job capture directory, followed by the new directory
from reloc_progress.py. For a diagnostic run append a subset of names.
"""
from bisect import bisect_right
from hashlib import sha256
import json
from pathlib import Path
import sys

import reloc_six as six
from reloc_service import passes

DIV, TOP, GUARD, POST = 256, 12500, 4, 1024


def audit(d, timer):
    start, stop = timer['epoch'], timer['stop']
    assert 10332090 == start < stop and timer['events'] == [] and timer['phase'] == 0
    b = d['rows']['22']
    assert b[0][0] < start < b[1][0] and b[-1][3] < stop <= b[-1][0] + 4096
    assert all(r[0] == b[0][0]+i*4096 and r[0] <= r[1] < r[2] <= r[3]
               for i, r in enumerate(b))
    ticks = [r[0] for r in b[390::391]]
    assert len(ticks) == len(timer['renewals']) and ticks[0] > start
    assert stop < ticks[-1] + 391*4096
    old = start
    minimum = []
    late = []
    steps = []
    pairs = list(passes(d,b[390::391]))
    assert len(pairs) == len(ticks)
    for i, (flag, row) in enumerate(zip(ticks, timer['renewals'], strict=True)):
        t, pc, target, counter, read, sample = row
        assert pc == 0x2c84a and flag < read < t < read + DIV
        assert counter == (t//DIV - start//DIV) % 65536
        assert sample == (read//DIV - start//DIV) % 65536
        assert target == (sample + TOP) % 65536
        (_,_,a),(_,_,z) = pairs[i][2]
        assert flag < a < z < read and t-read == 22
        assert t + POST <= min(stop, flag+(1597184 if i else 1584067))
        minimum.append((old//DIV + TOP-GUARD)*DIV - t)
        late.append(t-flag)
        steps.append(t-old)
        assert (read//DIV + TOP-GUARD)*DIV > t + POST
        old = read
    minimum.append((old//DIV + TOP-GUARD)*DIV - stop)
    assert min(minimum) > 0
    assert len(d['leaseMask']) == 2*len(ticks) + 2
    # Given regular PA7 feedback and an initial HIGH, the falling transitions
    # occur inside B62, B187, ... . Bound each separation by the two enclosing
    # service intervals. These are not measurements of WDI edges.
    # The control snapshots sample PORTA on other pin changes. They
    # do not provide the time of the watchdog transitions themselves.
    flips = sorted(b[61::125]+b[124::125])
    ended = [r for _,_,_,r in flips]
    assert b[0][-1] < start < start+1024 < b[1][0]
    for t,value,_ in d['controls']:
        i = bisect_right(ended,t)
        assert start+1024 < t < stop and (i == len(flips) or t < flips[i][1])
        assert value >> 7 == 1 - i%2
    falling = [(s,r) for _,s,_,r in b[61::125]]
    windows = [(start,start)] + falling + [(stop,stop)]
    assert all(a <= b < c <= d for (a,b),(c,d) in zip(windows,windows[1:]))
    upper = max(d-a for (a,b),(c,d) in zip(windows,windows[1:]))
    assert upper <= 125*4096 + 4096
    return dict(passes=len(ticks),first=late[0],last=max(late),guard=min(minimum),
                longest=max(steps),tail=stop-timer['renewals'][-1][0],
                windows=len(falling),maxGapBound=upper,snapshots=len(d["controls"]))


def mutations(d,timer):
    timer['events'].append(1)
    try:
        audit(d,timer)
    except AssertionError:
        pass
    else:
        raise AssertionError('accepted expired timer')
    timer['events'].pop()
    for row,k in ((timer,'phase'),(timer['renewals'][1],1),
                  (timer['renewals'][1],2),(timer['renewals'][-1],3),
                  (timer['renewals'][1],5),(d['rows']['22'][61],0),(d['rows']['22'][-1],0),
                  (d['controls'][0],1)):
        mask = 128 if row is d['controls'][0] else 1
        row[k] ^= mask
        try:
            audit(d,timer)
        except AssertionError:
            pass
        else:
            raise AssertionError(('accepted mutation', k))
        finally:
            row[k] ^= mask


def run(bound,root,profiles):
    paths = six.files(bound)
    six.digest(paths)
    dig = sha256()
    for name in sorted(profiles):
        assert name in six.PROFILES
        before = json.loads(paths[name].with_name(name+'.capture.json').read_bytes())
        now = json.loads((root/(name+'.capture.json')).read_bytes())
        for key in ('map','input','image','report','origin'):
            assert before[key] == now[key]
        assert now['image']['ELF'] == '5c704fa8b53112f81477370478699d13b00dca715f2a490010f562a0a8ae2297'
        for key in (name,name+'.gaps'):
            raw = (root/key).read_bytes()
            assert raw == paths[key].read_bytes()
            assert sha256(raw).hexdigest() == now['profiles'][name][key]
        raw = (root/(name+'.t5')).read_bytes()
        d = json.loads(paths[name].read_bytes())
        timer = json.loads(raw)
        # Discard the unused placeholder from the first recorder. GPIO
        # bypasses joint_start.Trial.write and cannot be measured there.
        assert timer.pop('wdi',[]) == []
        bind = json.dumps(timer,sort_keys=True,separators=(',',':')).encode()
        dig.update(name.encode()+b'\0'+sha256(bind).digest())
        print(name, audit(d,timer))
        mutations(d,timer)
    if sorted(profiles) == sorted(six.PROFILES):
        assert dig.hexdigest() == 'e8a8bb268e06106f3c13bc3b999ea7baa41c4227bcc0332d8943a022cbbdd885'
    print('profiles',len(profiles),dig.hexdigest())


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)<3:
        raise SystemExit(__doc__)
    run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3:] or six.PROFILES)
