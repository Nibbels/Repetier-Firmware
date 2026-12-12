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


def grouped(cells, keys=6, width=8):
    """Match the model's 4-byte alignment. Not the linked AVR ABI."""
    assert cells % width == 0
    store = cells * 24 + keys * 20 + cells + keys + 2
    store = (store + 3) & ~3
    model = store + 16 + (cells // width) * 8 + 3 * 4 + 3
    return ((model + 3) & ~3) + 65 + 40 + CONTROL


def flash_comparison(reference, cleanup, sense):
    """Three separate builds. Never add link-time optimization deltas."""
    def read(path, sha):
        with ZipFile(path) as archive:
            report = json.loads(archive.read("summary.json"))
        assert report["sha"] == sha and not report["failures"]
        assert set(report["targets"]) == set(ROWS)
        return report["targets"]

    base = read(reference, REFERENCE)
    cu = read(cleanup, "05773c4dfff7ae2aa51d8941bf1f4a47482df3f1")
    so = read(sense, "36e26a9033aac5ed37cad4b90eaf0f0d9cd26fb0")
    print("Flash gap before bootloader, reference / CU070 / separate Task0043")
    for board in ROWS:
        gaps = [253952 - t[board]["flash_bytes"] for t in (base, cu, so)]
        assert cu[board]["global_sram_bytes"] == base[board]["global_sram_bytes"]
        print(board, *gaps, "CU070 saving", gaps[1]-gaps[0])


def inspect():
    assert SLOT == 65 and QUEUE == 1565
    assert all(sum(row) == SRAM for row in ROWS.values())
    assert compact(25) <= QUEUE < compact(26)
    # An additional gain cache would already break the 25-slot envelope.
    assert compact(25) + 4*25 > QUEUE
    assert grouped(48) == 1518 and grouped(48) <= QUEUE < grouped(48, width=4)
    latch = 5
    assert grouped(48) + latch == 1523 < QUEUE
    print("Grouped 48-cell model, 6 profiles", grouped(48), "B, delta", grouped(48)-QUEUE)
    print("With separate exit latch", grouped(48)+latch, "B, delta", grouped(48)+latch-QUEUE)
    print("Old fixed-width projections below")
    print("N    current delta   compact delta   B/slot allowed with fixed overhead")
    for n in (24, 25, 26, 28, 32, 36, 40, 48, 52):
        print(f"{n:2d} {SLOT*(n-24):+15d} {compact(n)-QUEUE:+15d} {(QUEUE-FIXED)//n:12d}")
    print("Static deltas only. No stack, heap or timing clearance.")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", help="Local ZIP from the exact reference run")
    parser.add_argument("--comparison", nargs=2, metavar=("CU070", "SENSE"),
                        help="Also compare the separate cleanup and SenseOffset ZIPs")
    args = parser.parse_args()
    if args.comparison and not args.archive:
        parser.error("--comparison requires --archive")
    if args.comparison:
        flash_comparison(args.archive, *args.comparison)
    if args.archive:
        verify_archive(args.archive)
    inspect()
