#!/usr/bin/env python3
"""Locate UART service gaps at the last queued E wait, then replay each maximum.

The search covers the declared phase axis, not arbitrary prehistory or RX traffic.
Only first RXC in an otherwise empty receiver is optimized. Re-run the real payload
at the selected boundary, including the other three bytes and the ring.
"""
import argparse
from hashlib import sha256
import json
import multiprocessing
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch
from zipfile import ZipFile


def search(phase):
    import nested_e_linked as ne
    events = []
    free = set()

    class Service(ne.NestedE):
        last_return = -1

        def run(self, vector, entry, elapsed=0, **kwargs):
            # One NOP is mandatory after a top-level RETI. A free interval
            # thereafter offers an opportunity on every foreground clock.
            if entry > self.last_return+1:
                events.extend((self.last_return+1, entry-1))
                free.add((self.last_return+1, entry-1))
            self.last_return = super().run(vector, entry, elapsed, **kwargs)
            return self.last_return

        def close_rx_gap(self, end, pc):
            # Called only if E, PWM and OVF did not take this opportunity.
            # The stop PC is not an instruction in the interrupted code.
            if pc != self.stop_pc:
                assert self.c.mem[0xc1] & 0x80
                events.append(end)
            super().close_rx_gap(end, pc)

    with patch.object(ne, 'NestedE', Service):
        row = q.replay(*inputs, phase, 300000, 1/32, False, True, *scenario)
    assert events == sorted(events)
    first = row['lastXFall']+q.DETECT_TO_RXC+1
    end = row['idleEntry']
    assert first < end < 300000 and events[0] < first and events[-1] > end
    # Only the endpoints of a free interval are logged. An interior
    # arrival there has no delay. If the restriction to first..end
    # intersects a free interval, project the free part separately.
    def gaps():
        for left, right in zip(events, events[1:]):
            if right < first or left >= end or right <= left:
                continue
            at = max(first, left+1)
            if (left, right) in free:
                yield 0, at, at
            else:
                yield right-at, at, right
    return (*max(gaps()), phase)


def main():
    global inputs, scenario, q
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path)
    ap.add_argument('sha')
    ap.add_argument('digest')
    ap.add_argument('checkout', type=Path)
    ap.add_argument('--board')
    ap.add_argument('--stride', type=int, default=1)
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--reference', action='store_true')
    a = ap.parse_args()
    assert __debug__ and 0 < a.jobs <= 12 and 1 <= a.stride <= 100
    sys.path.insert(0, str(a.checkout.resolve()/'tools/task0032'))
    import queued_e_wait as q
    from advance_chain_linked import MotionPathCharge
    from nested_e_linked import receiver_bounds
    assert sha256(a.archive.read_bytes()).hexdigest() == a.digest
    energy = runpy.run_path(str(Path(q.__file__).with_name('advance-debt-linked.py')))['load_energy']()
    with ZipFile(a.archive) as z, tempfile.TemporaryDirectory() as work:
        summary = json.loads(z.read('summary.json'))
        irq = json.loads(z.read('task0032/irq-cpu.json'))
        transport = json.loads(z.read('task0032/linked-transport.json'))
        assert summary['sha'] == irq['testedMerge'] == transport['candidate_sha'] == a.sha
        assert not summary['failures'] and set(summary['targets']) == set(q.BOARDS)
        assert transport['character_cycles'] == 640 and transport['clock_hz'] == 16000000
        for board in q.BOARDS:
            info = transport['boards'][board]
            assert summary['targets'][board]['elf_sha256'] == info['elf_sha256']
            for member, key in [('build/Repetier.ino.elf', 'elf_sha256'), ('disassembly.txt', 'disassembly_sha256')]:
                assert sha256(z.read(f'{board}/{member}')).hexdigest() == info[key]
            for header in ['ExtrusionCompensation.h', 'PreparedDirectProfile.h']:
                z.extract(f'{board}/build/sketch/{header}', work)
        mod = energy.load_interpreter(Path(work))
    phases = sorted(set(range(1, 3002, a.stride)) | {2480, 2646, 3001})
    print('tested', a.sha, 'phases', len(phases), 'only between last X fall + 617 and idle entry', flush=True)
    for board in ([a.board] if a.board else q.BOARDS):
        inputs = (mod, mod.Image(a.archive, board), MotionPathCharge(irq['boards'][board]),
                  receiver_bounds(transport['boards'][board]))
        for scenario in ((950, 0, 0), (958, 39936, 64512), (958, 34407936, 64512)):
            with multiprocessing.get_context('fork').Pool(a.jobs) as pool:
                rows = pool.map(search, phases, chunksize=4)
            assert len(rows) == len(phases)
            gap, first, opportunity, phase = max(rows)
            count = sum(x+33 >= 1280 for x, *_ in rows)
            # Replay before asserting, so a failed FIFO limit retains evidence.
            result = q.replay(*inputs, phase, first, 1/32, False, True, *scenario)
            print('LAST', board, scenario, 'phase', phase, 'first', first,
                  'firstResponse', result['response'], 'burstMax', result['maximum'],
                  'dropped', result['dropped'], 'phasesAtOrOver1280', count, flush=True)
            assert result['response'] == gap+33 == opportunity-first+33, result
            if a.reference:
                if scenario[0] == 950:
                    assert count and result['dropped'] and result['flags'] == 8
            else:
                q.check(result, False)
                assert not count


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
