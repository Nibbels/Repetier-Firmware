#!/usr/bin/env python3
"""Replay each verified 370-cycle collision up to the first changed UDR read.

Use the same four arguments as g1_rx_mask_owner and its two checked inputs.
For one Timer1 dispatch only, insert two NOPs before the first CLI in the
decoded model. Stop when RX returns, before the next gate instruction.
This does not execute a rebuilt image or cover later motion or E arrivals.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zlib

from g1_rx_mask_owner import CASES, account


class Received(Exception):
    """Stop the diagnostic prefix before the temporary code can fall through."""


def compare(meter, archive, evidence, source):
    sys.path.insert(0, str((meter / 'tools/task0032').resolve()))
    import g1_combined_sweep as sweep
    from nested_e_linked import NestedE
    raw = source.read_bytes()
    doc = json.loads(zlib.decompress(raw))
    observed = json.dumps([doc['work'], doc['rows']], sort_keys=True, separators=(',', ':'))
    feed, gap, byte, displacement, _, costs = CASES[sha256(observed.encode()).hexdigest()]
    assert doc['testedMerge'] == sweep.SHA and doc['board'] == 'RF2000'
    assert sha256((evidence / 'RF2000/build/Repetier.ino.elf').read_bytes()).hexdigest() == doc['elf']
    assert doc['archiveSha256'] == sha256(archive.read_bytes()).hexdigest() == sweep.DIGEST
    assert all(sha256((meter / 'tools/task0032' / name).read_bytes()).hexdigest() == digest
               for name, digest in doc['sources'].items())
    row, = doc['rows']
    reads = row['actualRx']['byteReads']
    a, b = reads[byte]['complete'], reads[byte]['readComplete']
    deadline = reads[byte + 2]['complete']
    assert deadline == b + gap == a + 1280
    start, end = a - displacement, a - displacement + 370
    assert [start, end] in row['actualForeground']['observedIclearIntervals']
    assert account(row, a, b, start, end) == costs
    entry, = [s['start'] for s in row['irqSpans']
              if s['vector'] == 17 and end <= s['start'] < b < s['end']]
    charges = json.loads((evidence / 'task0032/irq-cpu.json').read_text())
    gate = charges['boards']['RF2000']['17']['pendingAdvanceGate']
    site = int(gate['gateEntry'], 16)
    assert [int(pc, 16) for pc in gate['gateInstructions']] == [site, site + 2, site + 4]
    del doc, observed, row, charges
    run, finish = NestedE.run, NestedE.finish_rx

    def inject(self, vector, now, *args, **kwargs):
        if now == entry:
            assert vector == 17 and self.rx.pending and self.rx.reads == reads[:byte]
            code = self.c.img.code
            assert [code[site + i][1] for i in (0, 2, 4, 6)] == ['sei', 'nop', 'cli', 'lds']
            assert site + 8 not in code
            # Reuse the linked NOP and CLI. The first RX must return inside
            # this new window, so no relocated instruction may execute.
            code[site + 8] = code[site + 4]
            code[site + 4] = code[site + 6] = code[site + 2]
        return run(self, vector, now, *args, **kwargs)

    def verify(self):
        finish(self)
        if self.entry != entry:
            return
        assert not self.records and not self.tx_records
        expected = [(22, 340), (23, 80)] if feed == 60 else [(23, 80)]
        assert self.resume[0] == site + 4 + 2 * len(expected)
        cursor = entry + 141
        assert len(self.peripheral_records) == len(expected)
        for event, (vector, duration) in zip(self.peripheral_records, expected):
            assert event == dict(vector=vector, start=cursor, end=cursor + duration)
            cursor += duration + 1
        assert self.rx_records == [dict(start=cursor, end=cursor + 82, byteId=byte)]
        read = self.rx.reads[-1]
        assert read == dict(reads[byte], readAccess=cursor + 32, readComplete=cursor + 33)
        changed = read['readComplete']
        assert b - changed == (228 if feed == 60 else 172)
        raise Received(dict(sha256=sha256(raw).hexdigest(), gate=hex(site), entry=entry,
                            feed=feed, byte=byte, oldRead=b, newRead=changed, saved=b-changed,
                            oldGap=gap, newGap=deadline-changed, releaseProof=False))

    NestedE.run, NestedE.finish_rx = inject, verify
    try:
        with TemporaryDirectory() as temp:
            sys.argv = [sweep.__file__, '--archive', str(archive), '--evidence', str(evidence),
                        '--advance', 'on', '--feed', str(feed), '--offset', '12000',
                        '--out', str(Path(temp) / 'unused.z')]
            sweep.main()
    except Received as result:
        print(json.dumps(result.args[0]))
    else:
        raise AssertionError('missing diagnostic prefix')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    compare(*map(Path, sys.argv[1:]))
