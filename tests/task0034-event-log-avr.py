#!/usr/bin/env python3
"""Standalone link probe of actual external history service, TWI and USART.

Never flash this probe. It does not execute on hardware, model the scheduler,
or qualify the linked firmware. The retired internal byte-writer proof remains
in Git history. Check direct register instructions and named functions; this
is not an exhaustive indirect-address/call-graph analysis of the firmware.
"""
from pathlib import Path
import json
import os
import re
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
# Non-LTO deliberately: transport entry points remain visible, and dead
# wait()/finishActive() sections must be collected without a millis provider.
PROFILES = (
    ("RF1000", ("-DMOTHERBOARD=DEVICE_TYPE_RF1000",), 2),
    ("RF2000", ("-DMOTHERBOARD=DEVICE_TYPE_RF2000",), 3),
    ("RF2000v2", ("-DMOTHERBOARD=DEVICE_TYPE_RF2000v2",), 3),
    ("RF2000-X44", ("-DMOTHERBOARD=DEVICE_TYPE_RF2000", "-DNUM_EXTRUDER=1",
                    "-DEXT0_EXTRUDER_COOLER_PIN=X44_PIN"), 2),
)
SOURCE = r'''
#include <avr/io.h>
#include "BoardConfiguration.h"
#include "EventLogService.h"
#include "EventLogMedia.h"
#include "ThermalEmergencyReport.h"
#include "UsbSerial.h"
static constexpr uint8_t heaters = NUM_EXTRUDER + 1;
static_assert(heaters == EXPECTED_HEATERS, "probe board heater geometry");
static_assert(EventLogPage::slots == 256 && EventLogPage::regionBytes == 16384,
              "external diagnostic geometry");
using ThermalEmergency::Cause;
using ThermalEmergency::Evidence;
struct ProbeSink {
    bool tryWriteSpan(const char* bytes, uint8_t count) {
        return UsbSerial::tryWriteSpan(bytes, count);
    }
};
static ProbeSink sink;
static ThermalEmergency::Ledger<heaters> ledger;
static EventLog::Service<heaters,ThermalEmergency::ReportLine,Cause,ProbeSink> history(sink);
static EventLog::DiagnosticMedia media(history.media());
// Only the volatile probe inputs and synthetic visit clock are artificial.
// Neither a clock implementation nor a dummy EEPROM is linked.
volatile uint8_t input, reason, channel;
volatile float temperature;
volatile uint8_t observed;
extern "C" __attribute__((noinline,used)) void probeVisit(uint32_t now) {
    const uint8_t flags = input;
    if (flags & 1) {
        Evidence e{};
        e.measuredC = temperature;
        e.uptimeMs = now;
        e.valid = Evidence::Measured | Evidence::Uptime;
        ledger.record(channel, Cause(reason), e);
    }
    if (flags & 2) history.submitScan(ledger, ScanAbort(reason),
        flags & 4 ? EventLog::ScanContext::ZOffset : EventLog::ScanContext::HeatBed, now);
    if (flags & 8) history.requestHistory();
    if (flags & 16) media.cancel();
    history.service(ledger);
    media.service(now, (flags & 32) == 0);
    EventLogPage::Record r;
    observed = uint8_t(history.writer().latest(r) ? r.count : 0) ^
               uint8_t(media.fault()) ^ uint8_t(history.logFailed()) ^
               uint8_t(media.excludesDispatch());
#ifdef CU066_NEGATIVE_INTERNAL_BYTE_WRITE
    // Unexecuted negative link control; old byte launch pair must be rejected.
    asm volatile("sbi 0x1f, 2\n\tsbi 0x1f, 1" ::: "memory");
#endif
}
int main() {
    TwiTransfer::beginBus();
    UsbSerial::begin();
    uint32_t now = 0;
    for (;;) probeVisit(now++);
}
'''

# Parse only executable instructions covered by a .text function symbol.
# PSTR data can share .text; do not treat bytes in those objects as opcodes.
FUNCTION = re.compile(r"^[ \t]*([0-9a-f]+)[ \t]+[\w! ]*\bF[ \t]+\.text[ \t]+([0-9a-f]+)[ \t]+([^\r\n]+)$", re.M | re.I)
INSTRUCTION = re.compile(r"^[ \t]*([0-9a-f]+):[ \t]+(?:[0-9a-f]{2}[ \t]+)+([a-z][a-z0-9.]*)[ \t]*([^\r\n]*)$", re.M | re.I)
OLD_FUNCTION = re.compile(r"\b(?:AvrStore|ThermalCapture|EventLog::Ring)\b|\beeprom_[A-Za-z0-9_]+\b|TwiTransfer::(?:wait|finishActive)\(")
REQUIRED = ("probeVisit", "TwiTransfer::beginBus()", "TwiTransfer::service(",
            "TwiTransfer::writeBuffer(", "TwiTransfer::readBuffer(",
            "TwiTransfer::probe(", "TwiTransfer::cancel()", "UsbSerial::tryWriteSpan(")


def function_ranges(symbols):
    return [(int(a, 16), int(a, 16) + int(n, 16), re.sub(r"^\.(?:hidden|protected) ", "", name))
            for a, n, name in FUNCTION.findall(symbols) if int(n, 16)]


def register_accesses(ranges, disassembly):
    ee, twi, instructions = [], set(), 0
    for a, opcode, operands in INSTRUCTION.findall(disassembly):
        address = int(a, 16)
        if not any(start <= address < end for start, end, _ in ranges):
            continue
        opcode = opcode.lower()
        args = operands.split(';', 1)[0].strip().lower().split(',')
        args = [v.strip() for v in args]
        instructions += 1
        # AVR I/O 0x1f..0x22 = EECR/EEDR/EEARL/EEARH; data-space +0x20.
        if opcode in ("sbi", "cbi", "sbic", "sbis", "out", "in", "sts", "lds"):
            index = 1 if opcode in ("in", "lds") else 0
            try:
                register = int(args[index], 0)
            except (ValueError, IndexError):
                continue
            if opcode in ("sts", "lds"):
                if 0x3f <= register <= 0x42:
                    ee.append((a, opcode, register))
                if opcode == "sts" and register in (0xb8, 0xb9, 0xbb, 0xbc):
                    twi.add(register)
            elif 0x1f <= register <= 0x22:
                ee.append((a, opcode, register))
    return ee, twi, instructions


def audit(symbols, disassembly):
    ranges = function_ranges(symbols)
    assert ranges, "no .text functions found"
    names = [name for _, _, name in ranges]
    for name in REQUIRED:
        assert any(n.startswith(name) for n in names), "missing live entry: " + name
    old = [n for n in names if OLD_FUNCTION.search(n)]
    assert not old, "retired/blocking function: " + repr(old)
    ee, twi, instructions = register_accesses(ranges, disassembly)
    assert instructions, "no executable instructions found"
    assert not ee, "internal EEPROM register access: " + repr(ee)
    assert twi == {0xb8, 0xb9, 0xbb, 0xbc}, "missing real TWI register writes: " + repr(twi)
    return {"function_ranges": len(ranges), "instructions": instructions,
            "twi_write_addresses": sorted(twi), "internal_eeprom_direct_accesses": 0}


def self_test():
    # Independent AVR register-map literals; exercise actual objdump grammar
    # and reject regressions in the audit before probing the toolchain.
    sym = "\n".join(f"{0x100+i*0x20:08x} g     F .text 00000020 {n}" for i, n in enumerate(REQUIRED))
    dis = "\n".join(f" {0x100+i*4:x}: 80 93 {r:02x} 00  sts 0x00{r:02X}, r24 ; 0x8000{r:02x}"
                    for i, r in enumerate((0xb8, 0xb9, 0xbb, 0xbc)))
    # Uncovered flash string data is not an executable internal launch.
    dis += "\n 300: fa 9a sbi 0x1f, 2\n"
    assert audit(sym, dis)["instructions"] == 4
    negatives = ((sym, dis + "\n 110: fa 9a sbi 0x1f, 2\n 112: f9 9a sbi 0x1f, 1"),
                 (sym, dis + "\n 110: 80 93 3f 00 sts 0x003f, r24"),
                 (sym, dis + "\n 110: 8f bb out 0x1f, r24"),
                 (sym + "\n 300 g F .text 00000010 eeprom_update_byte", dis),
                 (sym + "\n 300 g F .text 00000010 TwiTransfer::wait()", dis),
                 (sym.replace("TwiTransfer::readBuffer(", "wrongRead("), dis),
                 (sym, dis.replace("sts 0x00BC", "sts 0x00BD")))
    for symbols, dump in negatives:
        try:
            audit(symbols, dump)
        except AssertionError:
            pass
        else:
            raise AssertionError("audit accepted a negative witness")
    print("Standalone link-audit parser: 1 positive, 7 negative witnesses PASS", flush=True)


def main():
    self_test()
    cli = shutil.which("arduino-cli")
    if not cli:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            raise RuntimeError("Hosted Arduino AVR toolchain must be installed before replays")
        print("Optional local AVR probe skipped; mandatory on GitHub Actions")
        return
    with tempfile.TemporaryDirectory() as props_dir:
        props = subprocess.check_output([cli, "compile", "--fqbn", "arduino:avr:mega:cpu=atmega2560",
                                         "--build-path", str(Path(props_dir)/"build"),
                                         "--show-properties=expanded", str(root/"Repetier")],
                                        text=True, cwd=props_dir)
    bindir = Path(dict(s.split("=", 1) for s in props.splitlines() if "=" in s)["compiler.path"])
    def tool(name):
        return str(bindir/(name + (".exe" if os.name == "nt" else "")))
    with tempfile.TemporaryDirectory() as temp:
        for profile, defines, heaters in PROFILES:
            for negative in ((False, True) if profile == "RF1000" else (False,)):
                d = Path(temp)/(profile + ("-negative" if negative else ""))
                d.mkdir()
                cpp = d/"probe.cpp"
                cpp.write_text(SOURCE)
                elf = d/"probe.elf"
                flags = ["-mmcu=atmega2560", "-DF_CPU=16000000UL", "-std=gnu++11", "-Os",
                         "-Wall", "-Wextra", "-Werror", "-fstack-usage", "-ffunction-sections",
                         "-fdata-sections", "-fno-exceptions", "-fno-threadsafe-statics",
                         "-I", str(root/"Repetier"), *defines, f"-DEXPECTED_HEATERS={heaters}"]
                if negative:
                    flags.append("-DCU066_NEGATIVE_INTERNAL_BYTE_WRITE")
                objects = []
                for src in (cpp, root/"Repetier/TwiTransfer.cpp", root/"Repetier/UsbSerial.cpp"):
                    obj = d/(src.stem + ".o")
                    subprocess.run([tool("avr-g++"), *flags, "-c", str(src), "-o", str(obj)], check=True, cwd=d)
                    objects.append(str(obj))
                subprocess.run([tool("avr-g++"), "-mmcu=atmega2560", "-Wl,--gc-sections", *objects,
                                "-o", str(elf)], check=True, cwd=d)
                symbols = subprocess.check_output([tool("avr-objdump"), "-t", "-C", str(elf)], text=True)
                dump = subprocess.check_output([tool("avr-objdump"), "-d", "-C", str(elf)], text=True)
                if negative:
                    try:
                        audit(symbols, dump)
                    except AssertionError as error:
                        assert str(error).startswith("internal EEPROM register access:"), error
                        print("Linked old internal launch negative rejected", flush=True)
                    else:
                        raise AssertionError("linked internal launch was not detected")
                    continue
                print(json.dumps({"profile": profile, "heaters": heaters, **audit(symbols, dump)}), flush=True)
                print(subprocess.check_output([tool("avr-size"), "-A", str(elf)], text=True))
                print(subprocess.check_output([tool("avr-nm"), "-S", "--size-sort", "-C", str(elf)], text=True))
                stack = sorted(d.glob("*.su"))
                assert stack and all(p.stat().st_size for p in stack), "missing local stack-usage report"
                for f in stack:
                    print(f.name + "\n" + f.read_text())
                print("Standalone actual-source external diagnostic/TWI/USART link audit PASS", flush=True)


if __name__ == "__main__":
    main()
