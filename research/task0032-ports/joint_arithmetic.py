#!/usr/bin/env python3
"""RF2000-X44 C27 and C28 on the 27 December production link.

Python 3.11+ and a C11 compiler. Use the clean 92c853c8 firmware tool tree,
the 0e71ea8a observer tree and the standard Arduino capture or its extracted
board directory under INPUT. Only the four pinned files enter the calculation.

    python3 joint_arithmetic.py SRC OBS INPUT OUT.json [--sha256 ZIP_DIGEST]

Use --scope profiles for all C27, direct AVR C28 samples and paired ramps.
Use --scope roots for the sequential C28 host sweep with AVR cross-checks.
The default runs both. No comparison changes any production review status.

The directory mode accepts individual pinned build products, including a
partial capture. It makes no statement about CI status. ZIP mode additionally
requires a trusted #2994 archive digest, host success and linked ramp report.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

sys.dont_write_bytecode = True
BOARD = 'RF2000-X44'
COMMIT = '92c853c816a87ebafe1fb12def40e025cdf3eb31'
INPUTS = {
    'build/Repetier.ino.elf': '044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0',
    'build/Repetier.ino.hex': '371b1308dbf4d10de69b83b02c73d3fcfcc1a9cc68a41cc1a322e3591d3c12eb',
    'symbols.txt': '625cb26f1df5d1261bc6d16c8b91e22c951230b06c7cbe19c8cd52e761a3af3d',
    'disassembly.txt': '2935103aa36f5b547565dc5d867fe2e870778161a59de1d762853fc3e9338018',
}
PRODUCTION = {
    'avr-motion-diagnostics/linked_motion.py': 'bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e',
    'task0032/g1_helper_profile.py': '6804f25a93ad5a105c9eb6b558c0f67868366fab5c8e72f8b82119006fc0afdb',
    'task0032/linked_arithmetic_bounds.py': '219c1a9e27ac0c05beca26b777ef7641f989d29b54c6900b8e282950b89dd437',
    'task0032/linked_exact_floor.py': '007a63a97dfd8c277213480d99d53959dc6b9e70722998ec5b02076e90b47d0b',
    'task0032/linked_period_hint.py': '66e247deb6ec1c21d847cbde8150559c3ce383edecae13944e7cfbd937b4744d',
}
OBSERVER = {
    'task0032/math_2929.py': '318fbaa1715c93dba72fd9e40cf5032274f196a6fd5e4b024329ffba0735e3a4',
    'task0032/root_2929.py': '4772b2a7170dbe1662d019bd48ffbea1d7f4e0f4839135e8fde475c4fb909081',
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def tools(src, obs):
    for root, pins in [(src, PRODUCTION), (obs, OBSERVER)]:
        for path, digest in pins.items():
            assert sha((root/'tools'/path).read_bytes()) == digest, path
    # Use the current dispatcher with the old observer's arithmetic methods.
    sys.path[:0] = [str(src/'tools/avr-motion-diagnostics'), str(src/'tools/task0032'),
                    str(obs/'tools/task0032')]
    import math_2929 as math
    import root_2929 as root
    for target, pins in [(src, PRODUCTION), (obs, OBSERVER)]:
        for name in pins:
            assert Path(sys.modules[Path(name).stem].__file__).resolve() == (target/'tools'/name).resolve()
    return math, root


def authenticate(path, digest, math, work):
    # No generated CI metadata. The partial-build mode feeds the existing
    # interpreter just the same four inputs through an in-memory ZIP.
    ramp = None
    if path.is_dir():
        assert digest is None
        stats = json.loads((path/'stats.json').read_bytes())
        metadata = {'targets': {BOARD: stats}}
        evidence = path
        archive = io.BytesIO()
        with ZipFile(archive, 'w') as z:
            for name in INPUTS:
                z.writestr(BOARD+'/'+name, (path/BOARD/name).read_bytes())
    else:
        assert digest and sha(path.read_bytes()) == digest
        archive = path
        evidence = work
        with ZipFile(archive) as z:
            assert len(z.namelist()) == len(set(z.namelist()))
            metadata = json.loads(z.read('summary.json'))
            assert metadata['sha'] == COMMIT and metadata['failures'] == []
            assert metadata['build_profile'] == 'standard-recovery' and metadata['host_requested'] is True
            assert metadata['avr_requested'] is True and 'compiler_experiment' not in metadata
            stats = metadata['targets'][BOARD]
            report = json.loads(z.read('task0032/linked-ramp.json'))
            assert report['candidate_sha'] == COMMIT
            assert report['metadata'][BOARD]['elf_sha256'] == stats['elf_sha256']
            ramp = report['boards'][BOARD]['sharedPeriod']
            z.extract(BOARD+'/build/Repetier.ino.elf', evidence)
    assert stats['elf_sha256'] == INPUTS['build/Repetier.ino.elf']
    assert stats['image_sha256']['Repetier.ino.hex'] == INPUTS['build/Repetier.ino.hex']
    with ZipFile(archive) as z:
        for name, pin in INPUTS.items():
            data = z.read(BOARD+'/'+name)
            if name == 'disassembly.txt':
                # objdump prints a random absolute build path on its second line.
                first, second, data = data.split(b'\n', 2)
                assert first == b'' and second.endswith(
                    b'/RF2000-X44/build/Repetier.ino.elf:     file format elf32-avr')
            assert sha(data) == pin, name
    image = math.Image(archive, BOARD)
    identity = math.authenticate_image(archive, BOARD, image, metadata, evidence)
    return image, identity['authenticatedInstructionCount'], ramp


def exhaustive_root(image, math, root, work):
    # Match the independent 2979 checks, running each half-open interval serially.
    code, table = root.bodies(image)
    source = work/'probe.c'
    exe = work/'probe'
    source.write_text(root.program(code, table))
    subprocess.run(['cc', '-std=c11', '-O3', '-Wall', '-Wextra', '-Werror',
                    str(source), '-o', str(exe)], check=True)
    probes = sorted({n for v in (0, 1<<24, 1<<26, 1<<28, 1<<30, (1<<31)-1)
                     for n in range(v-8, v+9) if 0 <= n < 1<<31} |
                    {i*i+k for i in range(1, 46341, 37) for k in (-1, 0, 1)})
    result = subprocess.check_output([exe], text=True, input=''.join(f'{x}\n' for x in probes))
    assert len(probes) == 3842 and list(map(int, result.split())) == [math.exact_root(image, x) for x in probes]
    print('C28 linked boundary comparisons', len(probes), flush=True)
    edges = [0, 1<<24, 1<<29, 1<<30]+[i<<28 for i in range(5, 9)]
    rows = []
    for lo, hi in zip(edges, edges[1:]):
        n, low, high = root.sweep(exe, (lo, hi))
        rows.append(dict(start=lo, stop=hi, inputs=n, minCycles=low, maxCycles=high))
        print('C28', lo, hi, low, high, flush=True)
    assert sum(r['inputs'] for r in rows) == 1<<31
    for segment, bounds in [(rows[1:3], (152, 185)), (rows[:1]+rows[3:], (292, 325))]:
        assert (min(r['minCycles'] for r in segment), max(r['maxCycles'] for r in segment)) == bounds
    return dict(crossChecks=len(probes), translatedSha256=sha(source.read_bytes()), ranges=rows)


def period_profiles(image, math, ramp):
    p = math.unified_period_details(image, exhaustive_high=True)
    assert p['allDenominatorsExecuted'] and p['numericMismatches'] == 0
    for name, count, cycles, stack in (
        ('fallback', 512, (33, 640, 658), 6),
        ('low', 7680, (69, 113, 118), 3),
        ('high', 57344, (60, 65, 68), 3),
    ):
        group = p['groups'][name]
        assert group['cases'] == count and group['maxStackIncludingEntryPc'] == stack
        assert tuple(group['cycles'][k] for k in ('min', 'median', 'max')) == cycles
    if ramp is not None:
        assert p['tables'] == ramp['tables'] and p['symbol'] == ramp['symbol']
        for k in ('fallback', 'low'):
            assert p['groups'][k]['rowsSha256'] == ramp['groups'][k]['rowsSha256']
    print('C27 65536 divisors', p['groups'], flush=True)
    f = math.check_exact_floor(image)
    assert f['cases'] == 8188 and f['numericMismatches'] == 0
    assert (f['fast']['cases'], f['fallback']['cases']) == (7487, 701)
    print('C28 direct AVR checks', f['cases'], flush=True)
    # The observer evaluates both directions, including each distinct
    # interior root. Endpoint rates are known. No root call on the last slot.
    rows = math.profiles(image, p)
    assert len(p['profiles']) == 14 and len(rows) == 7
    names = ('maxRate', 'acceleration', 'slots', 'periodCycles', 'rootCycles',
             'peakUpCycles', 'peakDownCycles')
    pairs = [dict(zip(names, row, strict=True)) for row in rows]
    totals = [sum(row[i] for row in rows) for i in range(2, 5)]
    peaks = [max(row[i] for row in rows) for i in (5, 6)]
    assert totals == [8884, 572167, 1517929] and peaks == [956, 944]
    print('Paired ramps per direction', totals, 'peaks', peaks, flush=True)
    return dict(period=p, sampledRoot=f, pairedRamps=pairs,
                perDirection=dict(slots=totals[0], periodCycles=totals[1], rootCycles=totals[2],
                                  peakUpCycles=peaks[0], peakDownCycles=peaks[1]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('observer', type=Path)
    parser.add_argument('capture', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--sha256', help='trusted archive digest for ZIP mode')
    parser.add_argument('--scope', choices=('all', 'roots', 'profiles'), default='all')
    args = parser.parse_args()
    assert not args.output.exists() and args.output.parent.is_dir()
    math, root = tools(args.source.resolve(), args.observer.resolve())
    with tempfile.TemporaryDirectory() as work:
        image, n, ramp = authenticate(args.capture, args.sha256, math, Path(work))
        print(BOARD, 'authenticated instructions', n, flush=True)
        report = dict(board=BOARD, inputs=INPUTS, authenticatedInstructions=n, scope=args.scope,
                      archiveSha256=args.sha256, archiveCommit=COMMIT if ramp is not None else None,
                      releaseProof=False, assumptions=[
                          'Helper entry through RET. No caller, interrupt, timer handoff or peripheral time.'])
        if args.scope != 'roots':
            report['assumptions'].extend([
                'C27 uses ceil(32000000/d) for positive uint16 d and 0 for d=0.',
                'Synthetic energies are min(k*2*a, vmax^2), reversed for braking.',
                'Known endpoint rates cost no root call. No grouping admission.'])
            report.update(period_profiles(image, math, ramp))
        if args.scope != 'profiles':
            report['assumptions'].append('C28 host translation for the nonnegative signed 32-bit domain.')
            report['exhaustiveRoot'] = exhaustive_root(image, math, root, Path(work))
    with args.output.open('x') as out:
        json.dump(report, out, indent=2)
        out.write('\n')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
