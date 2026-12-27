"""Negative controls for solo_consumers.py with in-memory diagnostic inputs only.

Use the same arguments as solo_consumers.py. Do not write to the source root
or either archive. Each control changes one observation after input checks.
"""

import sys
from pathlib import Path
from zipfile import ZipFile

import solo_consumers as check


def changed(data, old, new):
    assert data.count(old) == 1 and old != new
    return data.replace(old, new)


class Observation:
    def __init__(self, parent, name, old, new):
        self.namelist = parent.namelist
        self.read = lambda key: changed_data if key == name else parent.read(key)
        changed_data = changed(parent.read(name), old, new)


def reject(label, fn, *args):
    try:
        fn(*args)
    except AssertionError:
        print("rejected", label)
    else:
        raise AssertionError(label)


def controls(data, ci, native):
    # Same basename in a different directory and a different basename in
    # the expected directory are distinct classification errors.
    unit = check.SKETCH + "Motion.cpp.d"
    h = b"/Repetier/PreparedDirectProfile.h"
    bad_path = Observation(native, unit, h, b"/tools/task0032/PreparedDirectProfile.h")
    reject("wrong header directory", check.sketch_deps, bad_path, True)
    alias = Observation(native, unit, h, b"/Repetier/PreparedStepCadence.h")
    reject("unexpected production dependency", check.headers, ci, alias, data)
    collision = dict(data)
    for name in ("StopTailEnergy.h", "PreparedDirectProfile.h"):
        key = check.TOOLS + name
        collision[key] = data["Repetier/" + name] + (b" " if name == "StopTailEnergy.h" else b"")
        reject("wrong comparison " + name, check.headers, ci, native, collision)
        collision[key] = data[key]
    for name, before, after in [
        ("host/commands.txt", b"/tests/task0032-long-wait.py", b"/tests/unlisted.py"),
        ("host/commands.txt", b"/tests/m400-compensation.py", b"/tests/removed.py"),
        ("host/m400-compensation.txt", b"both stops PASS", b"both stops OMITTED"),
        ("host/task0044-grid.txt", b"26186 slots", b"26185 slots"),
        (
            "host/task0032-g1-pacing-scope.txt",
            b"current_observer_cannot_claim_old_identity",
            b"omitted",
        ),
        ("task0032/linked-decimal32.json", b'"historicalTokens": 191', b'"historicalTokens": 190'),
        ("task0032/slow-e-overflow.json", check.ELF.encode(), b"x" * 64),
    ]:
        bad = Observation(ci, name, before, after)
        if name == "host/commands.txt":
            reject(name, check.host, bad, data)
        else:
            reject(name, check.evidence, bad, data)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(
            "Require assertions and source checkout, Arduino #2995 ZIP, native #1431 ZIP"
        )
    source, a, b = map(Path, sys.argv[1:])
    check.archive(a, check.CI)
    check.archive(b, check.NATIVE)
    with ZipFile(a) as ci, ZipFile(b) as native:
        data = check.selected(source)
        check.headers(ci, native, data)
        check.host(ci, data)
        check.evidence(ci, data)
        controls(data, ci, native)
