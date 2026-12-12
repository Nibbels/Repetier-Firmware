"""Executed-minimum reset composed with actual Z/ADC source fragments.

Reuse the existing Z settlement overlay and its unchanged assertions. The
production geometric/reset policy receives supplied active-slot snapshots,
while the separate first-model replay owns actual planner/queue activation.
Foreground service order, ADC device and completed nominal moves are fixture
inputs. No installed observer, hardware response or linked timing is claimed.
"""
import os
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.dont_write_bytecode = True


def replace(source, old, new):
    assert source.count(old) == 1, (old, source.count(old))
    return source.replace(old, new, 1)


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    shared = runpy.run_path(str(tests / "task0043-z-settle.py"))
    with TemporaryDirectory(prefix="rfx-task0043-minimum-reset-") as directory:
        fw, ts = shared["prepare_overlay"](tests, firmware, Path(directory))
        limits = [line for line in (firmware / "Configuration.h").read_text().splitlines()
                  if line.startswith("#define EMERGENCY_PAUSE_DIGITS_MAX ")]
        assert len(limits) == 1
        (ts / "minimum-reset-config.inc").write_text(limits[0] + "\n")
        motion = (firmware / "Motion.h").read_text()
        source = (ts / "z-motion.cpp").read_text()
        source = replace(source,
            "void loseSenseOffsetReferenceLocked() { assert(!interruptsEnabled); }",
            "void loseSenseOffsetReferenceLocked();")
        (ts / "minimum-reset-lifecycle.inc").write_text(section(
            (firmware / "Printer.cpp").read_text(),
            "void Printer::beginSenseOffsetSelection()",
            "void Printer::disableCMPnow(bool wait)"))
        # A supplied slot view, with the original axis/guard implementations.
        # This is not a second planner or a claim that this fixture runs XY/E.
        flags = section(motion, "constexpr int FLAG_WARMUP", "enum DirectMovePhase")
        axes = section(motion, "    inline bool isXPositiveMove()", "    inline bool isNoMove()")
        warmup = section(motion, "    inline bool isWarmUp() const", "    inline uint8_t getWaitForXLinesFilled()")
        source = replace(source, "struct PrintLine {\n",
            '#include "QueueTask.h"\n' + flags + "\nstruct PrintLine {\n"
            "    uint8_t joinFlags=0,flags=0,dir=0,primaryAxis=X_AXIS;\n"
            "    int32_t delta[4]{},stepsRemaining=0;\n"
            "    QueueTask task=QueueTask::None;\n"
            "    QueueTask queueTaskId() const { return task; }\n" + axes + warmup)
        # The existing CMP fragments now call the actual lifecycle owners.
        # Compile those owners with their actual types after PrintLine is known.
        # The shared Z fixture already defines the single actual controller.
        assert source.count("SenseOffsetControl senseOffsetControl{180};") == 1
        source = replace(source, '#include "z-motion-firmware.inc"',
            '#include "minimum-reset-config.inc"\n'
            '#include "SenseOffsetControl.h"\n'
            '#include "task0043-first-model-policy.inc"\n'
            'namespace Printer {\n'
            'FirstModelLayer senseOffsetMinimum;\n'
            'void beginSenseOffsetSelection();\n'
            'void loseSenseOffsetReferenceLocked();\n'
            '}\n#include "minimum-reset-lifecycle.inc"\n#include "z-motion-firmware.inc"')
        source = replace(source, "int main() {",
            '#include "task0043-minimum-reset.inc"\n\nint main() {')
        source = replace(source, "    task0043ZAdc();\n}",
            "    task0043ZAdc();\n    task0043MinimumReset();\n}")
        (ts / "z-motion.cpp").write_text(source)
        runner = (ts / "z-motion.py").read_text()
        runner = replace(runner, '"-I", str(firmware), "-I", str(build),',
            '"-I", str(firmware), "-I", str(build), "-I", str(tests),\n'
            '                "-fsanitize=undefined", "-fno-sanitize-recover=all",')
        runner = replace(runner,
            '            subprocess.run([str(executable)], check=True)\n'
            '            print(model + " Z motion replay passed", flush=True)',
            '            result = subprocess.run([str(executable)], capture_output=True, text=True, timeout=30)\n'
            '            expected = os.environ.get("TASK0043_MINIMUM_RESET_EXPECT")\n'
            '            if expected:\n'
            '                assert result.returncode == -6, (result.returncode, result.stderr)\n'
            '                assert expected in result.stderr, result.stderr\n'
            '            else:\n'
            '                assert result.returncode == 0, result.stderr\n'
            '                lines = [line for line in result.stdout.splitlines() if line.startswith("Task0043 minimum reset:")]\n'
            '                assert len(lines) == 3, result.stdout\n'
            '                for line in lines: print(model + " " + line, flush=True)')
        (ts / "z-motion.py").write_text(runner)
        case = (tests / "task0043-minimum-reset.inc").read_text()
        variants = (("selected", case, None),
            ("missing-lower-notification", replace(case,
                "        observer.fence.revokeLocked(); // minimum-owner notification",
                "        // mutation: lower owner omitted its observation notification"),
             "old prepared increment restored SenseOffset after minimum reset"))
        private_case = ts / "task0043-minimum-reset.inc"
        private_case.unlink()
        for name, content, expected in variants:
            private_case.write_text(content)
            env = dict(os.environ)
            env.pop("TASK0043_MINIMUM_RESET_EXPECT", None)
            if expected:
                env["TASK0043_MINIMUM_RESET_EXPECT"] = expected
            subprocess.run([sys.executable, str(ts / "z-motion.py")], env=env, check=True)
        print("Task0043 minimum reset: one precise notification-removal control rejected on three Z board paths PASS")


if __name__ == "__main__":
    main()
