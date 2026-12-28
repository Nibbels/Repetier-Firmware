"""Count executed RXC probes and actual admissions in unchanged X44 replays."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

import solo_guard_run as guard
from solo_guard_check import RECORDS

replay = guard.replay
group = replay.group
WINDOWS = {'first': (0xbdd6, 3), 'four': (0x26904, 4)}
EXPECTED = {
    'first': {0: (18922, 6), 200: (18920, 6), 275: (18920, 7), 500: (19997, 8)},
    'four': {0: (18912, 15), 200: (18908, 12), 275: (18910, 12), 500: (19982, 17)},
}


def analyze(rows, base, n):
    counts = [Counter() for _ in range(n)]
    nested = direct = starts = before = 0
    elapsed = Counter()
    stream = iter(rows)

    def visit(pc):
        at, t, reg, vector, sent = next(stream)
        assert at == pc and not vector, (hex(pc), hex(at), vector)
        return t, reg

    for pc, start, reg, vector, sent in stream:
        assert pc == base-2
        if vector:   # preemption before the initial CLI is not a guard hit
            continue
        starts += 1
        before += int(not sent)
        own = 1  # CLI
        body = 0
        for i, count in enumerate(counts):
            p = base+14*i
            visit(p)
            _, status = visit(p+4)
            count['runs'] += 1
            if not status & 128:
                visit(p+6)
                own += 5   # LDS, SBRS, RJMP
                break
            visit(p+8)
            visit(p+10)
            count['positive'] += 1
            at, entry, reg, irq, sent = next(stream)
            assert at == p+12
            count[irq] += 1
            if irq:
                resume, _ = visit(p+12)
                body += resume-entry
            own += 7   # LDS, SBRS skipping one word, SEI, NOP, CLI
        end, _ = visit(base+14*n)
        assert end-start == own+body, (end, start, own, body)
        elapsed[own] += 1
        nested += body
        direct += own

    assert starts == counts[0]['runs']
    assert all(a['positive'] == b['runs'] for a,b in zip(counts, counts[1:]))
    return dict(probes=[dict(q) for q in counts], starts=starts, beforePackets=before,
                own=direct, nested=nested, durations=dict(elapsed))


def verify_trace(name, trace, rows):
    base, n = WINDOWS[name]
    stats = analyze(rows, base, n)
    starts, hits = EXPECTED[name][trace['ms']]
    assert stats['probes'] == [
        {'runs': starts, 'positive': hits, 25: hits}, {'runs': hits}
    ] + [{}]*(n-2)
    assert stats['durations'] == {6: starts-hits, 13: hits}
    assert stats['own'] == 6*starts + 7*hits and stats['nested'] == 82*hits
    # Cross-check actual admission, completion and UDR timing against the
    # hash-verified replay data, including any IRQ before the first CLI.
    vectors = {(int(k), event[1]): event[-1]
               for k,events in trace['rows'].items() for event in events}
    rx = {event[1]: read[1] for event,read in zip(trace['rows']['25'],trace['reads'])}
    begin = []
    early = 0
    for i, (pc,t,reg,k,sent) in enumerate(rows):
        if not k:
            if pc == base-2:
                begin.append(t)
            continue
        assert tuple(rows[i+1][:2]) == (pc, vectors[k,t])
        if pc != base-2:
            assert pc == base+12 and k == 25 and rx[t]-t == 33 and vectors[k,t]-t == 82
            early += int(not sent)
    assert len(begin) == len(trace['rows']['17']) == starts
    assert all(t < pc_time < end for (_,t,end),pc_time in zip(trace['rows']['17'],begin))
    assert (stats['beforePackets'], early) == {'first': (9386,1), 'four': (9382,3)}[name]
    stats['positiveBeforePackets'] = early
    return stats


def report(name, target, records):
    files = sorted(target.glob('*.json'))
    assert [f.name for f in files] == ['pause200.json','pause275.json','pause500.json','wet.json']
    digest = sha256(b''.join(sha256(f.read_bytes()).digest() for f in files)).hexdigest()
    assert digest == RECORDS[name] and set(records) == {0, 200, 275, 500}
    print('MATCH', name, digest, flush=True)
    for f in files[-1:] + files[:-1]:
        trace = json.loads(f.read_bytes())
        ms = trace['ms']
        print('HITS', name, ms, json.dumps(verify_trace(name, trace, records[ms])), flush=True)


def main():
    _, root, target = group.inputs()
    with patch.dict(group.HEX, {k: v[0] for k,v in guard.IMAGES.items()}):
        name = group.identify(root)
    base, n = WINDOWS[name]
    boundary = group.Pause.boundary
    records = {}

    def observe(cpu, pc):
        act = boundary(cpu, pc)
        if base-2 <= pc <= base+14*n:
            irq = cpu.irq[-1][0] if act else 0
            assert cpu.irq[0][0] == 17 and (not act or cpu.pc == irq*4)
            cpu.hitlog.append((pc, cpu.cy-5*int(bool(act)), cpu.r[24], irq, len(cpu.sent)))
        return act

    class Hits(replay.Combined):
        def __init__(self, *args, **kw):
            self.hitlog = []
            super().__init__(*args, **kw)

        def record(self, bank):
            trace = super().record(bank)
            assert self.ms not in records
            records[self.ms] = self.hitlog
            return trace

    # Hook inside the existing pause split so the append-only prefix is
    # included once per history, even on a split at an admission.
    with patch.object(replay, 'Combined', Hits), patch.object(group.Pause, 'boundary', observe):
        runpy.run_path(guard.__file__, run_name='__main__')
    report(name, target, records)


if __name__ == '__main__':
    main()
