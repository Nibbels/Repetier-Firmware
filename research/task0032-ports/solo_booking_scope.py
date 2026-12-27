#!/usr/bin/env python3
"""RF2000-X44 #2995. Interior X cadence, arithmetic and E margin.

Run solo_booking.py first. This checker reuses its JSON as the replay
record and separately rebuilds the Timer1 entry and post-edge floors.
"""
import hashlib
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import edge_floor
import solo_booking as book


def graph(z, cfgdir):
    stamp = hashlib.sha256(b''.join(
        p.name.encode()+bytes(1)+hashlib.sha256(p.read_bytes()).digest()
        for p in sorted(cfgdir.glob('*.py')))).hexdigest()
    assert stamp == '51f78cca77d70ab3104e75bf91e96f40e9532a3599cf2909e1db2932b7356e3d'
    assert hashlib.sha256(Path(edge_floor.__file__).read_bytes()).hexdigest() == (
        '84ff31260477fa4d7951bf80dd65b72523a6e7adb8960dc76fbe83266e01e828')
    sys.path.insert(0, str(cfgdir))
    cfg = runpy.run_path(str(cfgdir/'irq-mask-cfg.py'))
    from timer1_own_budget import completed_slot_bound

    record = json.loads(z.read('task0032/irq-cpu.json'))
    assert record['testedMerge'] == book.SHA
    irq = record['boards'][book.BOARD]['17']
    budget = irq['conditionalOwnCpuBudget']
    assert budget['closedConditionalGraph'] and budget['elfSha256'] == book.ELF
    result = {}

    def inspect(g, root, ins):
        exclusion = cfg['timer1_exclusion'](g, root, ins)
        assert len(g) == irq['states'] == 38254 and exclusion == irq['selfMask']
        landmarks = {}
        plain, with_e, post = edge_floor.check(
            z, book.BOARD, cfg, g, root, ins, landmarks=landmarks, triple=True)
        assert landmarks['rise'] == 0x2d65e
        assert (plain[0], with_e[0], post[0]) == (383, 471, 27)
        # Recompute the maximum over the full condensed linked graph.
        markers = [0x294b2, 0x2d968]
        assert all(ins[p][1] == 'nop' and ins[p-2][1] == 'sei' for p in markers)
        assert completed_slot_bound(g, markers) == budget['completedSlotBound']
        assert budget['completedSlotBound']['maximumCompletedSlots'] == 1
        result.update(states=len(g), group=1, plainX=plain[0], withE=with_e[0], afterX=post[0])
        return exclusion

    with patch.dict(cfg['inventory'].__globals__, timer1_exclusion=inspect):
        cfg['inventory'](z, book.BOARD)
    return result


def cadence(z, linked):
    def source(name):
        return z.read(book.BOARD+'/build/sketch/'+name).decode()

    executor = source('StepExecutor.cpp')
    assert 'const fast8_t max_loops = 1;' in executor
    assert 'const uint16_t denom=uint16_t(clock.peak+nextRoot);' in executor
    assert 'stepIntervalTicks=delay;' in executor
    hal = source('HAL.cpp')
    for line in ('TCCR1B = (_BV(WGM12) | _BV(CS10));',
                 'delay = remaining - 1U;', 'setMotionTimer(delay, remaining != 0);',
                 'stepperWait = delay + 1U;', 'stepperWait = CompareDeadline::remaining('):
        assert line in hal
    assert '65536 exact shared distance-energy period values PASS' in z.read(
        'host/energy-period-exact.txt').decode()
    vmax = book.V_MAX
    assert vmax == 14939 and vmax*vmax == 223173721 < (1 << 31)
    assert 2*vmax == 29878 < 65536
    periods = [(32_000_000+d-1)//d for d in range(1, 2*vmax+1)]
    assert min(periods) == book.GAP == 1072
    assert (32_000_000+2*vmax+1)//(2*vmax+2) == 1071
    assert max(periods) + 65535 + 1 == 32065536 < (1 << 31)
    # A stable compare contributes p+1 and passes the unspent remainder.
    # A sticky compare retains D+1 regardless of p. See the potential
    # argument in the note, including counter resets before selection.
    for p in range(65536):
        for d in (max(0, p-1), p, p+1, 32065535):
            left = max(0, d-p)
            assert p+1+left >= d+1 and (not left or p+1+left == d+1)
            assert d+1 <= 32065536
    gap = min(periods)+linked['withE']+linked['afterX']
    assert gap == 1570
    return gap


def replay(record, gap):
    assert record['board'] == book.BOARD and record['commit'] == book.SHA
    assert record['archive'] == book.DIGEST and record['elf'] == book.ELF
    for name in ('steady', 'signed', 'held'):
        row = record['functional'][name]
        events = row['events']
        assert row['observations']['periodMin'] == 1072
        lines = edges = 0
        for n, signed, gain, count in row['profiles']:
            assert n in (30, 31, 1402) and 1 <= abs(signed) <= 4
            assert 0 <= gain <= book.GAIN and count > 0
            edges += count*n
            lines += count
        assert edges == events['x'] and events['prefix'] == 432
        if name == 'held':
            assert (lines, edges) == (2, 1433)
        else:
            assert (lines, edges) == (256, 9174)
    # Only the 255 short lines, credit zero time across every join.
    n, inner = 9174-1402, 9174-1402-255
    assert (n, inner) == (7772, 7517)
    theoretical = 16_000_000*n*10000//(15238*inner*gap)
    assert theoretical == 6914 and theoretical+1 < 9800
    # A binary32 calibration check is independent of the nominal decimal.
    assert 16_000_000*n*100 < book.f32(152.38)*inner*gap*(theoretical+1)
    return dict(shortEdges=n, innerGaps=inner, minCycles=inner*gap,
                upperMmPerSecondExclusive=(theoretical+1)/100)


def window(step, jitter, ratio=book.AUTO):
    # For any m consecutive gaps within one line, require at least
    # max(0,m*step-jitter) clocks. Do not spend the jitter allowance per gap.
    u, sc, block, first, drain = book.UNIT, book.SC, 6666, 19585, 18530
    assert 0 <= ratio <= u and step > 0 and jitter >= 0
    cost = 10*block*(u+ratio)

    def credit(m):
        return 9*max(0, m*step-jitter)*u

    suffix = prefix = inside = 0
    for n in (30, 31, 1402):
        full = credit(n-1)
        if cost*(book.REQUEST+1) > full*sc or 10*block*ratio > full:
            return None
        for e in range(1, 5):
            pos = [j*n//e for j in range(e)]
            for a, first_x in enumerate(pos):
                suffix = max(suffix, (e-a)*cost-credit(n-1-first_x))
                prefix = max(prefix, (a+1)*cost-credit(first_x-1))
                for b in range(a, e):
                    inside = max(inside, (b-a+1)*cost-credit(pos[b]-first_x-1))
    c = (max(inside, suffix+prefix+cost)+10*block*(u-1))//u
    excess = 1 + (c+9*first)//(10*block)
    bound = excess+book.CAP
    assert bound < 16382
    return dict(burst=c, baseResidual=[-bound, excess], pendingAbs=bound,
                signedEpoch=c+10*first+10*block*(book.CAP-1),
                drainToLastPulse=drain+(bound-1)*block)


def margins(record, gap):
    t = record['timing']
    assert (t['block'], t['first'], t['drain']) == (6666, 19585, 18530)
    assert window(1072, 0) == record['atFixed'] == book.bounds(t)
    def minimum(span):
        return next(v for v in range(1, 2000) if window(v, 0, span))
    first = minimum(book.AUTO)
    assert first == 939 and window(first-1, 0) is None
    same = next(v for v in range(first, 1073) if window(v, 0)['pendingAbs'] <= 40)
    max_ratio = 9*29*gap*book.UNIT*book.SC//(10*6666*(book.REQUEST+1))-book.UNIT
    assert max_ratio == 6340465 and window(gap, 0, max_ratio+1) is None
    assert window(gap, 0, book.UNIT) is None and minimum(book.UNIT) == 1789
    # A hypothetical group of g coincident steps every g*1071 clocks.
    # The per-slot transactions must still be ordered between adjacent edges.
    step = 1071
    assert step < 16_000_000/(98*book.f32(152.38)) < step+1
    maximum = 3831
    assert window(step, maximum) and window(step, maximum+1) is None
    groups = {g: window(step, (g-1)*step) for g in range(1, 6)}
    assert all(groups[g] for g in range(1, 5)) and groups[5] is None
    return dict(fixed=window(gap, 0), maxRatio=max_ratio,
                atMaxRatio=window(gap, 0, max_ratio), minGap=first,
                atMinGap=window(first, 0), minGapFor40=same,
                maximumJitterAt1071=maximum, hypothetical=groups)


def main(source, archive, data):
    if not __debug__:
        raise SystemExit('assertions required')
    with archive.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == book.DIGEST
    with ZipFile(archive) as z:
        assert hashlib.sha256(z.read(book.BOARD+'/build/Repetier.ino.elf')).hexdigest() == book.ELF
        linked = graph(z, source/'tools/task0034')
        gap = cadence(z, linked)
    record = json.loads(data.read_text())
    print(json.dumps(dict(commit=book.SHA, board=book.BOARD, linked=linked, gap=gap,
                          speed=replay(record, gap), margins=margins(record, gap),
                          conditional=True, releaseProof=False), indent=2))


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
