"""Cross-check solo_mesh_fixture.py using the #2994 RF2000-X44 sketch.

Run python3 -B solo_mesh_codec.py path/to/ci-2994.zip with g++ installed.
All reads and writes are host-side. No board, programmer or serial link.
"""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from zipfile import ZipFile
from zlib import crc32

from solo_mesh_fixture import GRID, HEADER, PAYLOAD, external_mesh

ZIP = '3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4'
FLAGS = '-DMOTHERBOARD=DEVICE_TYPE_RF2000 -DNUM_EXTRUDER=1'
ROOT = 'RF2000-X44/build/'


def altered(edits):
    """Update payload words and seal a matching header to test grid checks."""
    data = bytearray(external_mesh())
    for i, value in edits.items():
        struct.pack_into('<H', data, GRID+2*i, value)
    crc = crc32(data[GRID:GRID+len(PAYLOAD)]+data[HEADER:HEADER+14])
    struct.pack_into('<I', data, HEADER+14, crc)
    return bytes(data)


def run(archive):
    with archive.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == ZIP
    with tempfile.TemporaryDirectory() as work, ZipFile(archive) as z:
        path = Path(work)
        build = json.loads(z.read(ROOT+'build.options.json'))
        assert 'compiler.cpp.extra_flags='+FLAGS in build['customBuildProperties'].split(',')
        sketch = ROOT+'sketch/'
        for name in z.namelist():
            if name.startswith(sketch) and name.endswith('.h'):
                filename = name[len(sketch):]
                if Path(filename).name == filename:
                    (path/filename).write_bytes(z.read(name))
        code = z.read(sketch+'BedMesh.cpp')
        begin = code.index(b'void WorkingBedMesh::clearWorking()')
        end = code.index(b'#include "BedMeshGrid.h"', begin)
        (path/'mesh_reset.inc').write_bytes(code[begin:end])
        (path/'test.cpp').write_bytes(Path(__file__).with_suffix('.cpp').read_bytes())
        subprocess.run(['g++', '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
                        '-D__AVR_ATmega2560__', *FLAGS.split(), 'test.cpp', '-o', 'test'],
                       cwd=path, check=True)
        # Repeated X or Y, no zero-depth point, or unrepresentable low point.
        bad = [{1: 15}, {12: 30}, {22: 1, 44: 1}, {23: 32769}]
        cases = external_mesh()+b''.join(map(altered, bad))
        subprocess.run([path/'test'], input=cases, check=True)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Assertions required')
    run(Path(sys.argv[1]))
