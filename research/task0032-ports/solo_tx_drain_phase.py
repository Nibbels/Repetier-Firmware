"""Timer0 entry conditions for the stationary last planar G1.

Imported by solo_tx_drain. No pending compare, stale retained match,
earlier rearm or new timer write before the first A. Same steady clock
as the compiled Solo checks. Times are relative to nested TX selection.
"""
from collections import Counter
from hashlib import sha256
import runpy


def clock(observer):
    """Match every prescaler phase, counter and 8-bit OCR distance to
    the normal-timer observer. A coincident comparison takes one tick.
    """
    src = observer/"tools/task0032/avr_peripherals.py"
    assert sha256(src.read_bytes()).hexdigest() == "1517ac5a80ead6ae2aa8b2d3914784be8394469b8e46e9d6af134f06e6453636"
    timer = runpy.run_path(str(src))["NormalTimer"]
    seen = set()
    for counter in range(256):
        for phase in range(64):
            model = timer(8, 64, phase, counter)
            overflow = model.next_flag(1)
            seen.add(overflow)
            edge = 1+(overflow-1) % 64
            assert edge == 64-phase
            for delta in range(256):
                model.ocr[0] = (counter+delta) % 256
                assert model.next_flag(2) == edge+delta*64
    assert seen == set(range(1, 16385))
    print("TX_DRAIN_CLOCK", len(seen)*256, flush=True)


def qualify(region, tx, residual):
    """Partition phases by the smallest sufficient first-A delay.
    Check failures one clock earlier and convert that delay to OCR ticks.
    """
    size = region.bit_count()
    assert size in (10196, 10380) and tx in (74, 84)
    marker = tx == 84
    short = (0x2ca4e, 0xe438)
    early = (0x28454, 0xe436)
    late = (0x28454, 0xe438)
    otherwise = {(0x2ca4e, 0xf08c), (0x2ca4e, 0x2b4f8)}
    expected = {short, early, late} | (otherwise if marker else set())
    assert residual(1) == dict.fromkeys(expected, region)
    # The nine other pairs (eleven at TX <=74) need no COMPA delay.
    delay = {short: tx+6, early: tx+279, late: tx+1000}
    if marker:
        delay.update(dict.fromkeys(otherwise, tx+6))
    for pair, first in delay.items():
        assert residual(first-1)[pair] == region
        remaining = residual(first).get(pair, 0)
        if pair == late and size == 10380:
            assert remaining.bit_count() == (80 if marker else 40)
            assert residual(first+40)[pair] == remaining and pair not in residual(first+41)
        else:
            assert not remaining
        # A previous uninterrupted autonomous selection at -age
        # guarantees the threshold if age <= 2470 - requested delay.
        counts = Counter()
        for o in range(1, 16385):
            bit = 1 << (o-1)
            if not bit & region:
                continue
            required = first + (41 if remaining & bit else 0)
            edge = (o-1) % 64 + 1
            delta = (required-edge+63)//64
            assert edge+(delta-1)*64 < required <= edge+delta*64
            counts[delta] += 1
        limit = 18 if pair == late and remaining else 17 if pair == late else 6 if pair == early else 2
        assert max(counts) == limit and sum(counts.values()) == size
        if pair == late:
            assert counts[18] == remaining.bit_count()
            assert counts[16] == (815 if marker else (2445 if size == 10380 else 2405))
        print("TX_DRAIN_STATE", size, tx, *map(hex, pair), first, remaining.bit_count(),
              dict(sorted(counts.items())), "releaseProof=False", flush=True)
