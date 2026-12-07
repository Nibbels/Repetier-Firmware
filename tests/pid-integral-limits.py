#!/usr/bin/env python3
"""CU-019 isolated PID integral-limit equivalence/cost experiment; no firmware replacement."""
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"


def section(source, first, last):
    start = source.index(first)
    return source[start:source.index(last, start + len(first))]


def replace_once(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def inventory():
    # Report the actual checkout, including all board/preprocessor branches and
    # maintained tests and linked-layout consumers; no default-branch search.
    fields = re.compile(r"\b(?:tempIStateLimitMax|tempIStateLimitMin)\b")
    producers = re.compile(r"\b(?:pidDriveMin|pidDriveMax|pidMax|updateTempControlVars)\b")
    layout = re.compile(r"\b(?:thermal_layout|HEATER_SIZE|TEMPERATURE_CONTROLLER|TUNE_START|TUNE_END)\b")
    field_paths = set()
    for path in sorted(FW.rglob("*")):
        if path.suffix not in (".h", ".hpp", ".cpp", ".c", ".ino", ".inc"):
            continue
        for line_no, line in enumerate(path.read_text().splitlines(), 1):
            if fields.search(line):
                field_paths.add(path.relative_to(FW).as_posix())
            if fields.search(line) or producers.search(line):
                print(f"{path.relative_to(ROOT)}:{line_no}: {line.strip()}")
    assert field_paths == {"Extruder.h", "TemperatureControl.cpp"}, field_paths
    for folder in ("tests", "tools"):
        for path in sorted((ROOT / folder).rglob("*")):
            if path.resolve() == Path(__file__).resolve() or path.suffix not in (".h", ".hpp", ".cpp", ".c", ".inc", ".py", ".js", ".cjs"):
                continue
            for line_no, line in enumerate(path.read_text().splitlines(), 1):
                if fields.search(line) or layout.search(line):
                    print(f"{path.relative_to(ROOT)}:{line_no}: {line.strip()}")
    print("Current-checkout PID/cache/layout consumer inventory complete")


def variants():
    header = (FW / "Extruder.h").read_text()
    source = (FW / "TemperatureControl.cpp").read_text()
    fields = section(header, "    float tempIState;", "    bool pidHistoryValid;")
    refresh = section(source, "void TemperatureController::updateTempControlVars() {",
                      "bool TemperatureController::adjustPidPowerLimit(")
    pid = section(source, "            const float pd =", "            if (!act->isDecoupleHold()")
    result = '#include <stdint.h>\n#include "RMath.h"\n'
    for name in ("FloatCache", "ByteCache", "Derived"):
        f, u, p = fields, refresh.replace("TemperatureController::", name + "::"), pid
        upper = "tempIStateLimitMax"
        lower = "tempIStateLimitMin"
        if name == "ByteCache":
            f = replace_once(f, "float tempIStateLimitMax;", "uint8_t upperMagnitude;")
            f = replace_once(f, "float tempIStateLimitMin;", "uint8_t lowerMagnitude;")
            u = replace_once(u, "tempIStateLimitMax = RMath::min(int(pidDriveMax), int(pidMax));",
                             "upperMagnitude = uint8_t(RMath::min(int(pidDriveMax), int(pidMax)));")
            u = replace_once(u, "tempIStateLimitMin = -float(RMath::min(int(pidDriveMin), int(pidMax)));",
                             "lowerMagnitude = uint8_t(RMath::min(int(pidDriveMin), int(pidMax)));")
            upper, lower = "float(upperMagnitude)", "-float(lowerMagnitude)"
        elif name == "Derived":
            f = replace_once(f, "    float tempIStateLimitMax;\n    float tempIStateLimitMin;\n", "")
            u = replace_once(u, "    tempIStateLimitMax = RMath::min(int(pidDriveMax), int(pidMax));\n", "")
            u = replace_once(u, "    tempIStateLimitMin = -float(RMath::min(int(pidDriveMin), int(pidMax)));\n", "")
            upper = "float(RMath::min(int(pidDriveMax), int(pidMax)))"
            lower = "-float(RMath::min(int(pidDriveMin), int(pidMax)))"
        if name != "FloatCache":
            u = replace_once(u, "tempIStateLimitMin, tempIStateLimitMax", "lower(), upper()")
            p = replace_once(p, "act->tempIStateLimitMin, act->tempIStateLimitMax", "act->lower(), act->upper()")
        result += f"struct {name} {{\n" + f + """
    float filteredSlope;
    void updateTempControlVars();
    float lower() const { return """ + lower + """; }
    float upper() const { return """ + upper + """; }
    uint8_t step(float error, float dt) {
        auto* act = this;
        uint8_t output = 0;
""" + p + """
        return output;
    }
};
""" + u
    return result


HOST = r'''
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <limits>
#include <initializer_list>
#include "variants.inc"

static uint32_t bits(float x) {
    uint32_t raw;
    static_assert(sizeof(raw) == sizeof(x), "binary32");
    std::memcpy(&raw, &x, sizeof(raw));
    return raw;
}
static void eq(float a, float b) { assert(bits(a) == bits(b)); }
static float clampOracle(float x, float lo, float hi) {
    if (x < lo) return lo;
    if (x > hi) return hi;
    return x;
}
template<class C>
static void configure(C& c, unsigned cap, unsigned high, unsigned low, float previous) {
    c.pidMax = uint8_t(cap);
    c.pidDriveMax = uint8_t(high);
    c.pidDriveMin = uint8_t(low);
    c.tempIState = previous;
    c.pidPGain = 3.25f; c.pidIGain = 2.75f; c.pidDGain = 0.25f;
    c.filteredSlope = 2.0f;
    c.updateTempControlVars();
}
template<class C>
static void limits(const C& c, float lo, float hi, float state) {
    eq(c.lower(), lo); eq(c.upper(), hi); eq(c.tempIState, state);
}
static uint8_t oracle(FloatCache& c, float error, float dt, float lo, float hi) {
    const float pd = c.pidPGain * error - c.pidDGain * c.filteredSlope;
    const float trial = clampOracle(c.tempIState + c.pidIGain * error * dt, lo, hi);
    const float sum = pd + trial;
    if (!(sum > c.pidMax && error >= 0) && !(sum < 0 && error <= 0))
        c.tempIState = trial;
    return uint8_t(clampOracle(pd + c.tempIState, 0.0f, float(c.pidMax)));
}
int main() {
    FloatCache a{}; ByteCache b{}; Derived c{};
    // Pre-refresh zero caches are a separate startup contract. Byte-cache
    // lower() makes -0; direct derivation observes nonzero factory limits.
    a.pidDriveMin = b.pidDriveMin = c.pidDriveMin = 30;
    a.pidDriveMax = b.pidDriveMax = c.pidDriveMax = 120;
    a.pidMax = b.pidMax = c.pidMax = 255;
    eq(a.lower(), +0.0f); eq(a.upper(), +0.0f);
    eq(b.lower(), -0.0f); eq(b.upper(), +0.0f);
    eq(c.lower(), -30.0f); eq(c.upper(), 120.0f);
    unsigned long combinations = 0, edgeCases = 0, steps = 0;
    for (unsigned cap = 0; cap < 256; ++cap)
        for (unsigned high = 0; high < 256; ++high)
            for (unsigned low = 0; low < 256; ++low) {
                const float lo = -float(low < cap ? low : cap);
                const float hi = float(high < cap ? high : cap);
                const float prior = (low ^ high ^ cap) & 1 ? -1000.25f : 1000.25f;
                const float state = clampOracle(prior, lo, hi);
                configure(a, cap, high, low, prior);
                configure(b, cap, high, low, prior);
                configure(c, cap, high, low, prior);
                limits(a, lo, hi, state); limits(b, lo, hi, state); limits(c, lo, hi, state);
                ++combinations;
            }
    // Every distinct effective pair is realizable at cap=255. Exercise exact
    // bounds, adjacent binary32, negative/positive zero, NaN and infinities.
    const float inf = std::numeric_limits<float>::infinity();
    const float nan = std::numeric_limits<float>::quiet_NaN();
    for (unsigned high = 0; high < 256; ++high)
        for (unsigned low = 0; low < 256; ++low) {
            const float lo = -float(low), hi = float(high);
            const float states[] = {-inf, std::nextafter(lo, -inf), lo, std::nextafter(lo, inf),
                -0.0f, +0.0f, std::nextafter(hi, -inf), hi, std::nextafter(hi, inf), inf, nan};
            for (float prior : states) {
                configure(a, 255, high, low, prior);
                configure(b, 255, high, low, prior);
                configure(c, 255, high, low, prior);
                const float expected = clampOracle(prior, lo, hi);
                limits(a, lo, hi, expected); limits(b, lo, hi, expected); limits(c, lo, hi, expected);
                ++edgeCases;
                if (!std::isfinite(expected)) continue; // no NaN-to-integer duty cast
                // Successive actual PID ticks, both saturation directions,
                // zero integration time and unwinding; no heater admission mocked.
                FloatCache ref = a;
                for (float error : {-100.0f, -1.0f, -0.0f, 0.0f, 1.0f, 100.0f})
                    for (float dt : {0.0f, 0.1f, 1.0f}) {
                        const uint8_t duty = oracle(ref, error, dt, lo, hi);
                        assert(a.step(error, dt) == duty);
                        assert(b.step(error, dt) == duty);
                        assert(c.step(error, dt) == duty);
                        eq(a.tempIState, ref.tempIState);
                        eq(b.tempIState, ref.tempIState);
                        eq(c.tempIState, ref.tempIState);
                        ++steps;
                    }
            }
        }
    // A settings/tune refresh can decrease or increase the active cap. Start
    // with an existing integral, retain the unaffected bound and clamp it.
    for (unsigned cap : {0U, 1U, 40U, 128U, 255U})
        for (float prior : {-120.0f, -0.0f, 0.0f, 100.0f}) {
            configure(a, 255, 120, 120, prior);
            configure(b, 255, 120, 120, prior);
            configure(c, 255, 120, 120, prior);
            a.pidMax = b.pidMax = c.pidMax = uint8_t(cap);
            a.pidDriveMax = b.pidDriveMax = c.pidDriveMax = 90;
            const float lo = -float(cap < 120 ? cap : 120);
            const float hi = float(cap < 90 ? cap : 90);
            a.updateTempControlVars(); b.updateTempControlVars(); c.updateTempControlVars();
            const float expected = clampOracle(prior, lo, hi);
            limits(a, lo, hi, expected); limits(b, lo, hi, expected); limits(c, lo, hi, expected);
        }
    std::printf("PID limits: %lu PWM triples, %lu binary32 edges, %lu PID ticks, 20 refresh transitions PASS\n",
                combinations, edgeCases, steps);
}
'''

AVR = r'''
#include "variants.inc"
using Controller = VARIANT;
static_assert(sizeof(FloatCache) - sizeof(ByteCache) == 6, "byte cache delta on AVR");
static_assert(sizeof(FloatCache) - sizeof(Derived) == 8, "derived delta on AVR");
extern "C" {
Controller bank[3] __attribute__((used,externally_visible));
volatile uint8_t channel, cap, high, low, output;
volatile float input, error, dt;
__attribute__((noinline,used,externally_visible)) void refreshProbe(Controller* c) {
    c->updateTempControlVars();
}
__attribute__((noinline,used,externally_visible)) uint8_t stepProbe(Controller* c, float e, float t) {
    return c->step(e,t);
}
}
int main() {
    // Isolated code/data inspection only; no actual heater or pin operations.
    for (;;) {
        Controller& c = bank[channel % 3];
        c.pidMax = cap; c.pidDriveMax = high; c.pidDriveMin = low;
        c.pidPGain = input; c.pidIGain = input; c.pidDGain = input;
        c.filteredSlope = input;
        refreshProbe(&c);
        output = stepProbe(&c, error, dt);
    }
}
'''


def avr_probe(build):
    cli = shutil.which("arduino-cli")
    if not cli:
        print("Isolated AVR comparison not run (host-only invocation; mandatory hosted pipeline has Arduino CLI)")
        return
    props = subprocess.check_output([cli, "compile", "--fqbn", "arduino:avr:mega:cpu=atmega2560",
                                    "--show-properties=expanded", str(FW)], text=True)
    bindir = Path(dict(line.split("=", 1) for line in props.splitlines() if "=" in line)["compiler.path"])
    suffix = ".exe" if os.name == "nt" else ""
    tool = lambda name: str(bindir / (name + suffix))
    sizes = {}
    for kind in ("FloatCache", "ByteCache", "Derived"):
        cpp = build / (kind + ".cpp")
        cpp.write_text(AVR.replace("VARIANT", kind))
        elf = build / (kind + ".elf")
        subprocess.run([tool("avr-g++"), "-mmcu=atmega2560", "-std=gnu++11", "-Os", "-flto",
                        "-ffunction-sections", "-fdata-sections", "-fno-exceptions",
                        "-Wall", "-Wextra", "-Werror", "-I", str(FW), str(cpp),
                        "-Wl,--gc-sections", "-o", str(elf)], check=True)
        nm = subprocess.check_output([tool("avr-nm"), "-S", str(elf)], text=True)
        bank = re.search(r"^[0-9a-f]+\s+([0-9a-f]+)\s+\w\s+bank$", nm, re.M)
        assert bank, nm
        sizes[kind] = int(bank.group(1), 16)
        print(f"Isolated AVR {kind}, bank={sizes[kind]} bytes", flush=True)
        print(subprocess.check_output([tool("avr-size"), "-A", str(elf)], text=True))
        print(subprocess.check_output([tool("avr-objdump"), "-d", "-C", str(elf)], text=True))
    assert sizes["FloatCache"] - sizes["ByteCache"] == 18, sizes
    assert sizes["FloatCache"] - sizes["Derived"] == 24, sizes
    print("Isolated AVR field-subset size deltas PASS; not linked firmware SRAM or WCET")


def main():
    inventory()
    with TemporaryDirectory(prefix="rfx-pid-limit-") as directory:
        build = Path(directory)
        (build / "variants.inc").write_text(variants())
        (build / "host.cpp").write_text(HOST)
        exe = build / "host"
        subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                        "-Wall", "-Wextra", "-Werror", "-ffp-contract=off",
                        "-fsanitize=undefined,float-cast-overflow", "-fno-sanitize-recover=all",
                        "-I", str(FW), str(build / "host.cpp"), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=90)
        avr_probe(build)


if __name__ == "__main__":
    main()
