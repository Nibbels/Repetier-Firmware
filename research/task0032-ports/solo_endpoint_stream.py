"""Use the M400 application with the same #2992 test inputs as joint_three."""
from hashlib import sha256
from pathlib import Path
import json
import runpy
import sys
from unittest.mock import patch

import joint_auto
import solo_endpoint_inputs as profile
import joint_three

# Additional #2995 projections. Do not label #2992/#2994 timer phases as fresh boots.
STARTS = {label + str(knot): (knot, residue, q, 0)
          for label, q in [('pid', 14784), ('saved', 15552)]
          for knot, residue in [(19, 0), (47, 512)]}

BUDGET = "c8a43fd44dcdc32e2782b4a06cb01224b160c2df87b9a13fb3ea86df8c07d36d"


def replay(script, args):
    assert script in ("three", "supply")
    path = Path(__file__).with_name("joint_" + script + ".py")
    board = Path(args[4]) / joint_auto.BOARD
    digest = sha256((board / "build/Repetier.ino.elf").read_bytes()).hexdigest()
    assert digest in (profile.ELF, profile.LOCAL)
    print("M400 INPUT", digest, flush=True)
    with patch.dict(joint_three.ALL_TRACES, STARTS), patch.dict(joint_auto.PINS, profile.PINS), \
            patch.object(joint_auto, "PATH_BUDGET", BUDGET), \
            patch.object(sys, "argv", [str(path), *args]):
        if script == 'three' and args[-1] in STARTS:
            from timer3_prefix import CANDIDATE, IMAGES
            assert IMAGES[sys.argv[4]] is CANDIDATE
            name = sys.argv.pop()
            joint_auto.local_root = Path(sys.argv.pop()).resolve()
            joint_three.run(name)
        else:
            runpy.run_path(str(path), run_name="__main__")


def audit(name, log):
    import joint_ledger
    import joint_packet_log
    from joint_three import ALL_TRACES, SWEEPS
    lines = log.read_text().splitlines()
    identity, = [s for s in lines if s.startswith("M400 INPUT ")]
    assert identity in (f"M400 INPUT {profile.ELF}", f"M400 INPUT {profile.LOCAL}")
    print(identity)
    if name in SWEEPS:
        params = (name, lines, profile.FLASH, "0xe7a0")
        result = joint_packet_log.audit(*params)
        joint_packet_log.controls(*params)
        print(name, "640 x 22", result, "negativeControls=5 releaseProof=False")
    elif name in ("fixed", "batch", "hold", "drain"):
        drain = name == "drain"
        row = joint_ledger.read("x19", log, profile.FLASH, "0xe7a0", refill=drain)
        label = "REFILL " if drain else "SUPPLY "
        detail, = [json.loads(line[len(label):]) for line in lines if line.startswith(label)]
        if not drain:
            assert detail["name"] == name and not detail["releaseProof"] and not detail["stopped"]
            assert detail["before"] >= detail["low"] > 0
            assert detail["pause"] == (3200000 if name == "hold" else 0)
            assert detail["gap"] == detail["first"] - detail["last"] > 0
        print(row | dict(case=name, first=detail["first"], last=detail["last"],
                         gap=detail["first"]-detail["last"], low=detail.get("low", 0)))
    else:
        with patch.dict(ALL_TRACES, STARTS):
            assert name in ALL_TRACES
            print(joint_ledger.read(name, log, profile.FLASH, "0xe7a0"))


if __name__ == "__main__":
    if __debug__ and len(sys.argv) == 4 and sys.argv[1] == "audit":
        audit(sys.argv[2], Path(sys.argv[3]))
        sys.exit(0)
    if not __debug__ or len(sys.argv) != 8:
        raise SystemExit("Supply three|supply FW2992 OBS ZIP2992 SHA2992 M400-dir CASE")
    replay(sys.argv[1], sys.argv[2:])
