"""Static XY distance and timer arithmetic. Optional standalone linked AVR costs."""
import argparse
from collections import defaultdict
from io import BytesIO
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'tools/avr-motion-diagnostics'))
from linked_motion import CPU, Image


def probe(directory, tools, normalized):
    def run(name, *args):
        return subprocess.check_output([tools/('avr-'+name), *args], cwd=HERE)

    source = (ROOT / 'Repetier/HAL.cpp').read_text()
    start = source.index('__attribute__((noinline,noclone)) uint16_t HAL::integerSqrt')
    end = source.index('} // integerSqrt', start) + 1
    (directory/'metric_root.inc').write_text(source[start:end])
    elf = directory/'xy.elf'
    run('g++', '-mmcu=atmega2560', '-Os', '-flto', '-std=gnu++11',
        '-Wall', '-Wextra', '-Werror', '-I../../Repetier', '-I'+str(directory),
        *(['-DNORMALIZED_XY'] if normalized else []), 'xy_metric.cpp', '-o', elf)
    board = 'RF2000'
    archive = BytesIO()
    with zipfile.ZipFile(archive, 'w') as z:
        z.writestr(board+'/symbols.txt', run('nm', '-n', '-S', '-C', elf))
        z.writestr(board+'/disassembly.txt', run('objdump', '-d', '-C', elf))
        z.writestr(board+'/build/Repetier.ino.hex',
                   run('objcopy', '-O', 'ihex', '-R', '.eeprom', elf, '/dev/stdout'))
    image = Image(archive, board)
    projection = 'normalizedPeriod' if normalized else 'xyPeriod'
    factor = 'xyDiscount' if normalized else 'xyExcess'
    print(run('g++', '-dumpversion').decode().strip(), 'isolated routines (bytes)',
          {name:image.sizes[name] for name in (factor, 'plainPeriod', projection)})
    cycles = defaultdict(list)

    def call(name, first, second, case):
        cpu = CPU(image)
        cpu.setpair(24, first)
        cpu.r[22] = second
        cpu.sreg = 128
        value = cpu.run(image.symbols[name])
        assert cpu.flag(7) and not cpu.edges and cpu.r[1] == 0
        cycles[case].append(cpu.cy)
        return cpu.r[24] if name == factor else value

    for n in range(1, 65):
        for m in range(n+1):
            k = call(factor, n, m, 'prepare')
            shift = 17 if normalized else 18
            assert (512-k if normalized else 512+k) == 1+math.isqrt(((n*n+m*m)<<shift)-1)//n
    # Cover both branch boundaries, powers of two and uneven remainders.
    for group, lo, hi in (('slow', 1, 488), ('edge', 489, 511),
                          ('low', 512, 8191), ('high', 8192, 62500)):
        samples = {lo, lo+1, hi-1, hi, *range(lo, hi, 137)}
        samples.update(d for i in range(16) for d in (2**i-1, 2**i, 2**i+1) if lo<=d<=hi)
        if group == 'edge':
            samples = set(range(lo, hi+1))
        for d in sorted(samples):
            t = (32000000+d-1)//d
            assert call('plainPeriod', d, 0, group+' plain') == t
            for k in ((0, 1, 40, 127, 149) if normalized else (0, 1, 127, 155, 213)):
                q = 512-k if normalized else 512+k
                expected = (62500*q+d-1)//d if d<489 else (t*q+511)//512
                assert call(projection, d, k, group+' projected') == expected
                cycles[group+' paired difference'].append(
                    cycles[group+' projected'][-1]-cycles[group+' plain'][-1])
    for name, values in cycles.items():
        print(name, len(values), 'cycles', min(values), max(values))


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--avr-bin', type=Path)
    parser.add_argument('--normalized', action='store_true')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='rfx-xy-metric-') as name:
        directory = Path(name)
        exe = directory/'metric'
        subprocess.run(['c++', '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
                        *(['-DNORMALIZED_XY'] if args.normalized else []),
                        '-I../../Repetier', 'xy_metric.cpp', '-o', exe], cwd=HERE, check=True)
        subprocess.run([exe], check=True)
        if args.avr_bin:
            probe(directory, args.avr_bin.resolve(), args.normalized)
