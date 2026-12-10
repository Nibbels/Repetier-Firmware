#!/usr/bin/env python3
"""Actual diagnostic foreground binding, counted page service and V3 TWI.
Mock MMIO/EEPROM, TX acceptance and unrelated machine services/terminal owners;
not a firmware build, physical device, real RX retirement or elapsed-time test.
"""
from pathlib import Path
import os
import re
import subprocess
import tempfile
import shutil

root = Path(__file__).resolve().parents[1]
fw = root / 'Repetier'
source = (fw / 'EepromZoneAvr.cpp').read_text()
binding = source[source.index('namespace DiagnosticHistory {'):]
commands = (fw / 'Commands.cpp').read_text()
loop = commands[commands.index('void Commands::commandLoop() {'):commands.index('} // commandLoop')]
# Retain the old three mutually exclusive outer service sites, with explicit
# terminal admission. No nested wait is authorized to run the diagnostic owner.
call = r'DiagnosticHistory::service\((?:true)?\);'
assert len(re.findall(call, commands)) == len(re.findall(call, loop)) == 3
assert loop.count('DiagnosticHistory::service(true);\n        return;') == 1
assert loop.count('DiagnosticHistory::service();\n        return;') == 1
assert 'if (!blocked && Printer::printJob.outputRequested()) {\n        Printer::printJob.servicePendingOutput(HAL::timeInMilliseconds());\n        DiagnosticHistory::service();\n        return;' in loop
assert loop.rstrip().endswith('DiagnosticHistory::service();')
assert commands.count('DiagnosticHistory::continueActive();') == 1
assert loop.index('if(DiagnosticHistory::activeUnit())') < loop.index('Commands::executeGCode(code);')
assert 'case DiagnosticHistory::ReadCommand: return DiagnosticHistory::request();' in (fw / 'GCodeCommands.cpp').read_text()
receiver = (fw / 'GCodeInput.cpp').read_text()
assert 'command.M==DiagnosticHistory::ReadCommand' in receiver
assert receiver.index('DiagnosticHistory::request();') < receiver.index('if (command.hasM()) {', receiver.index('DiagnosticHistory::request();'))
assert 'DiagnosticHistory::recordScan(reason,DiagnosticHistory::ScanKind::HeatBed);' in (fw / 'HeatBedScan.cpp').read_text()
assert 'DiagnosticHistory::recordScan(reason,DiagnosticHistory::ScanKind::ZOffset);' in (fw / 'ZOffsetScan.cpp').read_text()
assert 'DiagnosticHistory::recordScan(ScanAbort::MissingMesh, DiagnosticHistory::ScanKind::ZOffset);' in (fw / 'ZOffsetScan.cpp').read_text()
assert 'AvrStore<' not in binding and 'logMayAccess' not in source

stubs = {
    'AvrClock.h': '#pragma once\n#include <stdint.h>\nuint32_t millis();\n',
    'BoardConfiguration.h': '#pragma once\n#define TWI_SDA_PIN 20\n#define TWI_SCL_PIN 21\n#define F_CPU 16000000UL\n',
    'FastIO.h': '#pragma once\nnamespace Gpio { template<int> struct Pin { static void setInput() {} static void high() {} }; }\n',
    'util/twi.h': '''#pragma once
#include <stdint.h>
extern uint8_t TWCR, TWDR, TWSR, TWBR;
#define _BV(n) (1u << (n))
#define TWINT 7
#define TWEA 6
#define TWSTA 5
#define TWSTO 4
#define TWEN 2
#define TW_STATUS (TWSR & 0xf8u)
#define TW_START 0x08
#define TW_REP_START 0x10
#define TW_MT_SLA_ACK 0x18
#define TW_MT_SLA_NACK 0x20
#define TW_MT_DATA_ACK 0x28
#define TW_MT_DATA_NACK 0x30
#define TW_MT_ARB_LOST 0x38
#define TW_MR_SLA_ACK 0x40
#define TW_MR_SLA_NACK 0x48
#define TW_MR_DATA_ACK 0x50
#define TW_MR_DATA_NACK 0x58
''',
}
with tempfile.TemporaryDirectory() as d:
    tmp = Path(d)
    (tmp / 'binding.inc').write_text(binding)
    # CU053 adds unrelated WaitOwner definitions before waitForMotion.
    # End at the actual periodic dispatcher, not at the following function.
    start = commands.index('bool Commands::panelJogEntryAllowed()')
    end_marker = '} // checkForPeriodicalActions'
    assert commands.count(end_marker) == 1
    end = commands.index(end_marker, start) + len(end_marker)
    extracted = commands[start:end] + '\n'
    assert extracted.count('Printer::strainGauge.settleTerminalTransfer();') == 1
    assert 'MachineInactivity::WaitOwner::' not in extracted
    (tmp / 'commands.inc').write_text(extracted)
    # Copy the exact transport translation unit and header away from the
    # Arduino board headers, not a reimplementation of its state machine.
    for name in ('TwiTransfer.h', 'TwiTransfer.cpp'):
        shutil.copyfile(fw / name, tmp / name)
    for name, value in stubs.items():
        path = tmp / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)
    for n in (2, 3):
        exe = tmp / 'composed'
        subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=undefined', '-fno-sanitize-recover=all',
                        f'-DNUM_TEMPERATURE_LOOPS={n}', f'-DNUM_EXTRUDER={n-1}', '-I'+str(tmp), '-I'+str(fw),
                        str(root / 'tests/cu066-composed-replay.cpp'), str(tmp / 'TwiTransfer.cpp'), '-o', str(exe)], check=True)
        subprocess.run([str(exe)], check=True, timeout=30)
