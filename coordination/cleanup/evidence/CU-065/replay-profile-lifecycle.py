#!/usr/bin/env python3
"""CU-065 review-only actual-source lifecycle witness; no checkout mutation.

Use the pinned Repetier directory and tests/bed-mesh.cpp (or the three
individually pinned fixture fragments). Only the changed lifecycle section
and its existing hardware adapter run; this is not the whole host suite.
"""
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory


PINS = {
    'preamble': '5f5725cce0727bfe4d829abf9e1c1b094768316cc415ba9aac51e5877177bef7',
    'acquire': '84b138b9e485b79672b69a0140236a7685a0e285f1067fc16bf687567f2da09f',
    'lifecycle': '8821d7a823c9ee4970fcb7c77d19ec6d5939342bc893890a62efab2c7871a53d',
}
SOURCES = {
    'BedCompensation.h': '31b808615923012e898667721de82ea3ea46fb75',
    'BedMesh.cpp': '0d6746637d6ec70bd2d33e2d4a3588ff5bb78102',
    'BedMesh.h': '3578bcfab3350afc4654ade14a820a652ac2eb13',
    'BedMeshCommands.h': 'd1515ae1b17190015a5e2f522a0cdf2e069bcc02',
    'BedMeshDiagnostics.h': '906dd503dd7bca78a63c2c7513fa86bccb1c7ba2',
    'BedMeshGrid.h': '83467a4272bb54eab1babca377a592a52d1db15e',
    'BedMeshInterpolation.h': '9cbbb8556c53b583fe309194b39268f87bea60ab',
    'BedMeshProfile.h': '2eadd0f623f2ae85ebb9869161742523024d6252',
    'BedMeshProfileGrid.h': '7dd99505c1f5a352ff62a099880a35b629fc5fab',
    'BedMeshProfileStore.h': '147c03b9f7da247fb6ba0bdcc4de9636b858cfc7',
    'BedMeshState.h': 'e48c89035e1b96727e67b4634a5c9b912a203287',
    'BedMeshStorage.h': '4e158791481717aeb0b8a6084a0d7b789235ed85',
    'CalibrationScan.h': '057873ae6c0e007a7d75a82b3bad26209325e657',
    'Constants.h': '0ca3c0c2f3a2a0da3a33157bd69ad4ed7ef09c1b',
    'Eeprom.h': '2ec546fda8fdfc076c3204d9b6f41b23e747e0e0',
    'EepromZoneIntegrity.h': 'cb692a32a95282b20a86ca2a93763fdfaaafaf75',
    'ExternalEeprom.cpp': 'c13cca488ba816fb3de0f8bf0c97599e21f020c9',
    'ExternalEeprom.h': '2d13650b4df54f23f8a31220907c8dc5f088522b',
    'ExtrusionCompensation.h': 'ab03a4ae41cd60c7d7bf64b823209356bd22c484',
    'GCode.h': '1a57310bb9c885106a0784abb3fd6e6813b88ae0',
    'GCodeFields.h': 'b0a10bf6a6a74d4be17bf6c4506171e831b67890',
    'PrintLayers.h': '8d51c0d6627e06e3a299cba03640c05e6dd664a8',
    'ScanSettings.h': '5c2937fb37e43839a187fe78246536ea5f687288',
    'TwiTransfer.h': 'defd2da9b1b1d24218942e46e49dde1185c014bd',
    'ZOffset.h': 'af4c71bcfff0aee20eb7c569dccf244453dd9e7b',
}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def blob(data):
    return hashlib.sha1(b'blob ' + str(len(data)).encode() + b'\0' + data).hexdigest()


def section(diff, path, pin):
    header = '--- a/' + path + '\n'
    assert diff.count(header) == 1
    part = diff[diff.index(header):]
    end = part.find('\n--- a/', 1)
    if end >= 0:
        part = part[:end+1]
    assert digest(part) == pin, 'review patch changed'
    return part


def apply(source, diff, reverse=False):
    hunks = re.split(r'^@@ .*? @@\n', diff, flags=re.M)[1:]
    assert hunks
    for hunk in reversed(hunks) if reverse else hunks:
        old = ''.join(l[1:] for l in hunk.splitlines(True) if l.startswith((' ', '-')))
        new = ''.join(l[1:] for l in hunk.splitlines(True) if l.startswith((' ', '+')))
        if reverse:
            old, new = new, old
        assert source.count(old) == 1, 'source hunk drift'
        source = source.replace(old, new, 1)
    return source


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    f = p.add_mutually_exclusive_group(required=True)
    f.add_argument('--fixture', type=Path, help='complete pinned tests/bed-mesh.cpp')
    f.add_argument('--fragments', type=Path, help='preamble.cpp, acquire.cpp, lifecycle.cpp; exact pins required')
    p.add_argument('--patch-dir', type=Path, default=Path(__file__).parent)
    args = p.parse_args()
    if args.fixture:
        data = args.fixture.read_bytes()
        assert blob(data) == '0143fff7b8176cb4a76457453266dc83dc82fbd0', 'fixture drift'
        s = data.decode('utf-8')
        parts = (s[:s.index('static void acquireGrid(')],
                 s[s.index('static void acquireGrid('):s.index('static void clampedMeasuredGrid()')],
                 s[s.index('static void bootMesh()'):s.index('static void interruptedProfileWrites()')])
    else:
        parts = tuple((args.fragments / (n + '.cpp')).read_text(encoding='utf-8') for n in PINS)
    for (name, pin), part in zip(PINS.items(), parts):
        assert digest(part) == pin, (name, 'fixture excerpt drift')
    for name, pin in SOURCES.items():
        assert blob((args.source / name).read_bytes()) == pin, (name, 'source drift')
    test_diff = section((args.patch_dir / 'maintained-transcript-proposal.diff').read_text(encoding='utf-8'),
                        'tests/bed-mesh.cpp', '32c100cae6e69a3e3e8dd9fb92bf55a6a8836e0e33edda36c7152755587330d2')
    source_diff = section((args.patch_dir / 'mesh-text-proposal.diff').read_text(encoding='utf-8'),
                          'Repetier/BedMeshStorage.h', 'e6b1379f97aef29bf000f2b209abd227127b7d7dddb291df7453b627c3974fa3')
    baseline = ''.join(parts) + 'int main() { profileLifecycle(); std::puts("profile lifecycle PASS"); }\n'
    candidate = apply(baseline, test_diff)
    storage = (args.source / 'BedMeshStorage.h').read_text(encoding='utf-8')
    new_storage = apply(storage, source_diff)
    assert apply(candidate, test_diff, True) == baseline and apply(new_storage, source_diff, True) == storage
    assert digest(new_storage) == '9a0f4231e9d7c185bcf5cbec56606da9efc2a4bc3dabedb7f5a9ed082958eb6c'
    assert candidate.count('assert(') == baseline.count('assert(') + 13
    mesh = (args.source / 'BedMesh.cpp').read_text(encoding='utf-8')
    eeprom = (args.source / 'ExternalEeprom.cpp').read_text(encoding='utf-8')
    firmware = (eeprom[eeprom.index('namespace ExternalEeprom {'):] +
                '\n#include "BedMeshState.h"\n#include "BedMeshInterpolation.h"\n'
                'namespace { WorkingBedMesh workingMesh; }\n' +
                mesh[mesh.index('void WorkingBedMesh::clearWorking()'):
                     mesh.index('#include "BedMeshGrid.h"', mesh.index('void WorkingBedMesh::clearWorking()'))] +
                '\n#include "BedMeshGrid.h"\n#include "BedMeshProfileGrid.h"\n'
                '#include "BedMeshStorage.h"\n#include "BedMeshDiagnostics.h"\n#include "BedMeshCommands.h"\n')
    fault = ('if (status == ProfileResult::TransportFault)\n        EEPROM::meshTransferFault();\n'
             '    else\n        printBedMeshMessage(PSTR("profile unavailable. Select a valid profile or scan a new mesh."));')
    assert new_storage.count(fault) == 1
    mutant = new_storage.replace(fault, fault.replace(')\n        EEPROM::meshTransferFault();\n    else',
        ') {\n        EEPROM::meshTransferFault();\n        printBedMeshMessage(PSTR("profile unavailable. Select a valid profile or scan a new mesh."));\n    } else'), 1)
    controls = (
        ('baseline', baseline, storage, None),
        ('candidate', candidate, new_storage, None),
        ('old startup hint', candidate, new_storage.replace('has no valid slot selection. Select Off or scan a new mesh.',
                                                            'select Off or scan new mesh'), 'Bed mesh has no valid slot selection.'),
        ('false transport recovery hint', candidate, mutant, "Assertion `Com::completeLines == lines' failed"),
    )
    print('25 exact source blobs, 3 fixture excerpts, 2 patch sections and reverse transforms PASS', flush=True)
    with TemporaryDirectory(prefix='cu065-profile-') as tmp:
        build = Path(tmp)
        for name in SOURCES:
            if name.endswith('.h'):
                shutil.copyfile(args.source / name, build / name)
        (build / 'bed-mesh-firmware.inc').write_text(firmware, encoding='utf-8')
        for label, fixture, current, expected in controls:
            (build / 'BedMeshStorage.h').write_text(current, encoding='utf-8')
            (build / 'lifecycle.cpp').write_text(fixture, encoding='utf-8')
            exe = build / 'replay'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=undefined,float-cast-overflow', '-fno-sanitize-recover=all',
                            '-DMOTHERBOARD=DEVICE_TYPE_RF1000', '-I', str(build), str(build / 'lifecycle.cpp'),
                            '-o', str(exe)], check=True)
            result = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    text=True, timeout=10, cwd=build)
            if expected is None:
                assert result.returncode == 0 and result.stdout == 'profile lifecycle PASS\n', result.stdout
            else:
                assert result.returncode == -6 and expected in result.stdout, result.stdout
            print(f'{label}: {"PASS" if expected is None else "expected assertion rejected"}', flush=True)


if __name__ == '__main__':
    main()
