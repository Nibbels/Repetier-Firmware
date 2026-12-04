#!/usr/bin/env python3
"""Independent prescribed TX histories; no firmware or IRQ service emulator."""
from pathlib import Path
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools/task0032'))
from usart_tx import UsartTx, replay_store_orders
from usart_rx import UsartRx


def rejects(message, action):
    try:
        action()
    except AssertionError as error:
        assert message in str(error), (message, str(error))
    else:
        raise AssertionError(('unsupported case accepted', message))


def two_slots_and_wire_completion():
    m = UsartTx()
    assert m.flags(0) == 0x20
    m.write(10, 0x12)
    assert m.flags(11) == 0 and not m.udre
    rejects('buffer full', lambda: m.write(12, 0x34))
    m.advance(64)
    assert m.udre and m.unfinished and not m.txc
    m.write(65, 0x34)
    assert m.flags(66) == 0
    # Hardware progresses without a single interrupt-service operation.
    m.advance(704)
    assert m.udre and m.unfinished and not m.txc
    assert [(r['value'], r['start'], r['complete']) for r in m.completed] == [(0x12, 64, 704)]
    assert m.flags(705) == 0x20  # ring/buffer empty is not frame completion
    m.advance(1344)
    assert not m.unfinished and m.txc
    assert m.flags(1345) == 0x60
    report = m.report()
    assert report['wireBytes'] == [0x12, 0x34]
    assert report['completedFrames'][1] == dict(id=1, value=0x34, accepted=65, start=704, complete=1344)


def sticky_txc_and_level_udre():
    m = UsartTx()
    m.write(1, 7)
    m.advance(705)
    assert m.flags(706) == m.flags(707) == 0x60
    # Merely observing/admitting a level-sensitive UDRE interrupt does
    # not acknowledge its flag; only its actual UDR write removes it.
    m.write(708, 8)
    assert m.flags(709) == 0x40
    m.clear_txc(710)
    assert m.flags(711) == 0
    m.advance(1409)
    assert m.flags(1410) == 0x60
    m.clear_txc(1411)
    assert m.flags(1412) == 0x20
    assert m.report()['wireBytes'] == [7, 8]


def strict_boundaries():
    for action in ('status', 'store', 'clear'):
        m = UsartTx()
        m.write(1, 1)
        at = 64
        fn = (lambda: m.flags(at)) if action == 'status' else (
            (lambda: m.write(at, 2)) if action == 'store' else lambda: m.clear_txc(at))
        rejects('overlaps MMIO', fn)
    m = UsartTx()
    m.write(1, 1)
    rejects('overlaps MMIO', lambda: m.flags(63, 64))
    # Detect ties even if the outer instruction-boundary owner already
    # advanced hardware to the event before the MMIO access is observed.
    m.advance(704)
    rejects('overlaps MMIO', lambda: m.write(704, 2))
    m.write(705, 2)


def empty_completion_store_orders():
    for prior in (False, True):
        for already_advanced in (False, True):
            def run(tx):
                tx.txc = prior
                tx.write(1, 7)
                if already_advanced:
                    tx.advance(704)
                tx.write(704, 8)
                flags = tx.flags(705)
                tx.advance(1409)
                return tx.report(), flags

            after, before = replay_store_orders(run)
            for (row, flags), order, start, expected_flags in (
                    (after, 'complete-before-store', 768, 0x40),
                    (before, 'store-before-complete', 704, 0x20 | (0x40 if prior else 0))):
                assert row['emptyCompletionStore'] == dict(cycle=704, value=8, order=order,
                                                         completedFrameId=0, priorTxc=prior)
                assert row['wireBytes'] == [7, 8] and row['finalTxc'] and flags == expected_flags
                assert row['completedFrames'][1] == dict(id=1, value=8, accepted=704,
                                                        start=start, complete=start+640)

    def repeated(tx):
        tx.write(1, 7)
        tx.write(704, 8)
        tx.advance(800)
        tx.write(tx.next_event, 9)
        return tx.report()
    rejects('overlaps MMIO', lambda: replay_store_orders(repeated))
    for action in ('status', 'clear', 'store-at-reload', 'store-with-full-buffer'):
        def unsupported(tx):
            tx.write(1, 7)
            if action == 'status':
                tx.flags(704)
            elif action == 'clear':
                tx.clear_txc(704)
            elif action == 'store-at-reload':
                tx.write(64, 8)
            else:
                tx.write(100, 8)
                tx.write(704, 9)
        rejects('overlaps MMIO', lambda: replay_store_orders(unsupported))


def partition_and_phase():
    for phase in range(64):
        one = UsartTx(bit_phase=phase, initial_txc=True)
        split = UsartTx(bit_phase=phase, initial_txc=True)
        for m in (one, split):
            m.write(100, 0x56)
        # Identical prescribed access history; only advance subdivision differs.
        one.advance(300)
        for at in range(100, 301):
            split.advance(at)
        for m in (one, split):
            m.write(301, 0x78)
        one.advance(2000)
        for at in range(301, 2001):
            split.advance(at)
        assert one.report() == split.report()
        start = 100 + (phase - 100) % 64
        if start == 100:
            start += 64
        assert [r['start'] for r in one.started] == [start, start + 640]
        assert one.completed[-1]['complete'] == start + 1280


def receive_independence():
    rx = UsartRx([(0, 616, 0xa5)])
    tx = UsartTx()
    tx.write(10, 0x11)
    tx.write(65, 0x22)
    # The shared UDR address reads RX and writes a completely separate TX latch.
    assert rx.status(617, tx_status=tx.flags(617, 618)) == 0x80
    assert rx.begin_read(619, 620) == 0xa5
    rx.advance(620)
    tx.advance(1345)
    assert rx.report()['udrReads'] == 1
    assert tx.report()['wireBytes'] == [0x11, 0x22]
    assert not rx.pending and tx.flags(1346) == 0x60


if __name__ == '__main__':
    for test in (two_slots_and_wire_completion, sticky_txc_and_level_udre,
                 strict_boundaries, empty_completion_store_orders, partition_and_phase, receive_independence):
        test()
        print(test.__name__, 'PASS', flush=True)
