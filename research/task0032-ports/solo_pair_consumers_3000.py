"""X44 host and link consumers on #3000 / #1436 (Python 3.11+, GNU C++).

python3 -B solo_pair_consumers_3000.py clean-trusted-c48c392c 3000.zip 1436.zip
"""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

import solo_consumer_pair as pair
from solo_consumers import BOARD, REPO
from solo_pair_audit_watchdog_3000 import ARDUINO, NATIVE, BUILD


def host(root, ci):
    commands = ci.read('host/commands.txt').decode().splitlines()
    python = [cmd for cmd in commands if cmd.endswith('.py')]
    tests = list((root / 'tests').glob('*.py'))
    assert len(python) == len(tests) == 255
    assert set(python) == {'/usr/bin/python3 ' + REPO + 'tests/' + t.name for t in tests}
    logs = {t.stem: ci.read(f'host/{t.stem}.txt') for t in tests}
    tasks = {k for k in logs if k.startswith('task0039-')}
    assert len(tasks) == 5
    assert {k for k in tasks if not logs[k]} == {'task0039-native-primitives', 'task0039-startup'}
    assert logs['task0039-input-gate'].endswith(b'positive/negative paths PASS\n')
    assert logs['task0039-scan-random'].endswith(b'393216 clock samples, all 36 pairs, all mesh ranges PASS\n')
    assert b'Ran 4 tests' in logs['recovery-scan-boundary'] and logs['recovery-scan-boundary'].endswith(b'OK\n')
    inventory = json.loads(logs['task0039-arduino-inventory'])
    assert inventory['source_sha'] == BUILD and len(inventory['sources']) == 200
    data = {k: (root / k).read_bytes() for k in inventory['sources']}
    assert all(sha256(v).hexdigest() == inventory['sources'][k]['sha256'] for k, v in data.items())
    print('Host: 255 Python commands and logs, 5 Task0039, 200 inventory source hashes')
    return data


def linked(root, ci, native, data):
    a, local = pair.dependencies(ci, False)
    n, other = pair.dependencies(native, True)
    assert local == other and len(a) + len(n) == 512
    expected = {REPO + 'Repetier/' + name: sha256(data['Repetier/' + name]).hexdigest()
                for files in local.values() for name in files}
    summary = json.loads(native.read('summary.json'))['targets'][BOARD]
    raw = native.read(BOARD + '/native-input-audit.json')
    assert sha256(raw).hexdigest() == summary['native_input_audit_sha256']
    audit = json.loads(raw)
    assert audit['arduino_core_input'] is False and audit['map_sha256'] == summary['map_sha256']
    deps = audit['dependencies']
    assert expected.items() <= deps.items() and len(expected) == 196
    headers = deps.keys() - expected.keys()
    assert len(headers) == 24 and all(k.endswith('.h') and not k.startswith(REPO) for k in headers)
    print('X44: 51 units, 3669 ordered local dependencies, 196 local files, 24 external headers')

    # CI ran the native comparison on a temporary ZIP before adding the reports.
    compare = json.loads(native.read('build-comparison.json'))
    assert compare['testedMerge'] == BUILD and compare['arduinoSha256'] == ARDUINO
    board = runpy.run_path(str(root / 'tools/task0039-linked-inventory.py'))['board']
    entries = []
    for z, kind, digest in [(ci, 'canonical', ARDUINO), (native, 'native', compare['nativeSha256'])]:
        report = json.loads(native.read(kind + '-library-inventory.json'))
        assert report['merge'] == BUILD and report['archiveSha256'] == digest
        entry = board(z, BOARD, json.loads(z.read('summary.json'))['targets'][BOARD])
        assert entry == report['boards'][BOARD]
        entries.append(entry)
    assert entries[0] == entries[1]
    libs = entries[0]['libraries']
    assert len(libs) == 4 and len(audit['librariesAndCrt']) == 5
    assert {Path(k).name for k in audit['librariesAndCrt']} == set(libs) | {'crtatmega2560.o'}
    assert len(entries[0]['members']) == 75
    assert [sum(v[k] for v in libs.values()) for k in ('flashBytes', 'staticSramBytes')] == [4123, 2]
    print('X44: same linked inventory, 75 members in 4 archives, 4123 flash bytes, 2 static SRAM bytes')


def main(root, arduino, native):
    root = root.resolve()
    def git(*args):
        return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=root).decode().strip()
    assert git('rev-parse', 'HEAD') == BUILD and not git('status', '--porcelain')
    with patch.object(pair.base, 'SHA', BUILD):
        pair.base.archive(arduino, ARDUINO)
        pair.base.archive(native, NATIVE)
    with ZipFile(arduino) as ci, ZipFile(native) as other:
        data = host(root, ci)
        linked(root, ci, other, data)
    pair.silent_probes(root, data)
    assert not git('status', '--porcelain')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*map(Path, sys.argv[1:]))
