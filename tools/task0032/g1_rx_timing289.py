#!/usr/bin/env python3
"""Offline Timer1 diagnostics for local trial 248fdb4 (paired IRQ openings).

python3 g1_rx_timing289.py build-paired.zip paired-48-60.z paired-96-60.z

Use the original four-board ZIP and the two RF2000 B64, Advance-on,
60 mm/s, offset-zero captures. SHA-256 identities are checked below.
The path minima exclude hardware entry, nesting and stalls. All branch
outcomes are permitted, with actual call and return sites retained.
The trace calculation freezes observed phases and guard samples. It
does not measure a new schedule or authorize any earlier compare.
"""
import argparse
import heapq
import json
import re
import zlib
from collections import Counter
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

REV = '248fdb4d20639d72e07b82ef6e265c29e270464a'
ARCHIVE = '739412ba90abb2d82987e0940edf8ffb49cdc800e8b56cacfcd8e598c1f0af1f'
CAPTURE = {48: '4cf87d21ceaa2e1dbffb4c6d1ce29cc75bfa7e499276dc0e886d2259f55ec4f6',
           96: '6956eaaf967e0b641a00ed8e02c149a0427c339041214a3912cb19c3c07ab35c'}
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
ORDER = ('queue', 'slot', 'probe', 'error', 'X', 'Y', 'E')
TWO = set('ld ldd lds st std sts sbi cbi adiw sbiw mul muls mulsu'.split())
ONE = set('adc add and andi asr bld bst clc cli clr com cp cpc cpi dec eor in inc ldi '
          'lsl lsr mov movw neg nop or ori out ror sbc sbci sec sei sub subi swap tst'.split())


def paths(code, start, sites, avr):
    """Shortest paths to instruction starts, adapted from g1_rx_floor.py."""
    found, seen, pending = {}, set(), [(0, start, ())]
    targets = set(sites.values())
    while pending and found.keys() != targets:
        elapsed, pc, stack = heapq.heappop(pending)
        if (pc, stack) in seen:
            continue
        assert elapsed < 700 and len(stack) < 20, found
        seen.add((pc, stack))
        if pc in sites:
            found.setdefault(sites[pc], (elapsed, pc))
        size, op, arg = code[pc]
        nxt = pc + size

        def add(addr, cycles, calls=stack):
            heapq.heappush(pending, (elapsed + cycles, addr, calls))

        if op == 'reti' or (op == 'ret' and not stack):
            continue
        if op == 'ret':
            add(stack[-1], 5, stack[:-1])
        elif op in ('sbrc', 'sbrs', 'sbic', 'sbis', 'cpse'):
            width = code[nxt][0]
            add(nxt, 1)
            add(nxt + width, 1 + width // 2)
        elif op in ('jmp', 'rjmp', 'call', 'rcall') or op.startswith('br'):
            dest = int(re.search(r';\s*0x([0-9a-f]+)\s*<', arg)[1], 16)
            if op.startswith('br'):
                add(nxt, 1)
                add(dest, 2)
            elif op.endswith('jmp'):
                add(dest, 2 if op == 'rjmp' else 3)
            else:
                add(dest, 4 if op == 'rcall' else 5, stack if dest == nxt else stack + (nxt,))
        elif op in ('push', 'pop'):
            add(nxt, 2)
        else:
            assert op in ONE | TWO | {'lpm', 'elpm'}, (hex(pc), op)
            add(nxt, 1 if not avr or op in ONE else 2 if op in TWO else 3)
    assert found.keys() == targets
    return found


def static(board, dump):
    symbols = {m[2]: int(m[1], 16) for m in re.finditer(r'^([0-9a-f]+) <(.*)>:$', dump, re.M)}
    code = {int(m[1], 16): (len(bytes.fromhex(m[2])), m[3], m[4]) for m in re.finditer(
        r'^ *([0-9a-f]+):\t((?:[0-9a-f]{2} )+) *\t([.a-z][a-z0-9.]*)\b(.*)$', dump, re.M)}
    root = symbols['__vector_17']
    prefix, pc = 0, root
    while code[pc][1] in ('push', 'in', 'eor'):
        prefix += 2 if code[pc][1] == 'push' else 1
        pc += code[pc][0]
    assert prefix == 60
    queue = symbols['StepExecutor::performQueueMove()']
    slot = symbols['long StepExecutor::performMove<(unsigned char)1>(PrintLine*)']
    end = min(v for v in symbols.values() if v > slot)
    sites, samples, stores = {queue: 'queue', slot: 'slot'}, [], []
    for pc, (size, op, arg) in code.items():
        if not slot <= pc < end:
            continue
        operand = arg.split(';')[0].strip()
        if op == 'sbi' and operand in ('0x11, 0', '0x11, 6'):
            sites[pc] = 'X' if operand.endswith('0') else 'Y'
        if op == 'sts' and 'StepExecutor::stepErrors' in arg:
            sites[pc] = 'error'
        if op == 'lds' and 'Printer::extrusionOutput' in arg:
            sites[pc] = 'probe'
        if op == 'sts' and re.search(r'<Printer::extrusionOutput(?:\+0x1)?>', arg):
            sites[pc] = 'E'
            if '<Printer::extrusionOutput>' in arg:
                stores.append(pc + size)  # after the low byte, including any extra E
        if op == 'lds' and '0x0084' in arg:
            samples.append(pc)
    assert len(stores) == 2 and len(samples) == 8
    lower, avr = (paths(code, root, sites, exact) for exact in (False, True))
    assert tuple(lower[k][0] for k in ORDER) == (160, 198, 246, 273, 312, 316, 328)
    assert tuple(avr[k][0] for k in ORDER) == (184, 232, 286, 326, 379, 384, 393)
    assert all(lower[k][1] == avr[k][1] for k in ORDER)
    assert 'extrusionOutput+0x10>' in code[avr['probe'][1]][2]
    x = avr['X'][1]
    anchor = min(pc for pc in samples if pc > x)
    assert code[anchor + 4][1] == 'lds' and '0x0085' in code[anchor + 4][2]

    def distance(start, stops):
        return tuple(paths(code, start, dict.fromkeys(stops, 'A'), exact)['A'][0]
                     for exact in (False, True))

    gaps = [distance(start, [anchor]) for start in [root, *stores, x + 2]]
    assert gaps == [(331, 408), (102, 145), (110, 156), (18, 27)]
    other = [distance(pc, samples) for pc in stores]
    assert other[0][0] < 96  # the selected X path cannot certify arbitrary samples
    print(board, 'prefix', prefix, 'vector to', {k: (lower[k][0], avr[k][0]) for k in ORDER})
    print(' X sample', hex(anchor), 'from vector, base E, extra E, X', gaps, 'any sample from E', other)
    # Negative control in the private parsed graph.
    code[root] = (4, 'call', f'; 0x{queue:x} <queue>')
    code[root + 4] = (2, 'reti', '')
    early = paths(code, root, sites, True)
    assert early['queue'][0] == 5 and all(early[k][0] < avr[k][0] for k in ORDER)
    return anchor


def census(count, path, elf, x_pc):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == CAPTURE[count], path
    data = json.loads(zlib.decompress(raw))
    assert (data['testedMerge'], data['archiveSha256'], data['elf']) == (REV, ARCHIVE, elf)
    assert (data['board'], data['kind'], data['advance'], data['credit']) == ('RF2000', f'credit-{count}', 'on', 127)
    row, = data['rows']
    slots = [v for v in row['newGenerationEnergyBoundaries']['records'] if v['consumedSlots']]
    edges = [e for e in row['actualPlanner']['physicalXYZEdges']
             if e['generation'] > 0 and e['axis'] == 'X' and e['value']]
    assert len(slots) == len(edges) == 3072 and row['status'] == 'completed'
    distance = 1536 / row['initialPlanner']['stepsPerMm'][0]
    totals, requests, short = Counter(), [], []
    for i, (a, b) in enumerate(zip(slots, slots[1:])):
        t = a['timerCommit']
        epoch = t['compareEpoch']
        assert a['start'] <= edges[i]['cycle'] < a['end']
        assert a['consumedGeneration'] == edges[i]['generation']
        assert t['nextCompareEpoch'] == b['timerCommit']['compareEpoch'] == epoch + t['finalTop'] + 1
        assert t['stepperWaitBefore'] == t['stepperWaitAfter'] == 0
        reads = t['reads']
        assert [x['address'] for x in reads] == [54, 132, 133, 132, 133, 54, 54]
        assert all(not x['value'] & 2 for x in reads if x['address'] == 54)
        anchor, guard = [reads[j]['cycle'] - epoch for j in (1, 3)]
        assert reads[1]['pc'] == x_pc and anchor > edges[i]['cycle'] - epoch
        for j in (1, 3):
            assert reads[j]['cycle'] - epoch == reads[j]['value'] + 256 * reads[j + 1]['value']
        request, period = t['calls'][0]['returnValue'], b['consumedPeriod']
        assert request == anchor + period and request < 65280
        assert t['finalTop'] == max(request, guard + (160 if request < 3000 else 128))
        middle = 768 <= i < 2304
        if middle:
            totals.update(planned=period, anchor=anchor, clamp=t['finalTop'] - request, ctc=1)
        if a['consumedGeneration'] != b['consumedGeneration']:
            continue
        requests.append(request)
        if not middle or request >= 3000:
            continue
        before, after = a['before'], a['after']
        assert before['profile']['primaryAxis'] == 0 and before['profile']['delta'][1:3] == [0, 0]
        reuse = not t['periodPublications']
        if reuse:
            assert before['queuedRate'] == before['clock']['peak'] == after['queuedRate'] == after['clock']['peak']
            assert before['clock']['ticks'] == after['clock']['ticks'] == before['queuedRate'] ** 2
            assert a['consumedPeriod'] == period
        short.append((request, guard, anchor, reuse))
    actual = edges[2304]['cycle'] - edges[768]['cycle']
    totals['edgeOffset'] = (edges[2304]['cycle'] - slots[2304]['timerCommit']['compareEpoch']
                            - edges[768]['cycle'] + slots[768]['timerCommit']['compareEpoch'])
    assert sum(totals.values()) == actual and len(requests) == 3072 - count
    crossings = {k: sum(q >= 3000 > q-k for q in requests) for k in (8, 51, 96, 128, 160, 192, 224, 256, 286, 379)}
    assert (actual, crossings[96], crossings[128]) == {48: (3805664, 92, 114), 96: (4268239, 35, 46)}[count]
    eligible = [r for r in short if r[3]]
    assert len(eligible) == {48: 1485, 96: 1039}[count]
    print(count, 'G1, all internal returns', len(requests), 'would cross 3000', crossings)
    print(' observed middle', actual, dict(totals), 'mm/s', round(16e6 * distance / actual, 3))
    print(' frozen guards and IRQ phases only, no schedule prediction')
    print(' subset, count, K, arithmetic difference, equivalent mm/s, guard-limited rows')
    for label, rows in (('reuse-short', eligible), ('all-short', short)):
        for k in (18, 27, 51, 96, 128, 160, 192, 224, 256, 286, 379):
            assert all(anchor >= k for _, _, anchor, _ in rows)
            gain = sum(max(0, min(k, t - guard - 160)) for t, guard, _, _ in rows)
            if label == 'reuse-short' and k in (96, 128):
                assert gain == len(rows) * k
            print(' ', label, len(rows), k, gain, round(16e6 * distance / (actual - gain), 3),
                  sum(t - guard - 160 < k for t, guard, _, _ in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('archive', 'trace48', 'trace96'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Assertions must be enabled')
    assert sha256(args.archive.read_bytes()).hexdigest() == ARCHIVE, args.archive
    print('Static lower paths (conservative, ATmega2560) in cycles, excluding endpoint')
    with ZipFile(args.archive) as z:
        summary = json.loads(z.read('summary.json'))
        assert summary['sha'] == REV and not summary['failures']
        anchors = {b: static(b, z.read(b + '/disassembly.txt').decode()) for b in BOARDS}
    for count, path in ((48, args.trace48), (96, args.trace96)):
        census(count, path, summary['targets']['RF2000']['elf_sha256'], anchors['RF2000'])


if __name__ == '__main__':
    main()
