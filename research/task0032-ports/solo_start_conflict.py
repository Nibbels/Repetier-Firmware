"""RF2000 Solo. Exclude a class of feed-only startup fixes on two exact schedules.

Run beside solo_space_host.py with the #2995 source and Arduino ZIP.
Temporary one-tool host copies only, ideal foreground and timer timing.
"""
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import sys

from pace_study import stimulus
from solo_space_host import build, replace, validate


def observer(source):
    # For a queued ordinary command the integer ceiling feeds every later
    # projection. Intervene before speed, gain, lookahead and publication.
    mark = '    if (refill && refill<stepProfile.vMax) stepProfile.vMax=refill;'
    source = replace(source, mark, mark + r"""
    if (admitDetail && ordinaryHost) {
        static unsigned order;
        ++order;
        const char* first=std::getenv("SOLO_FIRST_RATE");
        if (order==1 && first) stepProfile.vMax=uint16_t(std::atoi(first));
        std::printf("prep %u %u %u %u %u\n",order,unsigned(queuedEntries),
            unsigned(stepProfile.vMax),unsigned(refill),
            unsigned(float(F_CPU)*lookahead.distance/feedrate));
    }""")
    # Separate causal control. Only the estimator treats the third
    # admission as depth one. The queue, actual q and pacing are untouched.
    mark = '    const uint8_t queued=PrintLine::queue.count();'
    source = replace(source, mark, mark + r"""
    static unsigned calls;
    const bool resetProbe=++calls==3 && admitDetail && std::getenv("SOLO_SEED_PROBE");
    if (resetProbe) {
        assert(queued==2 && !supply.rate && supply.count==1 && !supply.steps);
        assert(move.stepsRemaining==38 && 1900-1900/8>=move.stepProfile.vMax);
    }
    const uint8_t seedDepth=resetProbe ? 1 : queued;""")
    source = replace(source, '(queued==1 && intervals==1)', '(seedDepth==1 && intervals==1)')
    return replace(source, 'supply.nextRate(sample,queued,move.stepProfile.vMax)',
                   'supply.nextRate(sample,seedDepth,move.stepProfile.vMax)')


def fixture(tmp):
    path = tmp/'trace_replay.inc'
    mark = '        ++slots;'
    path.write_text(replace(path.read_text(), mark, mark + r"""
        if (admitDetail && (slots==1 || !ring.count()))
            std::printf("retire %u %llu %u %u %u %u\n",slots,(unsigned long long)elapsedCpu,
                unsigned(ring.count()),unsigned(m.stepProfile.vMax),
                unsigned(m.stepProfile.vStart),unsigned(m.stepProfile.vEnd));"""))


def paths():
    # A and A' share the same first ordinary move. At all further q=1
    # reads before the second drain, A' requests a duration above 3T.
    a = stimulus((38, 600, 20000, 8, 150000))
    words = a.split()
    for line in (2, 3, 10):
        words[13+5*(line-1)] = '300'
    extended = ' '.join(words)+'\n'
    words = stimulus((38, 5880, 4000, 2, 0)).split()
    words[14] = '42000'
    b = ' '.join(words)+'\n'
    assert a.split()[:13] == extended.split()[:13] == b.split()[:13]
    assert a.split()[13] == extended.split()[13] == '600' and b.split()[13] == '5880'
    return a, extended, b


def replay(binary, job, rate=None, seed=False):
    env = dict(os.environ, SOLO_DETAIL='1')
    env.pop('SOLO_FIRST_RATE', None)
    env.pop('SOLO_SEED_PROBE', None)
    if rate is not None:
        env['SOLO_FIRST_RATE'] = str(rate)
    if seed:
        env['SOLO_SEED_PROBE'] = '1'
    lines = subprocess.check_output([binary,'trace'], input=job, text=True, env=env, timeout=30)
    data = {tag: [] for tag in ('offer','window','prep','retire','timed')}
    for line in lines.splitlines():
        tag, *fields = line.split()
        if tag in data:
            data[tag].append(tuple(map(int, fields)))
    rows = list(zip(data['offer'], data['window'], strict=True))
    validate(rows, job)
    assert len(rows) == 96
    for (offer, window), prep in zip(rows, data['prep'], strict=True):
        assert prep[:3] == (offer[0], window[3], window[2]) and window[1] == 38
    total, = data['timed']
    assert total[:2] == (3648,419)
    head = data['prep'][0]
    assert head[:2] == (1,0) and head[3] == 0
    assert head[2] == (rate if rate is not None else (909 if head[4] == 40714 else 1523))
    first = data['retire'][0]
    assert first[0] == 1 and first[3:] == (head[2],0,0)
    drains = [r for r in data['retire'] if not r[2]]
    assert len(drains) == total[3]+1 and drains[-1][1] == total[-1]
    return data


def slow(data, extended, seed=False):
    prep, offers, windows = data['prep'], data['offer'], data['window']
    rate = prep[0][2]
    assert prep[0][4] == 399002
    # Verify the only possible other modified calls through N16.
    # No later q=0 and every q=1 is outside the respective changed domain.
    low = [p for p in prep[1:16] if p[1] < 2]
    assert all(p[1] == 1 and p[4] == (798004 if extended else 399002) for p in low)
    assert [p[0] for p in low] == ([2,10] if rate < 1079 else [2,3,10])
    assert [r[1] for r in offers[:17]] == [320000*i+2400000*(i//8) for i in range(17)]
    assert all(r[1] == r[2] for r in offers[:17])
    first = data['retire'][0]
    assert (first[1] <= 640000) == (rate >= 1079) == (prep[2][1] == 1)
    assert windows[2][4:] == (0,1,20,0)
    early = rate < 1079 and not seed
    assert windows[7][4:] == ((0,6,120,190) if early else (0,5,100,152))
    assert windows[8][4:] == ((1900,1,170,0) if early else (0,6,270,190))
    assert windows[9][4:] == ((1900,2,190,38) if early else (844,1,20,0))
    assert prep[9][3] == (1663 if early else 739)
    total, = data['timed']
    assert total[3] == (5 if early else 1)
    assert offers[8][3] == 0 and (offers[16][3] == 0) == early
    if early:
        drains = [r for r in data['retire'] if not r[2]]
        assert [r[0] for r in drains[:2]] == [8,16]
        assert drains[0][1] < offers[8][1] and drains[1][1] < offers[16][1]


def fast(data):
    first = data['retire'][0]
    second = data['offer'][1]
    assert data['prep'][0][4] == 40714 and second[1] == second[2] == 672000
    assert (first[1] <= second[1]) == (first[3] >= 1013) == (second[3] == 0)
    assert data['timed'][0][3] == int(first[3] >= 1013)


def reject(tag, records, changes, verify):
    for key, row, field, value in changes:
        altered = deepcopy(records)
        item = list(altered[key][row])
        assert item[field] != value
        item[field] = value
        altered[key][row] = tuple(item)
        try:
            verify(altered)
        except AssertionError:
            continue
        raise AssertionError((tag,key,row,field,'altered witness accepted'))


def check(binary):
    a, extended, b = paths()
    # A first rate with T <= duration <= 3T, including rates that
    # cannot be produced by integer period quantization.
    low, high = (16000000//(duration//38) for duration in (750000,250000))
    assert (low,high) == (810,2432)
    for job, wide in ((a, False), (extended, True)):
        ref = replay(binary,job)
        slow(ref,wide)
        assert ref['timed'][0][2:5] == ((11,1,7) if wide else (23,1,9))
        assert ref == replay(binary,job,1523)
        print('A+' if wide else 'A',ref['timed'],flush=True)
        for rate in range(low,1524):
            data = replay(binary,job,rate)
            slow(data,wide)
            if rate == 1078 and wide:
                reject('A+', data, [
                    ('prep',1,4,749999), ('prep',9,1,0), ('offer',2,1,640001),
                    ('retire',0,1,640000), ('window',8,4,0), ('window',9,4,844),
                    ('offer',16,3,1), ('retire',2,0,17), ('timed',0,3,1)],
                    lambda d: slow(d,True))
            if rate in (1078,1079):
                assert data['retire'][0][1] == (640334 if rate == 1078 else 639870)
                print(rate,data['retire'][0],data['timed'],flush=True)
            if rate < 1079:
                probe = replay(binary,job,rate,seed=True)
                slow(probe,wide,seed=True)
                assert data['window'][:3] == probe['window'][:3]
                assert data['prep'][:8] == probe['prep'][:8]
                assert data['offer'][:9] == probe['offer'][:9]
                assert data['retire'][:2] == probe['retire'][:2]
    ref = replay(binary,b)
    fast(ref)
    assert ref['timed'][0][2:5] == (11,0,2) and ref == replay(binary,b,909)
    print('B',ref['timed'],flush=True)
    for rate in range(low,high+1):
        data = replay(binary,b,rate)
        fast(data)
        if rate == 1013:
            reject('B', data, [
                ('offer',1,2,672001), ('retire',0,1,672001), ('offer',1,3,1),
                ('timed',0,3,0)], fast)
        if rate in (1012,1013):
            assert data['retire'][0][1] == (672366 if rate == 1012 else 671836)
            print(rate,data['retire'][0],data['timed'],flush=True)
    print('First vMax necessary for unchanged drain counts: A and A+ >=1079, B <=1012.')
    print('3595 host jobs including 538 estimator controls. 13 edits rejected. releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Pass the #2995 source at 1b16d032 and 2995.zip with assertions enabled.')
    with build(*(Path(x).resolve() for x in sys.argv[1:]), observer, fixture) as exe:
        check(exe)
