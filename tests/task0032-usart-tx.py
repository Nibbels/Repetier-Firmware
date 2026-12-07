#!/usr/bin/env python3
"""Independent prescribed TX histories; no firmware or IRQ service emulator."""
from pathlib import Path
from types import SimpleNamespace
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


def linked_rx_status_endpoints():
    from nested_e_linked import NestedE

    # ADDR values model a relocated RX handler and lossFlags_ in SRAM.
    pc = 0x3018
    code = {
        pc: (4, 'lds', ('r24', '0x00C0')),
        pc+4: (4, 'lds', ('r18', '0x00C6')),
        pc+8: (4, 'lds', ('r25', '0x0400')),
        pc+12: (2, 'andi', ('r24', '0x1C')),
    }
    image = SimpleNamespace(code=code, symbols={'__vector_25': pc-0x18}, addr=lambda name: 0x400)
    for cycle, sampled in ((63, 0), (64, 0x20)):
        tx = UsartTx()
        tx.write(1, 7)
        rx = UsartRx([(5, 62, 0xab)])
        rx.advance(62)
        owner = SimpleNamespace(c=SimpleNamespace(img=image, flag=lambda bit: 0),
                                rx=rx, tx=tx, rx_active={}, active=None, tx_active=None,
                                peripheral_active=None, instruction_pc=pc, rx_status_ties=[])
        assert NestedE.rx_tx_flags(owner, cycle) == sampled
        assert tx.last_cycle == cycle and owner.rx_status_ties[0]['txEventCycle'] == 64
        assert rx.begin_read(65, 66) == 0xab
        rx.advance(66)
        tx.advance(704)
        assert tx.report()['wireBytes'] == [7] and rx.report()['udrReads'] == 1

    # TX load at 64 coincides with RX start or completion. Exercise both
    # status endpoints, FIFO occupancy one/two, and DOR from a full
    # FIFO plus held shift byte. Preserve every actual RX loss event.
    from copy import deepcopy
    for cycle in (63, 64):
        for peripheral_first in (True, False):
            for frames, lost in (
                    ([(4, 61, 0xab), (64, 680, 0xcd)], []),
                    ([(4, 15, 0xab), (20, 64, 0xcd)], []),
                    ([(4, 15, 0xab), (20, 30, 0xbc), (40, 64, 0xcd)], []),
                    ([(4, 15, 0xab), (20, 30, 0xbc),
                      (40, 60, 0xcd), (64, 680, 0xde)], [2])):
                tx = UsartTx()
                tx.write(1, 7)
                owner.tx = tx
                owner.rx = rx = UsartRx(frames, peripheral_first=peripheral_first)
                rx.advance(62)
                # The head-associated FE/UPE witness is not a TX bit.
                rx.fifo[0]['status'] = 0x14
                snapshot = deepcopy(rx.__dict__)
                flags = NestedE.rx_tx_flags(owner, cycle)
                assert flags == (0 if cycle == 63 else 0x20)
                assert rx.__dict__ == snapshot, 'status proof advanced live receiver'
                status = rx.status(cycle, tx_status=flags)
                assert status & 0x1c == 0x14
                assert rx.begin_read(65, 66) == 0xab
                rx.advance(66)
                rx.advance(700)
                while rx.pending:
                    at = rx.last_cycle + 1
                    rx.status(at)
                    rx.begin_read(at + 1, at + 2)
                    rx.advance(at + 2)
                report = rx.report()
                assert report['lostByteIds'] == lost
                assert report['udrReads'] == len(frames) - len(lost)
                assert report['byteReads'][0]['status'] == 0x14
                if lost:
                    assert report['byteReads'][-1]['status'] & 8

    # Refuse unknown RX head and an outstanding UDR release.
    tx = UsartTx()
    tx.write(1, 7)
    owner.tx = tx
    owner.rx = UsartRx([(64, 680, 0xcd)])
    rejects('RX status head not pinned', lambda: NestedE.rx_tx_flags(owner, 63))
    owner.rx = UsartRx([(5, 62, 0xab)])
    owner.rx.advance(62)
    owner.rx.begin_read(62, 63)
    rejects('RX status head not pinned', lambda: NestedE.rx_tx_flags(owner, 63))

    owner.rx = UsartRx([(5, 62, 0xab)])
    owner.rx.advance(62)
    code[pc+12] = (2, 'andi', ('r24', '0x3C'))  # consumes UDRE
    rejects('RX status mask changed', lambda: NestedE.rx_tx_flags(owner, 63))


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
                 strict_boundaries, empty_completion_store_orders, linked_rx_status_endpoints, partition_and_phase, receive_independence):
        test()
        print(test.__name__, 'PASS', flush=True)
