"""Exact-image P0 software integration gate; not physical safety certification.

The historical review is bound by reviewed-image-ownership.py. The new
Task0032 review requires its own linked_ownership and linked_publication
checks. A new image requires a new review. The
arithmetic and linked checks below are independently recomputed by A73.
No optional lifetime pruning or motion throughput assumption is used.
"""
import hashlib
import json
import re
import shlex
import struct
from lease_response_bound import compose
import linked_structure
import linked_stack
import linked_response
import linked_ownership
import linked_publication

# Flash, static SRAM, foreground stack, nested IRQ, response clocks.
REVIEWED_LIMITS = {
    "RF1000": (242490, 5973, 1599, 104, 22509),
    "RF2000": (243292, 5941, 1559, 104, 23329),
    "RF2000v2": (243292, 6059, 1559, 104, 23329),
    "RF2000-X44": (237726, 5952, 1555, 104, 22740),
}
# Exact test merges with reviewed positive P0 results. The historical
# inventory cannot authorize any other image, including a later push.
HISTORICAL_MERGES = (
    "69fe79d7fe2a34242281a9f8d64bd1a331e0a6c1",  # #1323
    "ad56ada4251411d0af5eeadd418c93470cf05605",  # #1327
)
HISTORICAL_LOGS = "ab511fb5f19496b76e9063164e6fd3935364c00eaf1c68ba86985de9085ac917"
# Reproduce the exact previous gates without allowing a newer candidate
# to drop the recovery scan regression or its invocation.
PRE_SCAN_MERGES = (
    "1b16d0320fe91624862b47eaf07987b5c74c0f00",  # #2995
    "7af9fd81da621cba46dacd7ffc976d1c8c4eca83",  # #2996
    "22defc3618ba3445c4eafe324529fe8e9aa73f17",  # #2997
)
PRE_SCAN_LOGS = "519c22f5a4361aa7b5cc1e73040f71ee3797ecef62ee9cff459df0a2c483eb99"
HOST_LOG_INVENTORY = "d35ef6bfe997d00c218f37fb3ed5deb3f1ef60cd26276d58b31912904f1796c4"
BOOTLOADER_HEX = "081bd53f385df747b03bdafe7e154c1f72589f490be8138f3c4cc5517c93253b"
VECTORS = {17, 21, 22, 23, 25, 26, 32}


def elf_sections(data):
    h = struct.unpack_from("<16sHHIIIIIHHHHHH", data)
    assert h[0][:6] == b"\x7fELF\x01\x01" and h[2] == 83 and h[11] == 40
    sections = [struct.unpack_from("<10I", data, h[6]+i*h[11])
                for i in range(h[12])]
    names = sections[h[13]]
    names = data[names[4]:names[4]+names[5]]
    return {names[s[0]:].split(b"\0",1)[0].decode(): (s[3],s[5])
            for s in sections}


def board_checks(board, row, target, elf, recovery):
    sections = elf_sections(elf)
    linked = linked_structure.matches(board, row, target, elf)
    review = row["reviewedImageOwnership"]
    # Only the historical image/ownership review can use the original
    # three-byte CRT, two terminal contexts and IRQ layout. Unknown ELFs
    # must not fall through to those counts.
    historical = (not linked and review.get("reviewedImageMatched") is True
                  and review.get("gpioTablesMatched") is True)
    fg = row["foreground"]
    irq = {int(v):d for v,d in row["interrupts"].items()}
    mask = row["foregroundMask"]
    renewal = row["renewBound"]
    # Absence on an unreviewed exact image is an explicit failed gate,
    # not a reason to suppress every other independently computed check.
    progress = row.get("progressGrantBound")
    flash, static, foreground, nested, response = REVIEWED_LIMITS[board]
    # Keep the original response as an additional ceiling. Neither the
    # new stack nor response walk substitutes for publication/ownership.
    if linked:
        flash, static, foreground, _, nested, _ = linked_stack.limits(board, row)
    ram = [sections[n] for n in (".data", ".bss", ".noinit")]
    ram_end = 0x800200
    contiguous = True
    for address,size in ram:
        contiguous &= address == ram_end
        ram_end = address+size
    physical_static = sum(size for _,size in ram)
    physical_flash = sections[".text"][1]+sections[".data"][1]
    actual_nesting = irq[17]["stackBytesIncludingPc"] + max(
        d["stackBytesIncludingPc"] for v,d in irq.items() if v != 17)
    actual_response = compose(row)
    recovery_detail = target["recovery_verification"]
    wdr = recovery_detail["watchdog_audit"]
    wdr_names = [r["function"] for r in wdr["wdr_sites"]]
    ownership = (linked_ownership.accepted(board, row, irq) if linked else
                 historical and review.get("allocatorSymbolsAbsent") is True
                 and review.get("baselineGuardCallersMatched") is True
                 and review.get("additionalLifetimeExclusions") is False)
    result = {
        "exactReviewedSourceElfMmio": ownership,
        "crtAndSwitchTargets": linked_structure.startup(board, row) if linked else (
            historical and row["crt"]["preMainStackBytes"] == 3
            and not row["crt"]["interruptsEnabledBeforeMain"]
            and row["crt"]["mainReturnPcAlreadyCounted"] and row["verifiedSwitchTables"] == 16),
        "allForegroundAdmissionComponentsClosed":
            mask["unresolvedContexts"] == mask["changedReturnIContexts"] == 0
            and mask["maskedCalleesAllClosed"]
            and all(not r["unknownRestores"] and not r["unclosedMaskedCalls"]
                    and not r["maskedLocalCycles"] for r in mask["rows"])
            and mask["continuousForegroundHeaterResponseCycles"] is not None,
        "terminalOffDominance": linked_structure.terminal(board, mask, row) if linked else (
            historical and len(mask["terminalHeaterOffContexts"]) == 2
            and all(len(c["sites"]) == 2 for c in mask["terminalHeaterOffContexts"])
            and mask["terminalHeaterOffProof"]["entryToAllLowCycles"] > 0),
        "allIrqAdmissionComponentsClosed": set(irq) == VECTORS
            and irq[17]["selfMask"]["statePairs"] > 0
            and all(d["unresolvedAdmissionMaskedCycles"] == 0
                    and d["acyclicAdmissionMaskedBodyCycles"] is not None
                    and not d["maskedDelayReturnChains"] for d in irq.values())
            and all(not d["interruptOpenSites"] for v,d in irq.items() if v != 17),
        "renewalGuard": renewal == target["renewal_bound"]
            and renewal["clock_hz"] == 16000000 and renewal["guard_cycles"] == 1024
            and 0 < max(renewal["timer3_cycles"],renewal["timer5_cycles"]) < renewal["guard_cycles"],
        "progressCheckToPublication": ownership and progress is not None
            and (not linked or linked_publication.accepted(board, row))
            and progress["guardSatisfied"]
            and progress["guardCycles"] == renewal["guard_cycles"]
            and 0 < max(progress["progressCheckToGrantCycles"],
                        progress["progressCheckToWdiCycles"],
                        progress["pwmProgressToLastHighCycles"]) < renewal["guard_cycles"]
            and len(progress["pwmHighSites"]) == (3 if board in ("RF2000","RF2000v2") else 2),
        "physicalGpioCutAndComposedResponse": actual_response == row["conditionalLeaseResponse"]
            and (linked_response.accepted(board, row, irq, response) if linked else
                 historical and actual_response["fromCompareEqualityCycles"] == response)
            and all(len(d["cyclesFromFirstHandlerInstruction"]) == (3 if board in ("RF2000","RF2000v2") else 2)
                    for d in [row["leaseGpio"],*row["leaseGpio"]["priorityFallback"].values()]),
        "conservativeStackAndSram": contiguous and physical_static == static
            and physical_flash == flash and flash == target["flash_bytes"]
            and static == target["global_sram_bytes"] and ram_end <= 0x802200
            and target["sram_remaining_before_stack_bytes"] == 8192-static == row["staticFree"]
            and not fg["phaseHypothesesApplied"] and not fg["reviewedLifetimeCallers"]
            and fg["diagnosticBytes"] == foreground and actual_nesting == nested
            and row["conditionalInterruptBytes"] == nested
            and row["conditionalFreeBytes"] == 8192-static-foreground-nested > 0
            and (linked_structure.startup(board, row) and linked_stack.accepted(board, row, irq)
                 if linked else historical),
        "recoveryAndWatchdog": recovery == {"status":"verified","recovery":True}
            and recovery_detail["entry_byte_address"] == "0x20000"
            and int(recovery_detail["last_application_byte"],16) < 0x3e000
            and flash <= 0x3e000 and recovery_detail["boot_replay"]["cases"] == 36
            and recovery_detail["bootloader_hex_sha256"] == BOOTLOADER_HEX
            and wdr["direct_recovery_transfers"] == 0 and len(wdr_names) == 3
            and "heaterWatchdogEarlyInit" in wdr_names and "main" in wdr_names
            and sum(n.startswith("tryThermalWatchdogFeed(") for n in wdr_names) == 1,
        "separateThroughputEvidence": linked_structure.inventory(board, irq) if linked else (
            historical and irq[17]["ownCpuBodyCycles"] is None
            and irq[17]["unresolvedOwnCpuCycles"] == 25
            and all(d["ownCpuBodyCycles"] is not None and d["unresolvedOwnCpuCycles"] == 0
                    for v,d in irq.items() if v != 17)
            and len(irq[22]["eventCostDiagnostic"]["pathClasses"]) == 16
            and irq[26]["txEventBodyCycles"] == {"emptyRing":54,"byteDelivered":68}),
    }
    return result


def host_evidence(z):
    names = sorted(n for n in z.namelist() if n.startswith("host/") and n.endswith(".txt"))
    commands = z.read("host/commands.txt") if "host/commands.txt" in names else b""
    return names, commands


def reviewed_host_inventory(sha, merge, names, commands):
    if sha != merge or not isinstance(sha, str) or not re.fullmatch("[0-9a-f]{40}", sha):
        return False
    digest = hashlib.sha256("\n".join(names).encode()).hexdigest()
    if merge in HISTORICAL_MERGES:
        return len(names) == 87 and digest == HISTORICAL_LOGS
    expected_logs = (260, PRE_SCAN_LOGS) if merge in PRE_SCAN_MERGES else (261, HOST_LOG_INVENTORY)
    if (len(names), digest) != expected_logs:
        return False

    # 255 Python drivers (254 before #2998), two C++ compile/run pairs, compiler and command
    # logs. Match the canonical recipes independently of worker order.
    try:
        actual = [shlex.split(line) for line in commands.decode().splitlines()]
        tests, = [a[1].removesuffix("/bed-mesh.py") for a in actual
                  if len(a) == 2 and a[1].endswith("/tests/bed-mesh.py")]
        host, = [a[0].removesuffix("/z-offset.exe") for a in actual
                 if len(a) == 1 and a[0].endswith("/host/z-offset.exe")]
    except ValueError:
        return False
    if not all(p.startswith("/") and ".." not in p.split("/") for p in (tests, host)):
        return False
    fixed = {"compiler-version", "commands"}
    expected = [["c++", "--version"]]
    for stem in ("machine-inactivity", "z-offset"):
        fixed.update((stem, stem + "-compile"))
        exe = host + "/" + stem + ".exe"
        expected += [["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                      tests + "/" + stem + ".cpp", "-o", exe], [exe]]
    stems = {n.removeprefix("host/").removesuffix(".txt") for n in names}
    expected += [["/usr/bin/python3", tests + "/" + stem + ".py"] for stem in stems - fixed]
    return sorted(actual) == sorted(expected)


def qualify(z, report):
    summary = json.loads(z.read("summary.json"))
    shared = {
        "canonicalAllHostAndAvr": summary["host_requested"] is True
            and summary["avr_requested"] is True and summary["build_profile"] == "standard-recovery"
            and "compiler_experiment" not in summary and not summary["failures"]
            and not report["archiveFailures"] and summary["sha"] == report["merge"],
        "reviewedHostInventory": summary["host_requested"] is True
            and reviewed_host_inventory(summary["sha"], report["merge"], *host_evidence(z)),
        "noAdditionalLifetimeExclusions": report["reviewedOwners"] is False,
        "completeBoardSet": set(report["boards"]) == set(summary["targets"]) == set(REVIEWED_LIMITS)
            and len({row.get("sourceOwnershipFingerprint") for row in report["boards"].values()}) == 1,
    }
    boards = {}
    for board,row in report["boards"].items():
        if board not in REVIEWED_LIMITS:
            continue
        try:
            elf = z.read(board+"/build/Repetier.ino.elf")
            boards[board] = board_checks(board,row,summary["targets"][board],elf,
                json.loads(z.read(board+"/verification.json")))
        except (KeyError, ValueError, AssertionError, TypeError, struct.error) as e:
            boards[board] = {"analysisError":False, "errorDetail":str(e)}
    passed = all(shared.values()) and set(boards)==set(REVIEWED_LIMITS) and all(
        all(value is True for value in checks.values()) for checks in boards.values())
    return {
        "scope":"Task0034 P0 software integration only; not Task0036 or hardware acceptance",
        "sharedChecks":shared,"boardChecks":boards,
        "releaseProof":passed,
        "physicalAcceptance":False,
        "clockAndExecutionPremises":[
            "correct fitted board, supported reset/bootloader contract, awake intact ATmega2560 at nominal 16MHz",
            "intact clock, CPU, memories, valid object/ABI accesses and functioning GPIO/timer peripherals",
            "no guarantee against arbitrary corruption, failed-closed power switch, bad reset bias or faulty wiring"],
        "timer1FullInvocationWcet":None,
        "task0036StillMandatory":True,
    }


def self_test(z, report):
    """Fail closed on deliberately invalidated evidence, not just green CI."""
    from copy import deepcopy
    gate = qualify(z, report)
    if not gate["sharedChecks"]["reviewedHostInventory"]:
        return 0
    # This gate can be exercised even when independent image reviews are open.
    names, commands = host_evidence(z)
    merge = report["merge"]
    other = "0"*40 if merge in HISTORICAL_MERGES else HISTORICAL_MERGES[0]
    missing = [n for n in names if n != "host/heater-lease-integrated.txt"]
    controls = [
        (merge, merge, missing, commands),
        (merge, merge, sorted(missing + ["host/commands.txt"]), commands),
        (merge, merge, sorted(names + ["host/unreviewed.txt"]), commands),
        (other, merge, names, commands),
        (other, other, names, commands),
    ]
    if merge not in HISTORICAL_MERGES:
        controls.append((merge, merge, [n for n in names if n != "host/m400-compensation.txt"], commands))
        for token in (b"/usr/bin/python3", b"-Werror", b"/tests/bed-mesh.py",
                      b"/tests/m400-compensation.py", b"/host/z-offset.exe"):
            controls.append((merge, merge, names, commands.replace(token, b"changed", 1)))
        if merge not in PRE_SCAN_MERGES:
            token = b"/tests/recovery-scan-boundary.py"
            old_names = [n for n in names if n != "host/recovery-scan-boundary.txt"]
            old_commands = b"".join(line for line in commands.splitlines(True) if token not in line)
            controls.extend([
                (merge, merge, old_names, old_commands),
                (merge, merge, names, old_commands),
                (merge, merge, names, commands.replace(token, b"changed", 1)),
            ])
    for case in controls:
        assert not reviewed_host_inventory(*case), "unreviewed host inventory accepted"
    # Exercise the three structural checks even when the independent
    # ownership and timing checks are still open.
    count = len(controls)
    summary = json.loads(z.read("summary.json"))
    for board, row in report["boards"].items():
        elf = z.read(board + "/build/Repetier.ino.elf")
        target = summary["targets"][board]
        if linked_structure.matches(board, row, target, elf):
            recovery = json.loads(z.read(board + "/verification.json"))
            def check(data):
                return board_checks(board, data, target, elf, recovery)
            count += linked_structure.self_test(row, check)
            if "conservativeStack" in row:
                count += linked_stack.self_test(row, check)
            if "checkedLeaseResponse" in row:
                count += linked_response.self_test(row, check)
            if "progressGrantBound" in row:
                count += linked_ownership.self_test(row, check)
            # Exercise substitution even when only one ELF is pinned per
            # board. Reject every other reviewed image/listing, including
            # alternate builds of the same board with equal cycle counts.
            for image, listing in (pair for images in linked_structure.IMAGES.values()
                                   for pair in images.items()):
                if image == target["elf_sha256"]:
                    continue
                other = deepcopy(row)
                other["hashes"]["build/Repetier.ino.elf"] = image
                assert not check(other)["crtAndSwitchTargets"]
                count += 1
                for field, gate_name in (("conservativeStack", "conservativeStackAndSram"),
                                         ("checkedLeaseResponse", "physicalGpioCutAndComposedResponse")):
                    if field in row:
                        assert listing != row[field]["inputDigest"]
                        other = deepcopy(row)
                        other[field]["inputDigest"] = listing
                        assert not check(other)[gate_name]
                        count += 1
    if not gate["releaseProof"]:
        return count
    mixed = deepcopy(report)
    solo = mixed["boards"]["RF2000-X44"]
    solo["sourceOwnershipFingerprint"] = (linked_structure.SOURCE if
        solo["sourceOwnershipFingerprint"] == linked_structure.CROSSING_SOURCE else linked_structure.CROSSING_SOURCE)
    assert not qualify(z, mixed)["sharedChecks"]["completeBoardSet"]
    count += 1
    mutations = [
        lambda r:r["boards"]["RF2000v2"]["reviewedImageOwnership"].update(reviewedImageMatched=False),
        lambda r:r["boards"]["RF2000v2"]["foregroundMask"].update(unresolvedContexts=1),
        lambda r:r["boards"]["RF2000v2"]["foregroundMask"].update(terminalHeaterOffContexts=[]),
        lambda r:r["boards"]["RF2000v2"]["foreground"].update(phaseHypothesesApplied=True),
        lambda r:r["boards"]["RF2000v2"].update(conditionalFreeBytes=0),
        lambda r:next(d for v,d in r["boards"]["RF2000v2"]["interrupts"].items() if int(v)==17)["selfMask"].update(statePairs=0),
        lambda r:next(d for v,d in r["boards"]["RF2000v2"]["interrupts"].items() if int(v)==22).update(interruptOpenSites=1),
        lambda r:r["boards"]["RF2000v2"]["renewBound"].update(timer3_cycles=1024),
        lambda r:r["boards"]["RF2000v2"].pop("progressGrantBound"),
        lambda r:r["boards"]["RF2000v2"]["progressGrantBound"].update(progressCheckToGrantCycles=1024),
        lambda r:r["boards"]["RF2000v2"]["progressGrantBound"].update(pwmProgressToLastHighCycles=1024),
        lambda r:r["boards"]["RF2000v2"]["conditionalLeaseResponse"].update(fromCompareEqualityCycles=1),
        lambda r:r["boards"].pop("RF1000"),
        lambda r:r.update(archiveFailures=["failed required replay"]),
    ]
    for mutate in mutations:
        candidate=deepcopy(report)
        mutate(candidate)
        assert not qualify(z,candidate)["releaseProof"], "P0 mutation accepted"

    class MissingHost:
        def namelist(self):
            return [n for n in z.namelist() if n!="host/heater-lease-integrated.txt"]
        def read(self,name):
            return z.read(name)
    assert not qualify(MissingHost(),report)["releaseProof"], "missing heater replay accepted"
    return count + len(mutations) + 1
