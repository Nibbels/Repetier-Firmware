"""Task0043: compare actual gauge/probe/terminal consumers at 8/2/1+spare.

No production modification. Only the private header capacity is changed;
publication field-store ordering is a directed host fixture, not AVR timing.
"""
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory


def replace(source, old, new):
    assert source.count(old) == 1, old
    return source.replace(old, new, 1)


def publication_overlay(gauge):
    source = replace(gauge, '    history_[next] = {startedAt_, now, ++sequence_, static_cast<int16_t>(raw)};',
                     '    history_[next].startedAtMs = startedAt_; check(*this);\n'
                     '    history_[next].readAtMs = now; check(*this);\n'
                     '    history_[next].sequence = ++sequence_; check(*this);\n'
                     '    history_[next].rawDigits = static_cast<int16_t>(raw); check(*this);')
    source = replace(source, '    const uint8_t size = historySize_;\n    InterruptProtectedBlock lock;\n    historyNext_ = next;',
                     '    const uint8_t size = historySize_;\n    check(*this);\n    InterruptProtectedBlock lock;\n    assert(!interruptsEnabled);\n    historyNext_ = next;')
    return source


def main():
    tests = Path(__file__).resolve().parent
    fw = tests.parent / 'Repetier'
    gauge = (fw / 'StrainGauge.cpp').read_text()
    gauge = gauge[gauge.index('namespace {'):]
    twi = (fw / 'TwiTransfer.cpp').read_text()
    twi = twi[twi.index('namespace {'):]
    probe = (fw / 'ScanProbe.cpp').read_text()
    probe = probe[probe.index('namespace Calibration {'):probe.index('// Scan phases own')] + '\n}\n'
    header = (fw / 'StrainGauge.h').read_text()
    base = []
    with TemporaryDirectory(prefix='rfx-task0043-history-') as tmp:
        build = Path(tmp)
        private = build / 'Repetier'
        shutil.copytree(fw, private)
        for name, value in (('publication.inc', publication_overlay(gauge)), ('gauge.inc', gauge),
                            ('twi.inc', twi), ('probe.inc', probe)):
            (build / name).write_text(value)
        def compile_run(name, source, args, opt='-O2'):
            executable = build / name
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', opt, '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=undefined', '-fno-sanitize-recover=all', '-I', str(build), '-I', str(private),
                            str(source), '-o', str(executable)], check=True)
            return [subprocess.check_output([str(executable), *a], timeout=30) for a in args]
        for capacity in (8, 2, 1):
            candidate = replace(header, '    static constexpr uint8_t historyCapacity = 8;',
                                f'    static constexpr uint8_t historyCapacity = {capacity};')
            (private / 'StrainGauge.h').write_text(candidate)
            result = compile_run('publication', tests / 'task0043-history-publication.cpp', [()])[0]
            print(result.decode(), end='')
            if '--publication-only' in sys.argv:
                continue
            # Existing real-driver/actual ScanProbe and terminal TWI fixtures,
            # no changes to any original assertion or output.
            results = compile_run('point-reuse', tests / 'scan-point-reuse.cpp', [('0',), ('1',)])
            results += compile_run('terminal', tests / 'cu062-dms-terminal.cpp', [()], opt='-O1')
            if capacity == 8:
                base = results
            else:
                assert results == base, 'history capacity changed actual scan/terminal outcomes'
        if base:
            for line in base:
                print(line.decode(), end='')
            print('Task0043 history consumers: 8/2/1+spare, actual scan and terminal output identical; '
                  f'baseline sha256={hashlib.sha256(b"".join(base)).hexdigest()} PASS')


if __name__ == '__main__':
    main()
