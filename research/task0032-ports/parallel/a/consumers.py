#!/usr/bin/env python3
"""Read the actual #3000 / #1436 witnesses. No external build, replay or hardware."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
from zipfile import ZipFile

SHA = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
BOARD = 'RF2000-X44'
DIGESTS = ('a8c159c328c84489b84590159efcedd30d77278b408c08a12cb7cafd3b853f6a',
           '3cdde602ca19e80e4f0a0ffdcacb7f1bbff32007813cf000102b2a58f042adbc')


def inputs(root, archives):
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root).strip()
    assert git('rev-parse', 'HEAD').decode() == SHA and not git('status', '--porcelain')
    assert len(archives) == 2
    for archive, digest in zip(archives, DIGESTS):
        assert sha256(archive.read_bytes()).hexdigest() == digest
        with ZipFile(archive) as z:
            report = json.loads(z.read('summary.json'))
            assert report['sha'] == SHA and not report['failures']
            target = report['targets'][BOARD]
            for ext, key in [('elf', target['elf_sha256']), ('hex', target['image_sha256']['Repetier.ino.hex'])]:
                assert sha256(z.read(f'{BOARD}/build/Repetier.ino.{ext}')).hexdigest() == key


def host(z):
    commands = z.read('host/commands.txt').decode().splitlines()

    def log(test):
        assert sum(c.endswith('/tests/' + test + '.py') for c in commands) == 1
        return z.read('host/' + test + '.txt').decode()

    fresh = log('task0043-fresh-runtime')
    assert 'rejected cold starts and rechecked eligible starts PASS' in fresh
    assert 'sixteen compiled' in fresh and 'negative controls rejected PASS' in fresh
    assert 'PASS 24 ramp paths, 26186 slots, 63 joins, 9 re-arms' in log('task0044-grid')
    assert '1440 shared projections and five single-boundary cases PASS' in log('task0032-queue-junction')
    assert log('heater-lease-integrated').count('ADC consume before release: 32 freshness, wrap, age and saved-I cases PASS') == 2
    assert 'ADS first status bit at +43, +51 and +146, both orders and branch-specific TX ties' in log('task0032-twi-peripheral')
    assert b'braking: 56 requests' in z.read('task0032/direct-energy-host/RF2000-X44.log')
    assert b'4 repeated fractional lead interleavings PASS' in z.read('task0032/advance-potential-replay.log')
    depth = log('task0044-depth')
    for n in (24, 32, 40, 48):
        assert f'{n} slots, {(n-3)*88*3} brake cuts passed' in depth
    assert depth.count('1024 accepted') == 12
    raw = [line.split() for line in log('task0044-chords').splitlines() if line.startswith('lt45060 ')]
    assert len(raw) == 12
    rev = {row[5]: int(row[row.index('reverse')+1]) for row in raw}
    assert [rev[k] for k in ('L0', 'L20', 'L30')] == [0, 2, 18]


def linked(root, z):
    jobs = list(runpy.run_path(str(root / 'tools/task0044/run-linked.py'))['cases']())
    assert len(jobs) == 14
    assert sorted('task0044/' + j[0] + '.txt' for j in jobs) == sorted(
        p for p in z.namelist() if p.startswith('task0044/'))
    targets = json.loads(z.read('summary.json'))['targets']
    solos = []
    for label, probe, flags in jobs:
        board = flags[flags.index('--board') + 1] if '--board' in flags else 'RF1000'
        first, *rows = z.read('task0044/' + label + '.txt').decode().splitlines()
        assert first.split() == [board, SHA, targets[board]['elf_sha256']]
        if board == BOARD:
            solos.append(label)
            assert probe == 'linked' and '--repeat' in flags
            assert rows[0].startswith('Pair snapshot and commit CLI/count>=3 sites ')
            assert len(rows[1:]) == 16 and all(' n=80 clocks=' in row for row in rows[1:])
            assert sum('append n=' in row for row in rows) == 8
            assert sum('unchanged n=' in row for row in rows) == 8
        if label == 'diagonal-long':
            assert board == 'RF1000' and flags[flags.index('--max-reverse') + 1] == '18'
            sample = json.loads(rows[0])
            assert [sample[k] for k in ('moves', 'advance', 'eForward', 'eReverse', 'eNet')] == [1000, 30, 529, 17, 512]
    assert solos == [BOARD]


def controls(root, a, n):
    # Exercise report checks below the ZIP digest, including a change at constant net E.
    for archive, key, before, after in (
            (n, 'task0044/diagonal-long.txt', b'RF1000 ', b'RF2000-X44 '),
            (n, 'task0044/diagonal-long.txt', b'"eReverse": 17', b'"eReverse": 7'),
            (n, 'task0044/RF2000-X44.txt', b'X16 paired append n=80', b'X16 paired append n=79'),
            (a, 'host/heater-lease-integrated.txt', b'32 freshness', b'31 freshness')):
        raw = archive.read(key)
        modified = raw.replace(before, after, 1)
        if before == b'"eReverse": 17':
            modified = modified.replace(b'"eForward": 529', b'"eForward": 519')
        assert modified != raw

        class Changed:
            namelist = archive.namelist

            def read(self, name):
                return modified if name == key else archive.read(name)

        try:
            if archive is n:
                linked(root, Changed())
            else:
                host(Changed())
        except AssertionError:
            continue
        raise AssertionError(('accepted altered record', key))


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Assertions required')
    root, arduino, native = map(Path, sys.argv[1:])
    inputs(root, (arduino, native))
    with ZipFile(arduino) as a, ZipFile(native) as n:
        host(a)
        linked(root, n)
        controls(root, a, n)
    print('Host transfers and 4 capacities confirmed. Native logs 14, Solo 1 (isolated lookahead). 4 controls rejected.')
