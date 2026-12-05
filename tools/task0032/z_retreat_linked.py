"""Observe the four five-millimetre withdrawal arguments at the AVR moveZ entry."""
import re
import struct


CALLERS = ("HeatBedScan::abort", "HeatBedScan::homeAfterMesh",
           "ZOffsetScan::abort", "doEmergencyStop")


def retreat_sites(listing):
    # Use objdump's source lines only to locate the start of each argument
    # calculation. Neither the cast nor the requested distance is read from C++.
    annotations = re.compile(
        r"^(?P<symbol>[0-9a-f]+ <[^\n]+>:)$"
        r"|^void (?P<caller>[\w:]+)\("
        r"|^[ \t]+[^:\n]*Calibration::moveZ\([^\n]*\n[ \t]*(?P<pc>[0-9a-f]+):", re.M)
    caller = None
    sites = {}
    for match in annotations.finditer(listing):
        if match["symbol"]:
            caller = None
        elif match["caller"]:
            # The mechanical stop cancels a pause before withdrawing. LTO
            # may emit that inline helper's source annotation in the same
            # physical function. Its return resumes the stop's argument setup.
            if caller == "doEmergencyStop" and match["caller"] == "PrintPause::cancelLocked":
                continue
            caller = match["caller"]
        elif caller in CALLERS:
            assert caller not in sites, ("ambiguous moveZ call", caller)
            sites[caller] = int(match["pc"], 16)
    assert set(sites) == set(CALLERS), ("missing retreat call", sites)
    assert len(set(sites.values())) == len(CALLERS), sites
    return sites


def retreat_arguments(mod, img, listing):
    entry = img.symbols["Calibration::moveZ(long, bool)"]

    class MoveZEntry(Exception):
        pass

    def stop_at_move_z(pc):
        if pc == entry:
            raise MoveZEntry

    results = []
    for caller, start in retreat_sites(listing).items():
        observations = []
        for scale in (1280, 8000, 12000):
            cpu = mod.CPU(img)
            cpu.boundary = stop_at_move_z
            # Z is the third binary32 axis scale. Poison call-clobbered
            # argument registers so an uninitialized argument cannot pass as 0.
            cpu.symput("Printer::axisStepsPerMM_", int.from_bytes(struct.pack("<f", scale), "little"), 4, 8)
            cpu.r[18:28] = bytes([0xa5]) * 10
            try:
                cpu.run(start, limit=2000)
            except MoveZEntry:
                steps = int.from_bytes(cpu.r[22:26], "little", signed=True)
                emergency = cpu.r[20]
            else:
                raise AssertionError((img.board, caller, "did not reach moveZ"))
            assert (steps, emergency) == (5 * scale, int(caller == "doEmergencyStop")), (
                img.board, caller, hex(start), scale, steps, emergency)
            observations.append(dict(stepsPerMm=scale, requestedSteps=steps,
                                     emergencyRetreat=bool(emergency)))
        results.append(dict(caller=caller, argumentStartPC=hex(start), observations=observations))
    return results
