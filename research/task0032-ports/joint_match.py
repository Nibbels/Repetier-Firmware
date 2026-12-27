"""Cross-check all earlier and dated RF2000-X44 joint observations.

Run after joint_three.py, once the two directories have the 16 complete
NAME.log traces and N106.log and N169.log. Compare the actual 640 x 22
UDR timestamps per packet, not only the largest latency.
"""
from pathlib import Path
import sys
from unittest.mock import patch

import joint_dated
import joint_ledger
import joint_flow
import joint_packet_log as packets
from joint_three import ALL_TRACES, SWEEPS

PROFILES = ("fixed", "batch", "hold", "drain")
EXTRA = [*("supply-" + name for name in PROFILES), "trip"]


def one(lines, key):
    value, = (line for line in lines if line.startswith(key + " "))
    return value


def check(old, new, name):
    left = old / ("status-trip.log" if name == "trip" else name + ".log")
    right = new / (name.removeprefix("supply-") + ".log")
    before = left.read_text().splitlines()
    after = right.read_text().splitlines()
    assert all("Traceback" not in line for lines in (before, after) for line in lines)
    assert one(after, "ARDUINO SOLO") == "ARDUINO SOLO " + joint_dated.ELF
    if name in SWEEPS:
        reference = packets.audit(name, before)
        with patch.object(packets, "IMAGE", joint_dated.FLASH):
            assert reference == packets.audit(name, after)
            packets.controls(name, after)
        assert [x for x in before if x.startswith("READS ")] == [x for x in after if x.startswith("READS ")]
        print(name, reference, "releaseProof=False")
        return
    if name == "trip":
        for lines, image in ((before, packets.IMAGE), (after, joint_dated.FLASH)):
            assert one(lines, "LOCAL DIAGNOSTIC") == (
                f"LOCAL DIAGNOSTIC {image} entry=0x955c openings=3 releaseProof=False"
            )
        for tag in ("SYNTHETIC STATUS control", "SYNTHETIC STATUS dor"):
            assert one(before, tag) == one(after, tag)
        print(name, "same control and terminal observations", "releaseProof=False")
        return
    if name in ALL_TRACES:
        module, case = joint_ledger, name
    else:
        assert name in EXTRA
        module, case = joint_flow, name.removeprefix("supply-")
        tag = "REFILL" if case == "drain" else "SUPPLY"
        assert one(before, tag) == one(after, tag)
    ref = module.read(case, left)
    with patch.object(module, "IMAGE", joint_dated.FLASH):
        assert ref == module.read(case, right)
    for tag in ("JOINT_WINDOWS", "JOINT_Z", "JOINT RF2000-X44", "ADC_WINDOW", "ACKPHASE",
                "SUSTAINED RF2000-X44", "JUNCTION"):
        assert one(before, tag) == one(after, tag), (name, tag)
    print(name, ref["rx"], "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) < 3:
        raise SystemExit("Supply original and dated directories, optionally followed by case names")
    cases = sys.argv[3:] or list(SWEEPS | ALL_TRACES)
    if cases == ["--all"]:
        cases = list(SWEEPS | ALL_TRACES) + EXTRA
    for case in cases:
        check(Path(sys.argv[1]), Path(sys.argv[2]), case)
