#!/usr/bin/env python3
"""Task0032 F. Replay the #2946, E-wait or print-flow domain from its artifact or an identical Repetier/ source tree."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

SOURCE = "d56ab22eb3976d4f30ecfa49f450d7d867bdff16a93abf61473854c7850f8333"
# The editor, stored pair validation and post-slot E wait change. The
# interval arithmetic and the paired speed/energy inputs do not.
E_WAIT_SOURCE = "2087ba365f9b8d3abca1def5d39139f55e806a900686e4005798649d5efe2e75"
# Short XY pacing changes the admission ceiling outside the extracted interval arithmetic.
FLOW_SOURCE = "5e07bef8f6f45883133d8f3b24776698884eddb093cfb2a30865cefdf8368a49"
ARCHIVE = "3806c8612c7bb21cf4fe53bb0e3126d6b23653dee58542ed6c54bd4a1b9b1529"
SHA = "bab44f808aac1b41ac08cf2ff8ed40b404997d8f"
FLAGS = {b: "-DMOTHERBOARD=DEVICE_TYPE_" + b.split("-")[0]
         for b in ("RF1000", "RF2000", "RF2000v2", "RF2000-X44")}
FLAGS["RF2000-X44"] += " -DNUM_EXTRUDER=1 -DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"


def sources(path):
    if path.is_dir():
        return {p.name: p.read_bytes() for p in path.iterdir() if p.suffix in (".h", ".cpp")}
    # Optional CI bindings for a new build of the exact 199 source units.
    # Require both identities and retain the independent source digest.
    archive, revision = ARCHIVE, SHA
    if "ZIP_SHA" in os.environ or "TARGET_SHA" in os.environ:
        archive, revision = os.environ["ZIP_SHA"], os.environ["TARGET_SHA"]
    assert sha256(path.read_bytes()).hexdigest() == archive
    with ZipFile(path) as z:
        summary = json.loads(z.read("summary.json"))
        assert summary["sha"] == revision and summary["failures"] == [] and set(summary["targets"]) == set(FLAGS)
        contents = {}
        for board, flags in FLAGS.items():
            prefix = board + "/build/"
            assert sha256(z.read(prefix + "Repetier.ino.elf")).hexdigest() == summary["targets"][board]["elf_sha256"]
            prop = json.loads(z.read(prefix + "build.options.json"))["customBuildProperties"]
            assert prop.split(",")[0] == "compiler.cpp.extra_flags=" + flags
            names = [name for name in z.namelist() if name.startswith(prefix + "sketch/") and
                     name.endswith((".h", ".cpp")) and not name.endswith("/Repetier.ino.cpp")]
            data = {Path(name).name: z.read(name).split(b"\n", 1)[1] for name in names}
            assert len(data) == len(names) and (not contents or data == contents)
            contents = data
        return contents


def main():
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("python3 task0032-domain.py <firmware-evidence-...zip | Repetier/>")
    files = sources(Path(sys.argv[1]))
    pin = b"".join(k.encode() + b"\0" + sha256(v).digest() for k, v in sorted(files.items()))
    assert len(files) == 199 and sha256(pin).hexdigest() in (SOURCE, E_WAIT_SOURCE, FLOW_SOURCE)
    print('source', sha256(pin).hexdigest(), flush=True)
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        for k, v in files.items():
            (root / k).write_bytes(v)
        # Match the extraction in tests/task0032-axis-envelope.py. Supply only
        # the already saturated request and the four axis distances/limits.
        s = files["MotionPlanner.cpp"].decode()
        a = s.index("    int32_t limitInterval =", s.index("bool MotionPlanner::prepareCheckedMove("))
        b = s.index("    // Direct/guarded/internal policy", a)
        c = s.index("    if (uint32_t(limitInterval) <= UINT16_MAX) {", b)
        d = s.index("    // Apply before projecting speeds and Advance.", c)
        (root / "interval.inc").write_text(s[a:b] + s[c:d])
        for board, flags in FLAGS.items():
            exe = root / board
            subprocess.run(["c++", "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror",
                            "-ffp-contract=off", "-fno-fast-math", "-fsanitize=undefined,float-cast-overflow",
                            "-fno-sanitize-recover=all", "-I", work, "-D__AVR_ATmega2560__", "-DF_CPU=16000000UL",
                            *flags.split(), str(Path(__file__).with_suffix(".cpp")), "-o", str(exe)], check=True)
            subprocess.run([exe, board], check=True)


if __name__ == "__main__":
    main()
