"""Which interrupt was already executing when one continuous RX sequence began?

Read the seven joint_reach_capture directories. Actual costs and order only.
A selection AT the cut is fresh. A service ending there contributes no work.
"""
from bisect import bisect_left
from collections import Counter
from pathlib import Path
import sys

import joint_reach as reach
from solo_nested_tx import POINTS


def analyze(folder, counts, maxima):
    rec, slots, pcs = reach.load(folder)
    spans, calls, *_ = reach.verify(rec, slots, pcs)
    ledger, stats = reach.accounting(spans, calls, rec)
    stamp = {s[0]: s for s in rec['services']}
    assert len(stamp) == len(spans)
    starts = list(stamp)
    assert starts == sorted(starts)
    due = {e[1]: e[0] for e in rec['epochs']}
    events = {e['start']: e for key in ('pwm', 'overflow') for e in rec[key]}
    rx = rec['rx']
    name = rec['name']
    assert name == folder.name
    n = 0

    def track(key, value, detail):
        counts[key] += 1
        maxima[key] = max(maxima.get(key, (-1,)), (value, name, *detail))

    for v, kind in ((22, 'B'), (23, 'O')):
        for t, end in calls[v]:
            e = events[t]
            track(kind+'_ack', e['acknowledge']-e['due'], (t,))
            if v == 22:
                track('B_rearm', e['rearm']-e['due'], (t,))
    for i, (start, end) in enumerate(calls[25]):
        cut = rx[i]['complete']
        if i and calls[25][i-1][1] >= cut:
            assert calls[25][i-1][0] <= start
            continue
        n += 1
        cpu, work, z = ledger(cut, end)
        assert work[-1][:2] == (25, start)
        running = [(v, t) for v,t,_ in work if t < cut]
        idx = [t for v,t,_ in work if v == 17]
        assert len(idx) <= 2 and len(running) <= 2
        if not running:
            # At the first arbitrated choice the CPU had been in foreground.
            key = 'first'+str(work[0][0])
        else:
            v, t = running[-1]
            if len(running) == 2:
                assert stamp[t][3] and running[0][0] == 17
                key = 'nested'+str(v)
            elif v != 17:
                assert not stamp[t][3]
                key = 'serving'+str(v)
            else:
                k = bisect_left(slots, t)
                nxt = starts[bisect_left(starts,t)+1]
                # The earlier of the first free RX slot and first nested
                # service determines the first open boundary. If T1 already
                # returned, a later event in the foreground cannot qualify.
                first = min(int(slots[k]), nxt)
                if first >= cut:
                    pc = stamp[nxt][2] if first == nxt else int(pcs[k]) & 0xffffff
                    assert pc == 0x9560 and (stamp[nxt][3] if first == nxt else pcs[k] >> 24), (name,i,hex(pc),t,first,nxt,cut)
                    key = 'before_first'
                else:
                    key = 'after_first'
        age = rx[i]['readComplete']-cut
        detail = i, cut, start, tuple(sorted(cpu.items()))
        track(key, age, detail)
        track('first', age, detail)
        if key == 'nested26':
            assert name == 'x47' and i in (40,41)
            assert stamp[running[-1][1]][2] == POINTS[i-40]
            assert running[-1][1] == cut-40 and cpu[26] == 34
            assert [v for v, _, _ in work] == [17,26,25]
            assert (age, cpu[17]) == ((69,2) if i == 40 else (68,1))
        if len(idx) == 2:
            assert idx[0] < cut <= idx[1] and due[idx[1]] <= idx[1]
            track('two_T1', age, detail)
            prior, current = idx
            last = spans[bisect_left(starts, prior)]
            assert [v for v, _, _ in work] in ([17,22,17,25],[17,22,17,23,25])
            assert last['end'] <= work[1][1] and work[1][1]+cpu[22] <= current
            assert work[1][1]-last['end'] <= 6 and current-work[1][1]-cpu[22] <= 6
            remain = last['end']-cut
            assert 0 < remain <= current-cut
            track('old_to_return', remain, detail)
            track('old_plus_B', remain+cpu[22], detail)
            print('BRIDGE', name, i, age, z, remain, dict(cpu),
                  [v for v, _, _ in work], hex(stamp[start][2]))

            if z:
                track('two_T1_Z', age, detail)
        if cpu[21] and cpu[22] and cpu[23]:
            track('ABO', age, detail)
            track('ABO_'+key, age, detail)
        if key == 'before_first' and name == 'x47' and i == 1463:
            assert age == 986 and cut-idx[0] == 73
            assert [(v, t-cut, length) for v,t,length in work[1:]] == [
                (23,68,80), (21,149,145), (22,295,485), (25,953,82)]
        if len(idx) == 2 and name == 'x19' and i == 3395:
            assert z and age == 934 and idx == [cut-823, cut+655]
            assert [(v,t-cut,length) for v,t,length in work] == [
                (17,-823,389), (22,390,264), (17,655,328), (23,820,80), (25,901,82)]
    assert n == stats['byte1'][0]
    return name


def run(paths):
    counts, maxima = Counter(), {}
    names = [analyze(path, counts, maxima) for path in paths]
    assert len(names) == len(set(names)) == 7 and set(names) == set(reach.REFERENCE)
    assert counts['first'] == 39333 and counts['ABO'] == 19
    assert maxima['first'][0] == 986 and maxima['two_T1_Z'][0] == 934
    for key, n, peak in [('B_ack',80664,485), ('B_rearm',80664,563), ('O_ack',20163,944),
                         ('before_first',1819,986), ('after_first',16989,934),
                         ('nested26',2,69), ('two_T1',10,934), ('two_T1_Z',2,934)]:
        assert (counts[key], maxima[key][0]) == (n, peak)
    partition = {'first17':16, 'first22':1, 'first25':16940, 'before_first':1819, 'after_first':16989,
                 'nested21':219, 'nested22':1630, 'nested23':66, 'nested26':2,
                 'serving21':86, 'serving22':1552, 'serving23':8, 'serving26':5}
    assert sum(partition.values()) == counts['first']
    assert all(counts[k] == v for k,v in partition.items())
    assert maxima['old_plus_B'][0] == 653 and maxima['old_to_return'][0] == 389
    for key in sorted(counts):
        print('CUT', key, counts[key], maxima[key], 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 8:
        raise SystemExit('Supply all seven joint_reach_capture directories')
    run([Path(x) for x in sys.argv[1:]])
