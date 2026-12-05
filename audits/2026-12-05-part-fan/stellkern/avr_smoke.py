#!/usr/bin/env python3
"""Compile the prototype with AVR GCC and inspect the standalone timer path.

Pass the `bin` directory of the Arduino AVR GCC 7.3.0 toolchain. This object
check emits no firmware image. LTO is disabled so machine code is visible.
"""

import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile


TIMER_SAMPLE = '''#include "Calibration.h"
extern "C" bool drive_tick(partfan::Drive& d) { return d.tick(); }
extern "C" bool calibration_tick(partfan::CalibratedFan& f) { return f.tick(); }
'''

CONFIG_SAMPLE = '''#include "Calibration.h"
extern "C" bool install_profile(partfan::CalibratedFan& f, const partfan::Profile& p) {
    return f.install(p);
}
extern "C" bool set_speed(partfan::CalibratedFan& f, uint8_t s) { return f.request(s); }
extern "C" bool trial(partfan::CalibratedFan& f, uint16_t t) { return f.startTrialAfterStandstill(t); }
'''


def run(command):
    return subprocess.check_output(command, text=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('bin_dir', type=Path)
    args = parser.parse_args()
    compiler = args.bin_dir / 'avr-g++'
    flags = ['-mmcu=atmega2560', '-DF_CPU=16000000L', '-std=gnu++11', '-Os',
             '-fno-lto', '-ffunction-sections', '-fno-exceptions', '-Wall', '-Wextra', '-Werror']
    headers = Path(__file__).resolve().parent
    print(run([compiler, '--version']).splitlines()[0])
    print('flags:', ' '.join(flags))
    print('compiler sha256:', hashlib.sha256(compiler.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory() as scratch:
        for name, sample in [('timer', TIMER_SAMPLE), ('settings', CONFIG_SAMPLE)]:
            source = Path(scratch) / (name + '.cpp')
            obj = source.with_suffix('.o')
            source.write_text(sample)
            run([compiler, *flags, '-I', headers, '-c', source, '-o', obj])
            disassembly = run([args.bin_dir / 'avr-objdump', '-dr', obj])
            undefined = run([args.bin_dir / 'avr-nm', '-u', obj]).strip()
            if name == 'timer':
                assert '<drive_tick>:' in disassembly and '<calibration_tick>:' in disassembly
                assert not undefined, 'unexpected external timer-path symbol: ' + undefined
                assert not any(token in disassembly for token in ('divmod', '__div', '__udiv'))
                print('timer object: both tick entry points and local callees emitted; no unresolved symbols or division helpers')
            else:
                print('profile installation, trial and speed request compiled; object only')


if __name__ == '__main__':
    main()
