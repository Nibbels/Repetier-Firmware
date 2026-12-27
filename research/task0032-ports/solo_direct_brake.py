"""Rebind current-brake-reference to #2994 RF2000-X44 and check armDirectStep."""
from hashlib import file_digest, sha256
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ZIP = "3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4"
SKETCH = "RF2000-X44/build/sketch/"
PINS = {
    "current-stop-brake-replay.cpp": "18513296c0088217dc04786c3e61b452254ffcd244282850b9db97e4587d14cb",
    "current-prepared-direct-replay.cpp": "287b920ad0124ef2da2980255c72522d2b70be460cc971abc5d720bac5680d23",
    "PreparedDirectProfile.h": "cc20ead4613593c758be6388700451261bc20cd62a90afb41ac1b1db18b06c35",
    "StopTailEnergy.h": "c703f9e3b99722d86844bd63ec6f404e66be860a25a4e767afc65ed6846c7426",
}
FLAGS = "-std=c++11 -O2 -Wall -Wextra -Werror -fsanitize=undefined -fno-sanitize-recover=all"


def indirect(root, workflow):
    # This other historical job stages both tool headers into a generated tree.
    def source(name, pin):
        b = (root / "tools/task0032" / name).read_bytes()
        assert sha256(b).hexdigest() == pin
        return b.decode()

    builder = source("current-direct-energy.py", "5bcd1c95be89b89468be605743d953220c2444d998f4bd7ea984d31c19ee1382")
    replay = source("current-direct-energy-replay.py", "b80e705f2f6416ba36783e15231939a295dd915acdff8a1d5f6d7c2c3c27bd77")
    assert "HERE=Path(__file__).resolve().parent" in builder
    assert "(HERE/name).read_text() for name in ('StopTailEnergy.h','PreparedDirectProfile.h')" in builder
    assert "for name,s in files.items():(out/name).write_text(s)" in builder
    assert "(candidate/'PreparedDirectProfile.h').read_text()" in replay
    assert "'-I',str(candidate),'-I',str(fw)" in replay
    job = workflow.decode().split("  current-direct-energy:")[1].split("  current-direct-energy-fast:")[0]
    assert "inputs.historical" in job
    pos = 0
    for part in ('current-direct-energy.py --source "$source/Repetier" --out "$out/candidate"',
                 'current-direct-energy-replay.py --source "$source/Repetier" --candidate "$out/candidate"',
                 'PreparedDirectProfile.h StopTailEnergy.h; do cp "$out/candidate/$name" "$source/Repetier/$name"',
                 'python3 "$source/tests/pause-sense-offset.py"',
                 'python3 "$source/tests/task0032-drv8711-pause.py"',
                 'python3 "$source/tests/task0034-guarded-drive.py"'):
        pos = job.index(part, pos) + len(part)
    print("Static: current-direct-energy stages both historical headers before three test calls")


def run(root, archive):
    with archive.open("rb") as f:
        assert file_digest(f, "sha256").hexdigest() == ZIP
    workflow = (root / ".github/workflows/task0032-simulation.yml").read_bytes()
    assert sha256(workflow).hexdigest() == "3ffeb995de5071e831dac50b85e2a2a6b41bb79dfbf26f6d6be77b0fa9ee39f8"
    indirect(root, workflow)
    job = workflow.decode().split("  current-brake-reference:")[1].split("  current-p0-forward-reconcile:")[0]
    assert "inputs.historical" in job and FLAGS in job
    assert "for name in current-stop-brake-replay current-prepared-direct-replay;" in job
    with TemporaryDirectory() as work, ZipFile(archive) as z:
        tmp = Path(work)
        old, prod = tmp / "old", tmp / "prod"
        old.mkdir()
        prod.mkdir()
        for name, digest in PINS.items():
            body = (root / "tools/task0032" / name).read_bytes()
            assert sha256(body).hexdigest() == digest
            (old / name).write_bytes(body)
            if name.endswith(".cpp"):
                (prod / name).write_bytes(body)
        for name in ("PreparedDirectProfile.h", "StopTailEnergy.h", "ExactQueuedPeriod.h"):
            (prod / name).write_bytes(z.read(SKETCH + name))
            if name in PINS:
                equal = (old / name).read_bytes() == (prod / name).read_bytes().split(b"\n", 1)[1]
                assert equal == (name == "StopTailEnergy.h")

        def test(folder, name):
            subprocess.run(["g++", *FLAGS.split(), name, "-o", "test"], cwd=folder, check=True)
            return subprocess.check_output([folder / "test"]).decode().strip()

        for name in PINS:
            if name.endswith(".cpp"):
                result = test(old, name)
                assert result.endswith(" PASS") and test(prod, name) == result
                print("Both:", result)

        def part(name, start, end):
            source = z.read(SKETCH + name).decode()
            assert source.count(start) == 1
            begin = source.index(start)
            return source[begin:source.index(end, begin) + len(end)] + "\n"

        # All calculations and the phase predicate come from the archived sketch.
        motion, executor = "Motion.h", "StepExecutor.h"
        (prod / "phase.inc").write_text(part(motion, "enum DirectMovePhase : char", "};")
                                       + part(motion, "constexpr int FOR_DIRECT =", ";"))
        (prod / "stopping.inc").write_text(part(motion, "static bool directStopping(", "\n    }"))
        (prod / "clock.inc").write_text(part(executor, "struct StepClock {", "\n    };")
                                       + part(executor, "static constexpr uint16_t minimumStepIntervalTicks", ";"))
        period = "static __attribute__((noinline,noclone)) uint32_t queuedEnergyPeriod(uint16_t d) {"
        (prod / "arm.inc").write_text(part("StepExecutor.cpp", period, "\n}")
                                     + part("StepExecutor.cpp", "uint32_t StepExecutor::armDirectStep(", "\n}"))
        assert b"RMath::min(uint16_t(31250),direct.stepProfile.vMax)" in z.read(SKETCH + "Motion.cpp")
        (prod / "check.cpp").write_bytes(Path(__file__).with_suffix(".cpp").read_bytes())
        print(test(prod, "check.cpp"))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit("Require assertions, checkout #2994 and Arduino ZIP #2994")
    run(*map(Path, sys.argv[1:]))
