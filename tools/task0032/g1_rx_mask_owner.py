#!/usr/bin/env python3
"""Recover foreground PCs at three minimum UART reserves, with no injected delay.

Arguments: bound meter directory, build ZIP, extracted build and checked capture
RF2000.sweep.on.{60,75}.p12000.z for paired-ramp-64 and projecteq-fixed-64,
or RF2000.sweep.on.60.p320.z for slotaxis-ramp-64. Use separate processes.
The .z file must reproduce in full after decompression.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zlib

# Bind all inputs and observations independently of ZIP timestamps, debug
# paths and local commit metadata. The *current* archive must still match
# the meter and the complete repeated document including all metadata.
# feed, minimum, byte, offset of byte completion from start of mask, CLI byte PC,
# exclusive cycles up to read: masked foreground, other foreground, PWM,
# Timer1 (without nested handlers), timer overflow, UART through UDR read.
SLOTAXIS = '949a4ab4e3ae30b2b8be4ef63a379987542de58d054a3e61903a892fd3fb4d5e'
CASES = {
    SLOTAXIS: (60, 192, 3729, 81, 0x1207c, (271, 0, 561, 143, 80, 33)),
    'e098e179ff6fc84a9a110c4af1be0eebbbaee2e9bc2917718de649c94cb461de':
        (75, 143, 5757, 2, 0x13582, (368, 2, 340, 314, 80, 33)),
    'ed79912e1d5a9ed095d3d64c27aeaa9f41153a4e99ccd745b11a70e8121794a2':
        (60, 156, 3709, 70, 0x1919e, (300, 0, 340, 371, 80, 33)),
}


def account(row, a, b, start, end):
    # Partition on every observed edge. Each interval belongs to the
    # innermost IRQ, or to the actual foreground slice covering it.
    spans = [(max(s['start'], a), min(s['end'], b), s['vector'])
             for s in row['irqSpans'] if s['end'] > a and s['start'] < b]
    fg = row['actualForeground']['foregroundSlices']
    edges = sorted({a, b, end} | {t for s, e, _ in spans for t in (s, e)})
    counts = {key: 0 for key in ('mask', 'other', 22, 17, 23, 25)}
    for left, right in zip(edges, edges[1:]):
        active = [(s, e, v) for s, e, v in spans if s <= left and right <= e]
        slices = [(s, e) for s, e in fg if s <= left and right <= e]
        if active:
            assert not slices
            s, e, key = min(active, key=lambda x: x[1] - x[0])
            assert all(lo <= s and e <= hi for lo, hi, _ in active)
        else:
            assert len(slices) == 1
            key = 'mask' if start <= left < end else 'other'
        counts[key] += right - left
    assert sum(counts.values()) == b - a
    return tuple(counts.values())


def measure(meter, archive, evidence, source):
    sys.path.insert(0, str((meter / 'tools/task0032').resolve()))
    import g1_combined_sweep as sweep
    raw = source.read_bytes()
    doc = json.loads(zlib.decompress(raw))
    observed = json.dumps([doc['work'], doc['rows']], sort_keys=True, separators=(',', ':'))
    key = sha256(observed.encode()).hexdigest()
    feed, minimum, byte, displacement, cli, costs = CASES[key]
    offset, length, count = (320, 352, 213) if key == SLOTAXIS else (12000, 370, 223)
    assert doc['testedMerge'] == sweep.SHA and doc['board'] == 'RF2000'
    assert sha256((evidence / 'RF2000/build/Repetier.ino.elf').read_bytes()).hexdigest() == doc['elf']
    assert doc['archiveSha256'] == sha256(archive.read_bytes()).hexdigest() == sweep.DIGEST
    row, = doc['rows']
    reads = row['actualRx']['byteReads']
    gap, index = min((c['complete'] - a['readComplete'], i)
                     for i, (a, c) in enumerate(zip(reads, reads[2:])))
    assert (gap, index) == (minimum, byte)
    a, b = reads[index]['complete'], reads[index]['readComplete']
    masks = row['actualForeground']['observedIclearIntervals']
    (start, end), = [(t, u) for t, u in masks if t <= a < u]
    assert start == a - displacement and end - start == length
    assert account(row, a, b, start, end) == costs
    assert sum(costs) + gap == reads[index + 2]['complete'] - a == 1280
    del observed, doc, row, reads, masks
    setup = sweep.Sweep.setup
    events = []

    def watch(self, fg, *args):
        setup(self, fg, *args)
        boundary = fg.boundary

        def observe(pc):
            now = fg.clock.now()
            if start - 1 <= now <= end:
                events.append((now, pc, fg.c.img.code[pc][1], fg.c.flag(7)))
            boundary(pc)

        fg.boundary = observe

    sweep.Sweep.setup = watch
    with TemporaryDirectory() as temp:
        out = Path(temp) / 'sweep.z'
        sys.argv = [sweep.__file__, '--archive', str(archive), '--evidence', str(evidence),
                    '--advance', 'on', '--feed', str(feed), '--offset', str(offset), '--out', str(out)]
        sweep.main()
        assert zlib.decompress(out.read_bytes()) == zlib.decompress(raw)
    assert events[0] == (start - 1, cli, 'cli', True)
    assert events[1] == (start, cli + 2, 'call', False)
    assert events[-2] == (end - 1, cli + 28, 'out', False)
    assert events[-1] == (end, cli + 30, 'rjmp', True)
    assert len(events[1:-1]) == count and all(not e[3] for e in events[1:-1])
    print(json.dumps(dict(sha256=sha256(raw).hexdigest(), cli=hex(cli), restore=hex(cli + 28),
                          start=start, end=end, complete=a, read=b, cycles=costs, gap=gap,
                          instructions=len(events[1:-1]), releaseProof=False)))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    measure(*map(Path, sys.argv[1:]))
