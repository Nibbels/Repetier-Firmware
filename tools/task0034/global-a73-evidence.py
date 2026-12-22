"""Bind A73 results to the four official linked images and their review addresses."""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

BOARDS = ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def landmark(body, pattern):
    matches = re.findall(pattern, body, re.MULTILINE)
    if not matches:
        return None  # Changed or absent landmark requires manual review.
    if len(matches) != 1:
        raise ValueError(f"linked landmark needs review: {pattern} ({len(matches)} matches)")
    return matches[0]


def generate(archive, archive_hash, merge, allow_failed_replays=False):
    if digest(archive.read_bytes()) != archive_hash:
        raise ValueError("archive digest mismatch")
    boards = {}
    with zipfile.ZipFile(archive) as z:
        summary = json.loads(z.read("summary.json"))
        if summary["sha"] != merge or (summary["failures"] and not allow_failed_replays) or set(summary["targets"]) != set(BOARDS):
            raise ValueError("unexpected merge, failed suite or incomplete board set")
        for board in BOARDS:
            target = summary["targets"][board]
            def read(name):
                return z.read(board + "/" + name)
            if json.loads(read("verification.json")) != {"status":"verified","recovery":True}:
                raise ValueError(f"{board}: unverified recovery binary")
            files = {"build/Repetier.ino.elf":target["elf_sha256"], "build/firmware.map":target["map_sha256"]}
            files.update({"build/" + name: value for name,value in target["image_sha256"].items()})
            for name, value in files.items():
                if digest(read(name)) != value:
                    raise ValueError(f"{board}: digest mismatch for {name}")
            asm = read("disassembly.txt")
            files["disassembly.txt"] = digest(asm)
            listing = asm.decode()
            # Source annotations only locate candidates for manual review.
            # The returned addresses alone establish neither admission nor I.
            derive = landmark(listing, r"if \(updatederived\)\s*\n[^\n]*\n\s*Printer::updateDerivedParameter\(\);\s*\n\s*([0-9a-f]+):[^\n]*\bcall\b[^\n]*<Printer::updateDerivedParameter\(\)>")
            poll = landmark(listing, r"while \(next == tx_\.tail\) \{\s*\n\s*([0-9a-f]+):[^\n]*\blds\b[^\n]*<UsbSerial::tx_\+0x41>")
            boards[board] = {"hashes":files,"staticFree":target["sram_remaining_before_stack_bytes"],
                             "microstepDerivedCall":derive,"txTailPoll":poll}
    return {"archiveFailures":summary["failures"], "merge":merge, "archiveSha256":archive_hash, "boards":boards}


def linked_analysis(archive, report, reviewed_owners):
    import runpy
    import linked_ownership
    import linked_publication
    import linked_response
    import linked_stack
    import linked_structure
    from lease_gpio_latency import gpio_latency
    from lease_response_bound import compose, self_test
    self_test()
    directory = Path(__file__).resolve().parent
    context = runpy.run_path(str(directory / "contextual-stack-diagnostic.py"))
    irq = runpy.run_path(str(directory / "irq-mask-cfg.py"))
    startup = runpy.run_path(str(directory / "startup-stack.py"))
    switches = runpy.run_path(str(directory / "switch-table-guards.py"))
    review = runpy.run_path(str(directory / "reviewed-image-ownership.py"))
    renewal = runpy.run_path(str(directory / "renew-bound.py"))
    progress = runpy.run_path(str(directory / "progress-grant-bound.py"))
    gate = runpy.run_path(str(directory / "p0-release-gate.py"))
    foreground_masks = runpy.run_path(str(directory / "foreground-irq-masks.py"))
    foreground_masks["self_test"](irq)
    fg = context["fg"]
    with zipfile.ZipFile(archive) as z:
        board_targets = json.loads(z.read("summary.json"))["targets"]
        for board, row in report["boards"].items():
            base = board + "/"
            listing = z.read(base + "disassembly.txt").decode()
            symbols = z.read(base + "symbols.txt").decode()
            elf = z.read(base + "build/Repetier.ino.elf")
            image = startup["elf_text"](elf)
            row["crt"] = startup["verify"](board, image, listing, symbols, fg)
            instructions, tables, labels = fg.decode_linked(listing, board, image)
            row["leaseGpio"] = gpio_latency(board, instructions, labels, fg.target, require_priority_fallback=True)
            validated = switches["prove_tables"](instructions, tables, labels, fg.target)
            row["verifiedSwitchTables"] = len(validated["tables"])
            table_ranges = []
            for site, targets in sorted(tables.items()):
                start = site + instructions[site][0]
                table_ranges.append([start, start + 2 * len(targets)])
            row["verifiedSwitchTableRanges"] = table_ranges
            row["foreground"] = context["inventory"](z, board, False, reviewed_owners)
            fingerprint = context["owner_fingerprint"](z, base)
            row["sourceOwnershipFingerprint"] = fingerprint
            if fingerprint in context["REVIEWED_SOURCE_SHA256"]:
                row["reviewedForeground"] = (row["foreground"] if reviewed_owners else
                                             context["diagnostic"](fg.inventory(z, board, True, split_lcd_row_tail=True), False, True))
            else:
                row["reviewedForeground"] = None  # Requires new source review; never silently prune.
            row["interrupts"] = irq["inventory"](z, board, True)
            linked = linked_structure.matches(board, row, board_targets[board], elf)
            row["foregroundMask"] = foreground_masks["inventory"](z, board, fg, irq, price_eeprom=linked)
            row["conditionalLeaseResponse"] = compose(row)
            row["reviewedImageOwnership"] = review["verify"](board, row, image, symbols)
            row["renewBound"] = renewal["audit"](listing)
            # Recompute structural progress/positive-publication timing even
            # when the semantic image ownership review is stale. An exact
            # ownership match remains mandatory for the release-grade field.
            try:
                diagnostic = progress["verify"](instructions, labels, fg.target, irq["cost"], row["foregroundMask"])
            except (AssertionError, KeyError, ValueError) as error:
                if row["reviewedImageOwnership"]["reviewedImageMatched"]:
                    raise
                row["progressGrantDiagnostic"] = {"verified": False, "error": repr(error)}
            else:
                row["progressGrantDiagnostic"] = {"verified": True, **diagnostic}
                if row["reviewedImageOwnership"]["reviewedImageMatched"]:
                    row["progressGrantBound"] = diagnostic
            timer = row["interrupts"][17]
            envelope = timer["stackBytesIncludingPc"] + max(
                item["stackBytesIncludingPc"] for v,item in row["interrupts"].items() if v != 17)
            row["conditionalInterruptBytes"] = envelope
            row["conditionalFreeBytes"] = row["staticFree"] - envelope - row["foreground"]["diagnosticBytes"]
            row["reviewedConditionalFreeBytes"] = (None if row["reviewedForeground"] is None else
                row["staticFree"] - envelope - row["reviewedForeground"]["diagnosticBytes"])
            if linked:
                row["conservativeStack"] = linked_stack.verify(
                    z, board, row, elf, symbols, instructions, labels, fg)
                row["checkedLeaseResponse"] = linked_response.verify(
                    board, row, image, symbols, instructions, tables, fg.target)
                if not reviewed_owners:
                    entries = linked_response.transfer_entries(instructions, tables, fg.target)
                    row["reviewedImageOwnership"] = linked_ownership.verify(
                        z, board, row, image, symbols, instructions, labels, entries)
                    assert linked_ownership.accepted(board, row, row["interrupts"])
                    row["progressGrantBound"] = linked_publication.verify(
                        board, row, image, symbols, instructions, entries)
    report["reviewedOwners"] = reviewed_owners
    with zipfile.ZipFile(archive) as z:
        report["p0SoftwareGate"] = gate["qualify"](z,report)
        report["p0SoftwareGate"]["negativeMutationCases"] = gate["self_test"](z,report)
    report["releaseProof"] = report["p0SoftwareGate"]["releaseProof"]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("archive_sha256")
    p.add_argument("tested_merge")
    p.add_argument("--allow-failed-replays", action="store_true", help="identify verified images for diagnosis and retain every archive failure")
    p.add_argument("--linked", action="store_true", help="run startup, switch, foreground and ISR analyses")
    p.add_argument("--require-p0-proof", action="store_true", help="require the exact reviewed Task0034 P0 gate (not a general firmware release)")
    p.add_argument("--reviewed-owners", action="store_true", help="apply source-pinned foreground ownership exclusions")
    args = p.parse_args()
    if args.reviewed_owners and not args.linked:
        p.error("--reviewed-owners requires --linked")
    report = generate(args.archive, args.archive_sha256, args.tested_merge, args.allow_failed_replays)
    if args.linked:
        linked_analysis(args.archive, report, args.reviewed_owners)
    print(json.dumps(report, indent=2))
    if args.require_p0_proof and not report.get("releaseProof",False):
        raise SystemExit(1)
