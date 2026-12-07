"""Task0043 research-only physical E pulse observation.

Extract the actual owner and actual tool-specific pulse dispatch. Compare
unchanged and generated candidate in single/dual host fixtures. No AVR
source or shipping build is modified; no linked timing claim.
"""
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"review pulse observer source anchor: {old!r}")
    return source.replace(old, new, 1)


def candidate(header, step, owner):
    header = replace_once(header, "    int16_t pendingSteps() const { return pendingSteps_; }", """    int16_t pendingSteps() const { return pendingSteps_; }

    // One foreground reader, caller holds short interrupt lock.
    SenseOffsetResearch::PulseSnapshot takePulseSnapshotLocked() {
        const SenseOffsetResearch::PulseSnapshot value{
            observedPulseCount_, direction_ == 1 && !blocked()
                && !draining_ && stepInterval_ != 0, observationInvalidated_};
        observationInvalidated_ = false;
        return value;
    }""")
    header = replace_once(header, "    void setAdvanceEnabled(bool enabled) { advanceEnabled_ = enabled; }", """    void setAdvanceEnabled(bool enabled) {
        if (advanceEnabled_ != enabled) observationInvalidated_ = true;
        advanceEnabled_ = enabled;
    }""")
    header = replace_once(header, "    bool drain() {", "    bool drain() {\n        observationInvalidated_ = true;")
    header = replace_once(header, "    void cancelDrain() { draining_ = false; }", """    void cancelDrain() {
        if (draining_) observationInvalidated_ = true;
        draining_ = false;
    }""")
    header = replace_once(header, "    void resetClock() {", "    void resetClock() {\n        observationInvalidated_ = true;")
    header = replace_once(header, "    volatile int16_t pendingSteps_ = 0;",
                          "    volatile uint16_t observedPulseCount_ = 0;\n"
                          "    volatile bool observationInvalidated_ = true;\n"
                          "    volatile int16_t pendingSteps_ = 0;")
    step = replace_once(step, "static INLINE void timedStep(volatile int16_t& pending, int16_t remaining) {",
                        """static INLINE void timedStep(volatile int16_t& pending, int16_t remaining,
                                     volatile uint16_t& observedPulseCount,
                                     volatile bool& observationInvalidated) {
        (void)&observationInvalidated;""")
    step, count = re.subn(
        r"^([ \t]*)HAL::stepWithCount<(EXT[01]_STEP_PIN)>\(pending, remaining\);$",
        lambda m: m[0] + "\n" + m[1] + "++observedPulseCount;",
        step, flags=re.MULTILINE,
    )
    if count != 3:
        raise ValueError("review actual tool pulse dispatch")
    step = replace_once(step, "        default:\n            pending = remaining;",
                        "        default:\n            pending = remaining;\n            observationInvalidated = true;")
    owner = replace_once(owner, "            Extruder::timedStep(pendingSteps_, remaining);",
                         "            Extruder::timedStep(pendingSteps_, remaining, observedPulseCount_, observationInvalidated_);")
    owner = replace_once(owner, "            direction_ = direction;",
                         "            direction_ = direction;\n            observationInvalidated_ = true;")
    return header, step, owner


def read_owner(firmware):
    header = (firmware / "ExtrusionOutput.h").read_text(encoding="utf-8")
    extruder = (firmware / "Extruder.h").read_text(encoding="utf-8")
    start = extruder.index("    static INLINE void timedStep(")
    step = extruder[start:extruder.index("\n    }\n", start) + len("\n    }\n")]
    hal = (firmware / "HAL.cpp").read_text(encoding="utf-8")
    start = hal.index("namespace {\nconstexpr uint8_t advanceCompareGuard")
    owner = hal[start:hal.index("\n// Inline the direction path", start)]
    return header, step, owner


def main():
    tests = Path(__file__).resolve().parent
    firmware = tests.parent / "Repetier"
    header, step, owner = read_owner(firmware)
    variants = [(header, step, owner), candidate(header, step, owner)]
    with TemporaryDirectory(prefix="rfx-task0043-e-observation-") as directory:
        for tools in (1, 2):
            traces = []
            for index, (h, s, o) in enumerate(variants):
                build = Path(directory) / f"{tools}-{index}"
                build.mkdir()
                (build / "ExtrusionOutput.h").write_text(h, encoding="utf-8")
                (build / "timed-step.inc").write_text(s, encoding="utf-8")
                (build / "physical-e-owner.inc").write_text(o, encoding="utf-8")
                exe = build / "pulse-replay"
                subprocess.run([
                    os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-fsanitize=undefined",
                    "-fno-sanitize-recover=all", "-I", str(build), "-I", str(firmware),
                    f"-DNUM_EXTRUDER={tools}",
                    *([] if index == 0 else ["-DE_OBSERVATION_CANDIDATE"]),
                    str(tests / "task0043-e-observation.cpp"), "-o", str(exe),
                ], check=True)
                traces.append(subprocess.run([str(exe)], check=True,
                                             stdout=subprocess.PIPE, timeout=30).stdout)
            assert traces[0] == traces[1], "observer changed physical-owner trace summary"
            print(traces[0].decode("ascii").strip())
    print("Task0043 E observation candidate: actual-source pulse oracle and unchanged owner trace PASS")


if __name__ == "__main__":
    main()
