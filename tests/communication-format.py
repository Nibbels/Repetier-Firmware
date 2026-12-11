#!/usr/bin/env python3
"""Golden output replay of Com numeric formatting, with a byte-capture HAL.

The host replay maps AVR int parameters to int16_t to preserve overload
resolution. It captures output bytes using the host's floating-point ABI.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory


def communication_inventory(firmware, header):
    """Report consumers in all tracked conditional board/profile code and maintained tests."""
    root = firmware.parent
    names = sorted(set(re.findall(r"FSTRINGVAR\((\w+)\)", header))
                   | {"printSharpLine"})
    maintained = ["Repetier", "tests", "tools", ".github", "flash_arduino.sh",
                  ":(exclude)tests/communication-format.py"]
    scopes = maintained + [":(exclude)Repetier/Communication.h",
                           ":(exclude)Repetier/Communication.cpp"]
    retired = (
        "tDebug",
        "tNewline",
        "tResend",
        "tEcho",
        "tOkSpace",
        "tMissingChecksum",
        "tI",
        "tJ",
        "tR",
        "tExpectedLine",
        "tGot",
        "tFreeRAM",
        "tSlash",
        "tSpaceXColon",
        "tComma",
        "tYColon",
        "tZColon",
        "tE0Colon",
        "tE1Colon",
        "tXYJerkColon",
        "tZJerkColon",
        "tEEPROMUpdated",
        "tscanHeatBed",
        "tConfigStoredEEPROM",
        "tConfigLoadedEEPROM",
        "tEPRConfigResetDefaults",
        "tEPRProtocolChanged",
        "tHeaterDecoupledWarning",
        "tFatal",
        "tMS1MS2Pins",
        "tSetOutputSpace",
        "tSpaceToSpace",
        "tMTEMPColon",
        "tPIDAutotuneStart",
        "tAPIDKu",
        "tAPIDTu",
        "tAPIDKp",
        "tAPIDKi",
        "tAPIDKd",
        "tAPIDFailedHigh",
        "tAPIDFailedTimeout",
        "tAPIDFinished",
        "printArrayFLN",
    )
    for scope in ("Repetier", "tests", "tools", ".github"):
        if not subprocess.check_output(["git", "ls-files", "--", scope], cwd=root):
            raise RuntimeError("Missing maintained scope: " + scope)
    def grep(pattern, whole_word=False, paths=scopes):
        cmd = ["git", "grep", "-nI", "-E"]
        if whole_word:
            cmd.append("-w")
        result = subprocess.run([*cmd, pattern, "--", *paths], cwd=root,
                                text=True, encoding="utf-8", errors="replace",
                                capture_output=True)
        if result.returncode not in (0, 1):
            raise RuntimeError(result.stderr)
        return result.stdout.splitlines()
    stale = grep("(" + "|".join(retired) + ")", True, maintained)
    # Exact immutable historical research scripts, NOT current firmware
    # consumers.  Two preflights enforce their own old source SHA; the old
    # parser benchmark assumes synchronous ACK and is reproduced at its
    # historical checkout (see CU-003 task record).  Check the worktree
    # blob, not merely its pathname; any edit must be reclassified.
    historical = {
        "tools/task0032/parser-avr-bench.py": ("71597b0f756e33479bb09eabe858a115adf38c47", 1),
        "tools/task0032/resend-stream-preflight.py": ("1d7d51d67d343250be4e3d32f32531f2f0037b25", 2),
        "tools/task0032/small-cleanup-preflight.py": ("cb971458d2ffd9d7992d85f7ff6092b58114c090", 2),
    }
    historical_hits = {path: [] for path in historical}
    unexpected = []
    for line in stale:
        path = line.split(":", 1)[0]
        if path in historical:
            historical_hits[path].append(line)
        else:
            unexpected.append(line)
    for path, (blob, count) in historical.items():
        matches = historical_hits[path]
        if not matches:
            continue
        actual = subprocess.check_output(
            ["git", "hash-object", "--no-filters", path], cwd=root,
            text=True).strip()
        if actual != blob or len(matches) != count:
            unexpected.extend(matches)
        else:
            print("CU-003 immutable historical reference:", path, blob, count)
    if unexpected:
        raise AssertionError("Retired communication references:\n" + "\n".join(unexpected))
    print("CU-003 retired identifiers absent from live sources:", len(retired))
    # Independent byte/call oracle for PID messages moved to their only owner.
    control = (firmware / "TemperatureControl.cpp").read_text(encoding="utf-8")
    expected = (
        "Com::printInfoFLN(PSTR(\"PID autotune started\"));",
        "Com::printF(PSTR(\" Ku: \"), ku);",
        "Com::printFLN(PSTR(\" Tu: \"), tu);",
        "Com::printFLN(PSTR(\" Kp: \"), kp);",
        "Com::printFLN(PSTR(\" Ki: \"), ki);",
        "Com::printFLN(PSTR(\" Kd: \"), kd);",
        "Com::printErrorFLN(PSTR(\"PID autotune failed: temperature too high\"));",
        "Com::printErrorFLN(PSTR(\"PID autotune failed: timeout\"));",
        "Com::printInfoFLN(PSTR(\"PID autotune finished; values not saved\"));",
    )
    for call in expected:
        if control.count(call) != 1:
            raise AssertionError("Changed PID output call: " + call)
    print("CU-003 PID output calls unchanged:", len(expected))
    hits = {name: set() for name in names}
    pattern = r"\b(" + "|".join(names) + r")\b"
    for line in grep("(" + "|".join(names) + ")", True):
        for name in re.findall(pattern, line.split(":", 2)[-1]):
            hits[name].add(line.split(":", 2)[0])
    for name in names:
        print("CU-003", name, " ".join(sorted(hits[name])) or "(no external tokens)")
    for line in grep(r"Com[[:space:]]*::.*##|##.*Com[[:space:]]*::|FSTRING(VAR|VALUE).*##|##.*FSTRING(VAR|VALUE)"):
        print("CU-003 generated-name review:", line)
    print("CU-003 inventory:", len(names), "identifiers")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ubsan', action='store_true', help='detect signed overflow in the formatter')
    args = parser.parse_args()
    firmware = Path(__file__).resolve().parent.parent / 'Repetier'
    source = (firmware / 'Communication.cpp').read_text(encoding='utf-8')
    header = (firmware / 'Communication.h').read_text(encoding='utf-8')
    communication_inventory(firmware, header)
    # Take the two adjacent RAW field calls from the actual report.
    # The byte oracle is independent of the production ADC constants.
    commands = (firmware / 'Commands.cpp').read_text(encoding='utf-8')
    raw_fields = re.findall(
        r"(?m)^[ \t]*(Com::printF\(Com::tSpaceRaw, \(int\)(?:NUM_EXTRUDER|i)\);)\n"
        r"[ \t]*(Com::printF\(Com::tColon, [^;\n]+(?:heatedBedController|tool)\.currentTemperature\);)",
        commands)
    assert len(raw_fields) == 2, raw_fields
    assert "NUM_EXTRUDER" in raw_fields[0][0] and "heatedBedController." in raw_fields[0][1]
    assert "(int)i" in raw_fields[1][0] and "tool." in raw_fields[1][1]
    # Keep the AVR int overloads distinct on a host where int32_t is int.
    header = header.replace('#include "HAL.h"\n', '').replace('int value)', 'int16_t value)')
    methods = source[source.index('void Com::config('):].replace('int value)', 'int16_t value)')
    # Keep the actual board-dependent label branch. Collecting its two
    # definitions as unconditional literals would define tEPRFET3Mode twice.
    conditional_start = source.index('#if X45_IS_CASE_FAN\nFSTRINGVALUE(Com::tEPRFET3Mode,')
    conditional_end = source.index('#endif', conditional_start) + len('#endif')
    conditional_constants = source[conditional_start:conditional_end]
    ordinary_constants = source[:conditional_start] + source[conditional_end:]
    constants = '\n'.join(re.findall(r'^FSTRINGVALUE\(Com::t\w+, "(?:[^"\\]|\\.)*"\)', ordinary_constants, re.M))
    constants += '\n' + conditional_constants
    harness = r'''
#include "DecimalDigits.h"
#include "TemperatureAdcDomain.h"
#include <type_traits>
static_assert(std::is_same<decltype(TemperatureAdcDomain::RailMax), const int>::value,
              "Preserve signed AVR int RAW inversion");
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <string>
using std::isnan;
using std::isinf;
static std::string output;
struct HAL {
    static char readFlashByte(const char* p) { return *p; }
    static void serialWriteByte(char c) { output += c; }
};
#define PROGMEM
#define FSTRINGPARAM(name) const char* name
#define FSTRINGVAR(name) static const char name[];
#define FSTRINGVALUE(name, value) const char name[] = value;
#define PSTR(value) value
#define NUM_EXTRUDER 2
#include "communication-host.h"
#include "communication-methods.inc"
static void expect(const char* label, const std::string& wanted) {
    if (output != wanted) {
        std::cerr << label << ": expected [" << wanted << "] got [" << output << "]\n";
        std::exit(1);
    }
    output.clear();
}
// Reference the old host float arithmetic (including its rounding loop)
// independently of the shared production digit extraction.
// The shipping decimal separator is always a point.
static std::string legacyFloat(float number, uint8_t digits) {
    std::string result;
    if (number < 0) { result += '-'; number = -number; }
    float rounding = 0.5;
    for (uint8_t i = 0; i < digits; ++i) rounding *= 0.1;
    number += rounding;
    const unsigned long integer = (unsigned long)number;
    result += std::to_string(integer);
    float remainder = number - float(integer);
    if (digits) result += '.';
    while (digits--) {
        remainder *= 10.0;
        const int digit = int(remainder);
        result += std::to_string(digit);
        remainder -= digit;
    }
    return result;
}
int main() {

    // Actual report calls and formatter, independent signed byte oracle.
    // Includes non-publishable 4093..4095: no accidental unsigned inversion.
    struct { int16_t currentTemperature; } heatedBedController, tool;
    for (int raw=0; raw<4096; ++raw) {
        heatedBedController.currentTemperature=int16_t(raw);
        tool.currentTemperature=int16_t(raw);
        #include "adc-raw-bed.inc"
        expect("bed RAW", " RAW2:"+std::to_string(4092-raw));
        for (int i=0; i<NUM_EXTRUDER; ++i) {
            #include "adc-raw-tool.inc"
            expect("tool RAW", " RAW"+std::to_string(i)+":"+std::to_string(4092-raw));
        }
    }
    Com::print(int32_t(0)); expect("zero", "0");
    Com::print(int32_t(-17)); expect("negative", "-17");
    Com::print(std::numeric_limits<int32_t>::max()); expect("signed max", "2147483647");
    Com::print(std::numeric_limits<int32_t>::min()); expect("signed min", "-2147483648");
    Com::printNumber(std::numeric_limits<uint32_t>::max()); expect("unsigned max", "4294967295");
    for (uint32_t value = 0; value <= UINT16_MAX; ++value) {
        Com::printNumber(value);
        expect("16-bit decimal", std::to_string(value));
    }
    uint32_t value = 0x00320000;
    for (unsigned i = 0; i < 20000; ++i) {
        value = value * 1664525u + 1013904223u;
        Com::printNumber(value);
        expect("32-bit decimal", std::to_string(value));
    }
    Com::printNumber(1000000000u); expect("powers of ten", "1000000000");
    for (unsigned i = 0; i < 20000; ++i) {
        value = value * 1664525u + 1013904223u;
        float number = (int32_t(value % 2000001u) - 1000000) / 10000.0f;
        const uint8_t digits = i % 9;
        Com::printFloat(number, digits);
        expect("legacy fractional output", legacyFloat(number, digits));
    }
    Com::printFloat(1.999f, 2); expect("rounding carry", "2.00");
    Com::printFloat(-1.25f, 2); expect("negative float", "-1.25");
    // Preserve observed legacy host rounding; AVR float evaluation must be checked separately.
    Com::printFloat(0.125f, 2); expect("legacy halfway rounding", "0.12");
    Com::printFloat(1.5f, 0); expect("zero decimals", "2");
    Com::printFloat(-0.0f, 2); expect("negative zero", "0.00");
    Com::printFloat(std::numeric_limits<float>::quiet_NaN(), 2); expect("NaN", "NAN");
    Com::printFloat(std::numeric_limits<float>::infinity(), 2); expect("Inf", "INF");
    Com::printFloat(-std::numeric_limits<float>::infinity(), 2); expect("negative Inf", "INF");
    Com::printF("N:", int32_t(-12)); expect("signed prefix", "N:-12");
    Com::printF("N:", std::numeric_limits<int16_t>::min()); expect("16-bit signed prefix", "N:-32768");
    Com::printFLN("N:", std::numeric_limits<int16_t>::max()); expect("16-bit signed line", "N:32767\r\n");
    Com::printFLN("N:", std::numeric_limits<int32_t>::min()); expect("32-bit signed line", "N:-2147483648\r\n");
    Com::printFLN("U:", std::numeric_limits<uint32_t>::max()); expect("unsigned line", "U:4294967295\r\n");
    Com::printFLN("F:", 1.25f, 2); expect("float line", "F:1.25\r\n");
    Com::printErrorFLN("bad"); expect("error", "Error:bad\r\n");
    Com::printInfoFLN("ok"); expect("info", "Info:ok\r\n");
    Com::config("V:", int16_t(-17)); expect("config 16-bit signed", "Config:V:-17\r\n");
    Com::config("V:", uint32_t(17)); expect("config unsigned", "Config:V:17\r\n");
    Com::config("V:", 1.25f, 2); expect("config float", "Config:V:1.25\r\n");
    Com::printSharpLine(); expect("sharp line", std::string(70, '#') + "\r\n");
    std::cout << "communication golden output passed\n";
}
'''
    with TemporaryDirectory(prefix='rfx-communication-') as directory:
        build = Path(directory)
        (build / 'communication-host.h').write_text(header, encoding='utf-8')
        (build / 'communication-methods.inc').write_text(constants + '\n' + methods, encoding='utf-8')
        (build / 'adc-raw-bed.inc').write_text('\n'.join(raw_fields[0]), encoding='utf-8')
        (build / 'adc-raw-tool.inc').write_text('\n'.join(raw_fields[1]), encoding='utf-8')
        (build / 'replay.cpp').write_text(harness, encoding='utf-8')
        executable = build / 'replay'
        flags = ['-fsanitize=undefined', '-fno-sanitize-recover=undefined'] if args.ubsan else []
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror', '-I', str(firmware), *flags, str(build / 'replay.cpp'), '-o', str(executable)], check=True)
        subprocess.run([str(executable)], check=True, timeout=10)


if __name__ == '__main__':
    main()
