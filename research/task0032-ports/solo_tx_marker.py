"""X44 #2995, establish the 74-clock TX class from marker history.

Pass the same two arguments as solo_tx_phase. Does not grant RX credit.
"""
from pathlib import Path
import sys

import solo_tx_prices as prices

phase = prices.phase


def verify(ins, target):
    def op(pc):
        return ins[pc][1], ins[pc][2].split(";")[0].strip().lower()

    def branch(pc, opcode, dst):
        assert ins[pc][1] == opcode and target(ins[pc][2]) == dst

    def sequence(pc, expected):
        for item in expected:
            assert op(pc) == item, (hex(pc), op(pc), item)
            pc += 4 if item[0] in ("sts", "lds", "call") else 2
        return pc

    def writes(addr):
        return {p for p in ins if ins[p][1] == "sts" and op(p)[1].split(",")[0] == addr}

    assert writes("0x0629") == {0x1069e, 0x29f5e, 0x29f90, 0x2a100}
    assert writes("0x0628") == {0x10698}
    assert op(0x2a100) == ("sts", "0x0629, r1")
    assert sequence(0x29f84, [("lds", "r25, 0x0629"), ("andi", "r24, 0x1c"),
                              ("or", "r24, r25")]) == 0x29f8c
    branch(0x29f8c, "breq", 0x29fac)
    assert op(0x29f8e) == ("cpse", "r25, r24")
    assert op(0x29f90) == ("sts", "0x0629, r24")
    assert sequence(0x29fbc, [("lds", "r24, 0x0629"), ("ori", "r24, 0x01")]) == 0x29fc2
    branch(0x29fc2, "rjmp", 0x29f90)
    for state in range(256):
        assert (state | 1) & 128 == state & 128
        for status in range(256):
            assert (state | (status & 0x1c)) & 128 == state & 128

    # Foreground requires 1 <= prefix = count-4 <= count <= free.
    assert sequence(0x1065a, [("ldi", "r24, 0xfc"), ("mov", "r15, r24"),
                              ("add", "r15, r16")]) == 0x10660
    branch(0x10660, "brne", 0x10664)
    assert op(0x10664) == ("cp", "r16, r15")
    branch(0x10666, "brcc", 0x1066a)
    branch(0x1066a, "call", 0x2a04a)
    assert sequence(0x2a04a, [("lds", "r24, 0x066b"), ("lds", "r25, 0x066a"),
                              ("subi", "r24, 0x01"), ("sub", "r24, r25"),
                              ("andi", "r24, 0x3f"), ("ret", "")]) == 0x2a05a
    assert op(0x1066e) == ("cp", "r24, r16")
    branch(0x10670, "brcc", 0x10674)
    for pc in (0x10662, 0x10668, 0x10672):
        branch(pc, "rjmp", 0x104fc)
    assert sequence(0x10674, [("in", "r25, 0x3f"), ("cli", ""),
                              ("lds", "r24, 0x0629"), ("cpse", "r24, r1")]) == 0x1067e
    branch(0x1067e, "rjmp", 0x106d4)
    assert sequence(0x10690, [("lds", "r24, 0x066a"), ("add", "r24, r15"),
                              ("andi", "r24, 0x3f"), ("sts", "0x0628, r24"),
                              ("ldi", "r24, 0x80"), ("sts", "0x0629, r24"),
                              ("out", "0x3f, r25")]) == 0x106a4
    assert sequence(0x29f3c, [("sts", "0x00c6, r25"), ("subi", "r24, 0xff"),
                              ("andi", "r24, 0x3f"), ("sts", "0x066b, r24"),
                              ("lds", "r25, 0x0629"), ("sbrs", "r25, 7")]) == 0x29f4e
    branch(0x29f4e, "rjmp", 0x29f1c)
    assert op(0x29f50) == ("lds", "r25, 0x0628") and op(0x29f54) == ("cpse", "r24, r25")
    branch(0x29f56, "rjmp", 0x29f1c)
    assert sequence(0x29f58, [("lds", "r24, 0x0629"), ("andi", "r24, 0x7f"),
                              ("sts", "0x0629, r24")]) == 0x29f62

    # From the sampled tail, only a consumer can advance before publication.
    # Any intervening retirements simply shorten the old prefix.
    cases = 0
    for head in range(64):
        for tail in range(64):
            free, queued = (tail-head-1) & 63, (head-tail) & 63
            assert free+queued == 63
            for count in range(free+1):
                prefix = (count-4) & 255
                if not prefix or prefix > count:
                    continue
                marker = (head+prefix) & 63
                hits = [n for n in range(1, queued+count+1) if (tail+n) & 63 == marker]
                assert hits == [queued+count-4] and hits[0] > queued
                cases += 1
    assert cases == 64*59*60//2
    print("TX_MARKER", cases, "RX", 256*256, "releaseProof=False", flush=True)


def run(root, archive):
    def collect(g, start, ins, irq, *args):
        verify(ins, irq["target"])
    prices.linked(archive)
    phase.run(root, archive, follow=collect)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
