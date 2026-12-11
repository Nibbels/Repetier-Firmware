"""Task0044 historical SRAM arithmetic. Never approves a firmware layout."""
import argparse
import json
from zipfile import ZipFile

REFERENCE = "7b8ddb5144220c13cfeeff3155acb191a4aacbfc"
# Linked static, diagnostic foreground, conditional interrupt, conditional free.
ROWS = {
    "RF1000": (4382, 1642, 136, 2032),
    "RF2000": (4523, 1731, 137, 1801),
    "RF2000v2": (4543, 1731, 137, 1781),
    "RF2000-X44": (4391, 1726, 137, 1938),
}
SRAM = 8192
SLOT = 4 + 16 + 4 + 28 + 8 + 4 + 1
CONTROL = 2 + 3
QUEUE = 24 * SLOT + CONTROL


def verify_archive(path):
    """Optional offline comparison against the archived summary and linked analysis."""
    with ZipFile(path) as archive:
        summary = json.loads(archive.read("summary.json"))
        linked = json.loads(archive.read("a73-linked.json"))
    assert summary["sha"] == REFERENCE and not summary["failures"]
    assert not linked["reviewedOwners"] and not linked["releaseProof"]
    assert set(summary["targets"]) == set(linked["boards"]) == set(ROWS)
    for name, row in ROWS.items():
        t = summary["targets"][name]
        a = linked["boards"][name]
        assert a["hashes"]["build/Repetier.ino.elf"] == t["elf_sha256"]
        assert a["reviewedConditionalFreeBytes"] is None
        assert t["global_sram_bytes"] == sum(t["sections"][k] for k in (".data", ".bss", ".noinit"))
        assert a["staticFree"] == t["sram_remaining_before_stack_bytes"] == SRAM - row[0]
        assert (t["global_sram_bytes"], a["foreground"]["diagnosticBytes"],
                a["conditionalInterruptBytes"], a["conditionalFreeBytes"]) == row
        assert [x["bytes"] for x in t["largest_sram_symbols"]
                if x["name"] == "PrintLine::queue"] == [QUEUE]
    print("PASS archived ELF hashes, queue and conditional estimates on four boards")


# Projection only. Keep the 4 bytes of vStart+vEnd for the shared entry,
# add a u16 junction cap and another u32 draft. Store the two latest raw
# vectors with reciprocals separately. No persistent per-move gain cache.
COMPACT_SLOT = SLOT - 28 + 16 + 2 + 4
FIXED = CONTROL + 2 * 20 + 8  # hypothetical bookkeeping allowance


def compact(n):
    return FIXED + n * COMPACT_SLOT


def inspect():
    assert SLOT == 65 and QUEUE == 1565
    assert all(sum(row) == SRAM for row in ROWS.values())
    assert compact(25) <= QUEUE < compact(26)
    # An additional gain cache would already break the 25-slot envelope.
    assert compact(25) + 4*25 > QUEUE
    print("N    current delta   compact delta   B/slot allowed with fixed overhead")
    for n in (24, 25, 26, 28, 32, 36, 40, 48, 52):
        print(f"{n:2d} {SLOT*(n-24):+15d} {compact(n)-QUEUE:+15d} {(QUEUE-FIXED)//n:12d}")
    print("Static deltas only. No stack, heap or timing clearance.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", help="Local ZIP from the exact reference run")
    args = parser.parse_args()
    if args.archive:
        verify_archive(args.archive)
    inspect()
