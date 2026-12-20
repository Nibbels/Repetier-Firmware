"""Task0032 H3 diagnostic for #2943 and reviewed successors. Does not modify or pass the P0 gate.

Usage: python3 task0032-h3-host.py firmware-evidence.zip [matching checkout for successors]
For #2943, from the event commit's tests tree cd69e205efdad7ef965f9b7b4f49fb94eb19d63e,
tools/task0003-baseline.py:52-68 runs sorted top-level Python files and two
compile/run pairs after querying c++. JOB is the SHA256 of the 258 consecutive
launcher print lines from job 153981267376 with UTC prefixes removed, LF
after each. MEMBERS binds names and raw bytes from the verified artifact.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

SHA = '32aaa27be99367a2d2836580fc2b2e042d80c9e8'
ARCHIVE = 'e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870'
PYTHON_NAMES = '30632d3d09f8774670c59378430750f770d24ee2babd921792f7919376178517'
JOB = 'd1ebd5a3b5265645db79b2e032e00742f23e8cfa9b478b6cf6e8b210efd2b81d'
MEMBERS = '4c21f2a07a5444c760b40a7446beb1ab928ac1cfe7deed417e616ee494885e56'
SILENT = {'gcode-acceleration', 'scan_settings_variant', 'task0039-native-primitives',
          'task0039-startup', 'twi-transfer', 'machine-inactivity-compile', 'z-offset-compile', 'z-offset'}


def digest(raw):
    return sha256(raw).hexdigest()


# Matching checkout for the linked evidence. A push after a PR requires
# its own identity and member digests, even if the linked ELF is unchanged.
PROFILES = {
    # #2954, job 156125422052, same 258 commands.
    'a8ccf704d3a0b89a9efc15d030996fe2ae566db9': (
        'b576c50070afc874728677cc15e256d8b070b794abe768e4e481d0b3b5c04f8b',
        'e0abc94da41ad8d8c9f86b3b6605884bda26cf76d45aa197588318bd7750bab7'),
    # #2952, job 156070421966. 258 launch lines were identical to #2943.
    '67dfd05ec956c7ec7939debe17346897646fde0e': (
        '7ed778c405b22d910d14942b8dd51c26f961fa066162a5cfdee9d37c0e33de52',
        'fc459c8991fb5a151b1d56352a8d05431eaaeef1b7ef1a2e4d2736d2b3737765'),
}


def check_inputs(root):
    import subprocess
    def git(*args):
        return subprocess.check_output(['git', '-C', str(root), *args])
    sha = git('rev-parse', 'HEAD').decode().strip()
    assert git('rev-parse', 'HEAD:tests').strip() == b'47c1df22739c83e9c3c122890550d7a2d49f4f18'
    assert digest(git('ls-tree', 'HEAD:tests')) == '0d38ec7afcee3b2e40cc0a772c5d73efee31bf0b2f6e5d91cf1e7364633d76c7'
    workflow = '.github/workflows/firmware-check.yml'
    config = git('show', 'HEAD:' + workflow)
    if sha == 'a8ccf704d3a0b89a9efc15d030996fe2ae566db9':
        assert digest(config) == '6fdc957f9a60bcc8e4ccc46cef51993224229b5452a92c9441c3d28b8270c217'
        # Only the job timeout changed after the two cancelled attempts.
        assert config.count(b'    timeout-minutes: 90\n') == 1
        config = config.replace(b'    timeout-minutes: 90\n', b'    timeout-minutes: 60\n')
    assert digest(config) == 'c432f1b8e6a1f51c0d41a739a724f857cfa641311f593ec7761381f2cd9d3d93'
    assert digest(git('show', 'HEAD:tools/task0003-baseline.py')) == \
        '2c3129d3403d451587ac4c81cbbb9918d40184ee4631a6c7e7b20f26790cc3e4'
    names = sorted(f.name for f in (root / 'tests').glob('*.py'))
    assert len(names) == 253 and digest('\n'.join(names).encode()) == PYTHON_NAMES
    assert not git('status', '--porcelain', '--untracked-files=all', '--', 'tests',
                   '.github/workflows/firmware-check.yml', 'tools/task0003-baseline.py')
    return sha


def check(host, summary, linked):
    assert summary['sha'] == linked['merge'] == SHA
    assert summary['host_requested'] is summary['avr_requested'] is True
    assert summary['build_profile'] == 'standard-recovery' and 'compiler_experiment' not in summary
    assert summary['failures'] == linked['archiveFailures'] == []
    assert host['host/cu025-hal-rest-inventory.txt'].splitlines()[0] == f'CU025 exact checkout {SHA}'.encode()
    assert host['host/cu059-recovery-presentation.txt'].splitlines()[0] == f'CU059 inventory checkout {SHA}'.encode()
    assert json.loads(host['host/task0039-arduino-inventory.txt'])['source_sha'] == SHA

    commands = host['host/commands.txt'].decode().splitlines()
    sources = [cmd.rsplit('/', 1)[-1] for cmd in commands[1:-4]]
    assert len(sources) == 253 and digest('\n'.join(sources).encode()) == PYTHON_NAMES
    labels = ['compiler-version'] + [p[:-3] for p in sources]
    labels += ['machine-inactivity-compile', 'machine-inactivity', 'z-offset-compile', 'z-offset']
    assert digest(''.join(f'{k}: {cmd}\n' for k, cmd in zip(labels, commands)).encode()) == JOB
    paths = sorted(['host/commands.txt'] + [f'host/{k}.txt' for k in labels])
    assert sorted(host) == sorted(paths + ['host/machine-inactivity.exe', 'host/z-offset.exe'])
    assert {k for k in labels if not host[f'host/{k}.txt']} == SILENT
    lease = host['host/heater-lease-integrated.txt'].decode().splitlines()
    for heaters, cases in ((2, 917504), (3, 1376256)):
        assert lease.count(f'heaters={heaters} actual HAL grant/expiry cases={cases}; exact sample checks passed') == 1
    assert lease.count('thermal watchdog progress checks passed; 524288 sticky Timer5 deadline cases') == 2
    assert host['host/thermal-emergency-cutoff.txt'] == b'Absolute cutoff actual-source classification: 3840 cases passed\n'
    assert digest(''.join(f'{digest(host[p])}  {p}\n' for p in sorted(host)).encode()) == MEMBERS
    return digest('\n'.join(paths).encode())


def main(archive):
    assert digest(archive.read_bytes()) == ARCHIVE
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(set(z.namelist()))
        host = {p: z.read(p) for p in z.namelist() if p.startswith('host/')}
        summary = json.loads(z.read('summary.json'))
        linked = json.loads(z.read('a73-linked.json'))
    print('259 host text paths:', check(host, summary, linked))

    # Mutations run below the ZIP pin, even though the release gate is red.
    def reject(h=host, s=summary, a=linked):
        try:
            check(h, s, a)
        except (AssertionError, KeyError, IndexError, ValueError):
            return
        raise AssertionError('invalid host evidence accepted')

    for p in host:
        missing = host.copy()
        del missing[p]
        reject(missing)
        if p.endswith('.txt') and host[p]:
            reject({**host, p: b''})
    a, b = 'host/thermal-emergency-report.txt', 'host/thermal-emergency-ledger.txt'
    reject({**host, a: host[b], b: host[a]})
    reject({**host, a: host[a].replace(b'passed', b'failed')})
    reject({**host, 'host/commands.txt': host['host/commands.txt'].replace(b'heater-lease-integrated.py', b'other.py')})
    stale = 'host/cu025-hal-rest-inventory.txt'
    reject({**host, stale: host[stale].replace(SHA.encode(), b'0'*40)})
    reject(s=dict(summary, failures=['host/heater-lease-integrated: exit 1']))
    reject(s=dict(summary, host_requested=False))
    reject(a=dict(linked, merge='0'*40))
    assert linked['p0SoftwareGate']['sharedChecks']['reviewedHostInventory'] is False
    print('Rejected 261 omissions, 251 unexpected empty texts, 7 result/command/identity mutations.')
    print('Exact artifact comparison only. P0 reviewedHostInventory remains false.')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    if len(sys.argv) not in (2, 3):
        raise SystemExit(__doc__)
    if len(sys.argv) == 3:
        SHA = check_inputs(Path(sys.argv[2]))
        ARCHIVE, MEMBERS = PROFILES[SHA]
    main(Path(sys.argv[1]))
