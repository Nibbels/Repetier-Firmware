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


def use_profile(path):
    import advance_chain_linked as chain
    from printline_layout import SLOT_SIZE
    # Rebuild with the RF2000 host planner. Bind all slot bytes, calibration
    # and command fields. Timer and receiver initial phases remain synthetic.
    payload = path.read_bytes()
    assert sha256(payload).hexdigest() == 'cb7a725820bb31d24f192cbd8e0bf24c2369fed2d720ca45024a0fd8d17ec9a9'
    real = json.loads(payload)
    assert len(real) == 14
    original = chain.prepare_chain

    def actual(mod, img, segments, maximum, join, ratio, advance, interval):
        c, line, queue = original(mod, img, segments, maximum, join, ratio, advance, interval)
        profile, = [r for r in real if (r['first'], r['join'], r['interval']) == (7, join, interval)]
        slots = [bytes.fromhex(z) for z in profile['slots']]
        assert SLOT_SIZE == 65 and [len(s) for s in slots] == [65, 65] and not advance
        assert maximum == 5000 and ratio == 1/32 and [s[2] for s in slots] == [0, 3]
        c.mem[line:line+130] = bytes(130)
        start = line + 14*SLOT_SIZE
        c.mem[start:start+130] = b''.join(slots)
        c.put(queue+2, 14)
        c.put(queue+3, 16)
        c.symput("StepExecutor::directionOwner", 1)
        c.symput(chain.OUTPUT, 0, 4, 9)
        c.symput(chain.OUTPUT, 1, 1, 13)
        c.mem[0x22] |= 1 << 6
        return c, line, queue
    chain.prepare_chain = actual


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
    def gaps(start, stop):
        for left, right in zip(events, events[1:]):
            if right < start or left >= stop or right <= left:
                continue
            at = max(start, left+1)
            if (left, right) in free:
                yield 0, at, at
            else:
                yield right-at, at, right
    # Also cover a first RX start bit anywhere before or during X motion.
    # No prior byte, one foreground NOP after RETI. Keep the two maxima
    # separate so an earlier interval can never hide the tail regression.
    early = q.DETECT_TO_RXC+1
    assert events[0] < early < first
    return (*max(gaps(first, end)), phase, *max(gaps(early, first-1)))


def main():
    global inputs, scenario, q
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('archive', type=Path)
    ap.add_argument('sha')
    ap.add_argument('digest')
    ap.add_argument('checkout', type=Path)
    ap.add_argument('--board')
    ap.add_argument('--real', type=Path)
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
    print('tested', a.sha, 'phases', len(phases), 'first RXC 617 through idle entry inclusive', flush=True)
    if a.real:
        use_profile(a.real)
    for board in ([a.board] if a.board else q.BOARDS):
        inputs = (mod, mod.Image(a.archive, board), MotionPathCharge(irq['boards'][board]),
                  receiver_bounds(transport['boards'][board]))
        for scenario in (((1335, 0, 0), (1344, 39936, 64512), (1353, 34407936, 64512)) if a.real else
                         ((950, 0, 0), (958, 39936, 64512), (958, 34407936, 64512))):
            if a.real and board == 'RF2000':
                # Same three arrivals before and after the firmware change.
                t, r, old = {1335: (2481, 262111, 1594), 1344: (2681, 262116, 1681),
                             1353: (2881, 262133, 1691)}[scenario[0]]
                witness = q.replay(*inputs, t, r, 1/32, False, True, *scenario)
                print('FIXED', board, scenario, t, r, witness['response'], witness['ids'], flush=True)
                if a.reference:
                    assert witness['response'] == old and witness['flags'] == 8
                    assert witness['dropped'] == [(r+3*q.PERIOD-q.DETECT_TO_RXC, 2)]
                    assert witness['ids'] == [0, 1, 3] and witness['ring'] == 2 and not witness['fifo2']
                else:
                    q.check(witness, False)
            with multiprocessing.get_context('fork').Pool(a.jobs) as pool:
                rows = pool.map(search, phases, chunksize=4)
            assert len(rows) == len(phases)
            gap, first, opportunity, phase = max(r[:4] for r in rows)
            prior_gap, prior_first, prior_opportunity, prior_phase = max(
                (*r[4:], r[3]) for r in rows)
            assert prior_gap == prior_opportunity-prior_first
            print('PRIOR', board, scenario, 'phase', prior_phase, 'first', prior_first,
                  'firstResponse', prior_gap+33, 'computed from available dispatches', flush=True)
            count = sum(x+33 >= 1280 for x, *_ in rows)
            # Replay before asserting, so a failed FIFO limit retains evidence.
            result = q.replay(*inputs, phase, first, 1/32, False, True, *scenario)
            print('LAST', board, scenario, 'phase', phase, 'first', first,
                  'firstResponse', result['response'], 'burstMax', result['maximum'],
                  'dropped', result['dropped'], 'phasesAtOrOver1280', count, flush=True)
            assert result['response'] == gap+33 == opportunity-first+33, result
            if a.reference:
                if scenario[0] in (950, 1335):
                    assert count and result['dropped'] and result['flags'] == 8
            else:
                q.check(result, False)
                assert not count and prior_gap+33 < 1280


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
