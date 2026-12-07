#!/usr/bin/env python3
"""Actual-source M220/Panel ingress, including the AVR 16-bit int ABI.

The hosted AVR probe runs the same extracted dispatch, Commands, Printer
setter and panel action in the existing instruction interpreter. No motion,
UART, ISR, hardware or timing claim. The optional local model substitutes
AVR-width int/long only in extracted source, so a host's 32-bit int cannot
hide the original ingress truncation. M221 retains its packing-domain replay.
"""
import argparse
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True


def block(text, start):
    i = text.index(start)
    opening = text.index("{", i)
    depth = 1
    end = opening + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[i:end]


def generated(source, model_avr):
    read = lambda name: (source / name).read_text(encoding="utf-8")
    commands, header = read("Commands.cpp"), read("Commands.h")
    motion, dispatch = read("GCodeMotion.cpp"), read("GCodeCommands.cpp")
    panel, printer, gcode = read("UiSettings.cpp"), read("Printer.h"), read("GCode.h")
    decl = re.search(r"static void changeFeedrateMultiply\([^;]+\);", header)[0]
    s_field = re.search(r"(?m)^\s*int32_t S;", gcode)[0]
    dispatch_case = re.search(r"(?m)^\s*case 220: return [^;]+;", dispatch)[0]
    printer_fields = "\n".join(re.search(r"static [^;\n]+ " + name + r";", printer)[0]
                               for name in ("feedrate", "feedrateMultiply"))
    fragments = "\n".join((
        "struct GCode { uint16_t params;",
        s_field, block(gcode, "inline bool hasS("), block(gcode, "inline long getS("), "};",
        "struct Printer {", printer_fields,
        block(printer, "static float requestedFeedrate("),
        block(printer, "static int feedrateMultiplier("),
        block(printer, "static void setFeedrateMultiplier("), "};",
        "float Printer::feedrate; int Printer::feedrateMultiply;",
        "struct Commands {" + decl + "};",
        block(commands, "void Commands::changeFeedrateMultiply("),
        "namespace GCodeCommands {", block(motion, "void setFeedrateMultiplier("),
        "void dispatchM220(int command, GCode* com) { switch(command) {",
        dispatch_case, "} } }",
        "enum { UI_ACTION_FEEDRATE_MULTIPLY };",
        "void panelEdit(int8_t increment) { switch(UI_ACTION_FEEDRATE_MULTIPLY) {",
        block(panel, "case UI_ACTION_FEEDRATE_MULTIPLY:"), "} }",
    ))
    if model_avr:
        fragments = re.sub(r"\bint\b", "int16_t", fragments)
        fragments = re.sub(r"\blong\b", "int32_t", fragments)
    return r"""
#include <stdint.h>
#include "GCodeFields.h"
#include "RMathBounds.h"
#include "UiSettingIncrement.h"
#ifdef __AVR__
static_assert(sizeof(int) == 2 && sizeof(long) == 4, "ATmega2560 ABI");
#endif
extern "C" {
    volatile float observedSpeed;
    // The isolated image otherwise has no initialized data. Keep a real
    // nonzero .data byte so avr-libc emits the startup copy symbols required
    // by the unchanged firmware Image loader; probe() still clears it.
    volatile uint8_t observedReports = 0xa5;
}
struct Com {
    static constexpr uint8_t tSpeedMultiply = 22;
    static int16_t reported;
    static void printFLN(uint8_t label, int16_t value) {
        if (label == tSpeedMultiply) ++observedReports;
        reported = value;
    }
};
int16_t Com::reported;
""" + fragments + r"""
extern "C" __attribute__((noinline, used, externally_visible))
uint32_t probe(int32_t request, uint8_t mode, int16_t initial) {
    Printer::feedrate = initial;
    Printer::feedrateMultiply = initial;
    Com::reported = -1;
    observedReports = 0;
    if (mode == 2) {
        panelEdit(int8_t(request));
    } else {
        GCode com{mode == 0 ? uint16_t(GCodeFields::SField) : uint16_t(0), request};
        GCodeCommands::dispatchM220(220, &com);
    }
    observedSpeed = Printer::requestedFeedrate();
    return uint32_t(uint16_t(Com::reported)) |
           (uint32_t(uint16_t(Printer::feedrateMultiplier())) << 16);
}
#ifdef __AVR__
int main() { return 0; }
#else
#include <stdio.h>
int main() {
    long request;
    int mode, initial;
    while (scanf("%ld %d %d", &request, &mode, &initial) == 3) {
        uint32_t result = probe(int32_t(request), uint8_t(mode), int16_t(initial));
        printf("%lu %.9g %u\n", (unsigned long)result, double(observedSpeed),
               unsigned(observedReports));
    }
}
#endif
"""


def cases():
    # Order the original failure first, followed by both narrowing and clamp
    # boundaries, every valid integer percent, missing S, and panel extremes.
    requests = [65536, -2147483648, -65537, -65536, -32769, -32768,
                -1, 0, 1, 24, 501, 32767, 32768, 65535, 65561, 2147483647]
    rows = [(v, 0, 100) for v in requests + list(range(25, 501))]
    rows += [(v, 1, initial) for v in (0, 65536, -2147483648)
             for initial in (25, 100, 500)]
    rows += [(increment, 2, initial) for initial in (25, 26, 100, 499, 500)
             for increment in (-128, -127, -1, 0, 1, 126, 127)]
    return rows


def verify(case, result, speed, reports):
    request, mode, initial = case
    desired = (100 if mode == 1 else initial + request if mode == 2 else request)
    expected = max(25, min(500, desired))
    observed = (result & 0xffff, result >> 16)
    assert observed == (expected, expected), (case, "reported/published", observed, expected)
    # The fixture starts with a 100% reference speed of 100 mm/s, so the
    # coupled Printer speed should equal the factor, to binary32 rounding.
    assert math.isclose(speed, expected, rel_tol=2e-6), (case, speed, expected)
    assert reports == 1, (case, reports)


def host_model(source, work, rows):
    cpp, exe = work / "host.cpp", work / "host"
    cpp.write_text(generated(source, True), encoding="utf-8")
    subprocess.run([os.environ.get("CXX", "c++"), "-std=c++11", "-O2",
                    "-Wall", "-Wextra", "-Werror", "-I", str(source),
                    str(cpp), "-o", str(exe)], check=True)
    data = "".join("%d %d %d\n" % row for row in rows)
    output = subprocess.check_output([str(exe)], input=data, text=True).splitlines()
    assert len(output) == len(rows)
    for case, line in zip(rows, output):
        result, speed, reports = line.split()
        verify(case, int(result), float(speed), int(reports))
    print("M220 actual-source AVR-width host model: %d cases PASS" % len(rows))


def avr_probe(source, work, rows, cli):
    props = subprocess.check_output(
        [cli, "compile", "--fqbn", "arduino:avr:mega:cpu=atmega2560",
         "--build-path", str(work / "props"), "--show-properties=expanded",
         str(source)], text=True, cwd=work)
    compiler = Path(next(line.split("=", 1)[1] for line in props.splitlines()
                         if line.startswith("compiler.path=")))
    def tool(name):
        return str(compiler / (name + (".exe" if os.name == "nt" else "")))
    cpp, elf, ihex = (work / name for name in ("avr.cpp", "probe.elf", "probe.hex"))
    cpp.write_text(generated(source, False), encoding="utf-8")
    subprocess.run([tool("avr-g++"), "-mmcu=atmega2560", "-std=gnu++11", "-Os",
                    "-Wall", "-Wextra", "-Werror", "-I", str(source),
                    str(cpp), "-o", str(elf)], check=True, cwd=work)
    subprocess.run([tool("avr-objcopy"), "-O", "ihex", "-R", ".eeprom",
                    str(elf), str(ihex)], check=True)
    # The existing CPU interpreter expects the standard evidence member
    # names. This is only an isolated probe image, not a firmware artifact.
    archive = work / "probe.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("RF1000/symbols.txt", subprocess.check_output(
            [tool("avr-nm"), "-a", "-S", "-n", "-C", str(elf)]))
        z.writestr("RF1000/disassembly.txt", subprocess.check_output(
            [tool("avr-objdump"), "-d", "-C", "-z", str(elf)]))
        z.write(ihex, "RF1000/build/Repetier.ino.hex")
    sys.path.insert(0, str(ROOT / "tools/avr-motion-diagnostics"))
    from linked_motion import Image, CPU
    img = Image(archive, "RF1000")
    for case in rows:
        request, mode, initial = case
        cpu = CPU(img)
        assert cpu.symget("observedReports") == 0xa5, "real linked .data initialization"
        # AVR GCC fixed-argument ABI: int32_t r22..25, uint8_t r20,
        # int16_t r18..19. A fresh CPU receives the exact same linked probe.
        cpu.r[22:26] = struct.pack("<i", request)
        cpu.r[20] = mode
        cpu.setpair(18, initial)
        result = cpu.run(img.symbols["probe"], limit=10000)
        speed = struct.unpack("<f", cpu.mem[img.addr("observedSpeed"):
                                           img.addr("observedSpeed") + 4])[0]
        verify(case, result, speed, cpu.symget("observedReports"))
        assert cpu.r[1] == 0 and not cpu.edges
    print("M220 actual AVR-compiled instructions: %d cases PASS" % len(rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "Repetier")
    parser.add_argument("--host-only", action="store_true")
    args = parser.parse_args()
    source = args.source.resolve()
    rows = cases()
    with tempfile.TemporaryDirectory(prefix="rfx-m220-") as directory:
        work = Path(directory)
        host_model(source, work, rows)
        cli = shutil.which("arduino-cli")
        if not args.host_only and cli:
            avr_probe(source, work, rows, cli)
        elif os.environ.get("GITHUB_ACTIONS") == "true":
            raise RuntimeError("The M220 AVR instruction probe is mandatory in hosted CI")
        else:
            print("Local AVR instruction probe skipped (no Arduino CLI or host-only)")


if __name__ == "__main__":
    main()
