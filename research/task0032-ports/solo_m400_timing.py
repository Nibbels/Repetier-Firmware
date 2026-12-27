"""Recompute the linked Solo timing checks for the standard M400 build.

Run with Python 3.11+, NetworkX 3.4.2 and assertions. Arguments in order
are the clean 1b16d032 checkout, the 0e71ea8a observer checkout and the
official Arduino #2995 archive. No rewrites of program bytes or graphs.
"""
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import joint_timer
import solo_early
import solo_nested_tx
import solo_pair
import solo_returns
import solo_short
from solo_compare import BOARD

COMMIT = "1b16d0320fe91624862b47eaf07987b5c74c0f00"
ARCHIVE = "c439f282cf8f7e8fe5c877e8691affd7e42268896bce2f65d9e1f152efee4b61"
ELF = "f23bc4cd807bdd71ec176ef26a41aae71dc4a449c4dba89d358bc26c28a57f7b"
HEX = "20daeb0b74b0e431ee7d3003e095a37a9f29a55b68ad650d572967f8d2d4d16d"
# Relocation of the three adjacent vectors 21, 22, 17 and their nearby
# callees. Vector 23, the foreground cuts and the TX return PCs moved
# independently. Each instruction at a pinned site is checked again.
SHIFT = 0x5244
OVERFLOW = 0xa69e
POINTS = (0x2ccf6, 0x2cac0)
SHORT = solo_short.Layout(105866, 0x27838, 0x274b8, 0x27466, 0x3262c, 0x1f46a)


def linked(archive, z, tools):
    """Independently replay the two local CI walks used by rx_chain."""
    compare = runpy.run_path(str(tools/"task0032/current-compare-tail-linked.py"))
    transport = runpy.run_path(str(tools/"task0032/current-transport-linked.py"))
    image = compare["avr"].Image(archive, BOARD)
    tails = compare["analyze"](image)
    raw = z.read(BOARD+"/disassembly.txt")
    prior = transport["prior"]
    rx, tx = [prior["path_set"](raw.decode(), v) for v in (25, 26)]
    assert json.loads(json.dumps(tails)) == json.loads(z.read("task0032/compare-tail.json"))["boards"][BOARD]
    logged = json.loads(z.read("task0032/linked-transport.json"))["boards"][BOARD]
    assert sha256(raw).hexdigest() == logged["disassembly_sha256"]
    assert prior["summarize"](rx) == logged["rx"] and prior["summarize"](tx) == logged["udre"]
    assert len(rx) == len(tx) == 4 and tails["max_cycles"] == 115
    assert all(r["read_complete"] == [33] for r in rx)
    assert max(r["cycles"] for r in rx) == logged["rx_max_cycles"] == 82
    assert max(t["cycles"] for t in tx) == logged["udre_max_cycles"] == 84
    print("TAIL_UART", BOARD, "tail", 115, "RX", 82, "TX", 84, "releaseProof=False")


def run(root, observer, archive):
    joint_timer.verify(root, observer, archive, ARCHIVE, sha=COMMIT,
                       elf=ELF, hex_sha=HEX, shift=SHIFT,
                       price=partial(solo_short.priced, layout=SHORT))
    with ZipFile(archive) as z:
        solo_short.prefixes()
        with patch.multiple(solo_early, COMMIT=COMMIT, CI_SHA=ARCHIVE, ELF=ELF):
            solo_early.run(archive)
        tools = root / "tools"
        linked(archive, z, tools)
        q = json.loads(z.read("task0032/irq-cpu.json"))["boards"][BOARD]
        visited = []

        def check(graph, ins, irq, points):
            solo_returns.check(graph, ins, irq, points)
            visited.append(len(graph))

        with patch.object(solo_nested_tx, "POINTS", POINTS):
            extra = solo_pair.classes(z, tools, observer / "tools", q, shift=SHIFT,
                                      overflow=OVERFLOW, returns=check)
        solo_pair.summary(extra)

        assert visited == [38254]
    print("M400_TIMING", BOARD, COMMIT, ELF, "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
