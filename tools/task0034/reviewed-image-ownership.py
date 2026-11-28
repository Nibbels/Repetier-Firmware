"""Exact-image review binding; deliberately not an automatic release decision.

Review rationale and remaining premises: coordination/tasks/Task0034.md.
A changed firmware image, source snapshot or reachable write set invalidates
this review. Never transfer an ownership certificate to a later build.
"""
import hashlib
import json
import re
import struct

SOURCE = "b1952b80df19addde7a2ff3d0a35b4003924d5baedeecfd40daee7a439c3e13b"
REVIEW = {
    "RF1000": ("08b9bbeeae0571cf77671f2fbf3040e3aeacb6aa3b19375f3eda1b1cfe3d1aa7", "19b70483eb9f8db1db7047e8350f7a02b4965c3ab56572cc198835694b705d58"),
    "RF2000": ("5a9cad030a5aeaddf4438079a7fd2279358eca61203b71529e8b69f9083c6cef", "e28d2391a886f58b173d4fa7076b2d025e59fab4a69178315e165b5a7b1b4e69"),
    "RF2000v2": ("4a9600035a43780c6a20f6d7cc9ac73861e379c2615a0d2e9b7bd9b557a395e6", "fbf2bf1fe60c578efc803b18fc265d6f24d9a486ae2a4b379d3ed1cc562d3adf"),
    "RF2000-X44": ("3e84fa90a7a62053c3e56dae185d784d7549c54f6b7afe9b8ec04f169d82227e", "b4f63e43d98916a0c72e0481bb333561498973c357b3e2cffdf1aa53e8183fe1"),
}
GUARDS = {
    "dispatchScanWork(": "handleScanWorkTasks(",
    "servicePrintFeatures(": "loopFeatures(",
    "PrintPause::dispatchPendingMotion(": "loopFeatures(",
    "UIDisplay::executeAction(": "UIDisplay::slowAction(",
}
PROGRAM_CALLERS = {"GCodeInput::executeHardFilament(bool)",
                   "GCodeInput::executeOutputProgram()",
                   "GCodeInput::executeSoftFilament(bool)"}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify(board, row, image, symbols):
    writes = {tuple(site) for entry in [row["foregroundMask"], *row["interrupts"].values()]
              for site in entry["explicitSystemRegisterSites"]
              if site[2] in ("sts", "out", "sbi", "cbi") and site[1] != "SREG"}
    site_sha = digest(json.dumps(sorted(writes), separators=(",", ":")).encode())
    identity = (row["hashes"]["build/Repetier.ino.elf"], site_sha)
    result = {"sourceFingerprint": row["sourceOwnershipFingerprint"],
              "peripheralWriteSites": len(writes), "writeSiteSha256": site_sha,
              "reviewedImageMatched": identity == REVIEW.get(board)
              and row["sourceOwnershipFingerprint"] == SOURCE,
              "softwareReleaseDecision": False}
    if not result["reviewedImageMatched"]:
        return result

    # Arduino generic GPIO pointers must remain within the actual port
    # tables; the source review separately establishes valid pin indices.
    def table(name):
        matches = re.findall(r"^([0-9a-f]+) ([0-9a-f]+) \w "+name+r"$", symbols, re.M)
        assert len(matches) == 1, (board, name)
        start, size = (int(v, 16) for v in matches[0])
        assert start + size <= len(image)
        return image[start:start+size]

    mode = bytes.fromhex("00002100240027002a002d003000330001010000040107010a01")
    output = bytes.fromhex("00002200250028002b002e003100340002010000050108010b01")
    assert table("port_to_mode_PGM") == mode
    assert table("port_to_output_PGM") == output
    assert set(table("digital_pin_to_port_PGM")) <= {1,2,3,4,5,6,7,8,10,11,12}
    assert not re.search(r"\b(malloc|calloc|realloc|free|__brkval|__malloc_heap_start|operator new|operator delete|_Zn[aw]\w*|_Zd[al]\w*)\b", symbols)
    assert len(writes) == 104
    assert not any(reg in {"CLKPR","GTCCR","PRR0","PRR1","EIMSK","PCICR","TIMSK2","TIMSK4","SPCR","ACSR","SMCR","SPMCSR","UCSR1B","UCSR2B","UCSR3B"} for _,reg,_ in writes)
    fg = row["foreground"]
    assert not fg["phaseHypothesesApplied"] and not fg["reviewedLifetimeCallers"]
    for guard, prefix in GUARDS.items():
        callers = fg["guardCallers"][guard]
        assert callers and all(c.startswith(prefix) for c in callers)
    assert set(fg["guardCallers"]["internal program owner"]) == PROGRAM_CALLERS
    assert row["crt"]["preMainStackBytes"] == 3 and not row["crt"]["interruptsEnabledBeforeMain"]
    result.update({"gpioTablesMatched": True, "allocatorSymbolsAbsent": True,
                   "baselineGuardCallersMatched": True,
                   "additionalLifetimeExclusions": False})
    return result
