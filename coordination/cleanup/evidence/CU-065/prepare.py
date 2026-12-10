#!/usr/bin/env python3
"""CU-065 staging only: replay integrated format-10 handlers before/after literal edits.

Input is the Repetier directory of qualified 068812ec (source-identical
at 28584c65 for these excerpts). No checkout modification. The
private fixture substitutes storage/geometry/transport services, not their
contracts. This is not a linked AVR or end-to-end serial qualification.
"""
import argparse
import difflib
import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

PARTS = (
    ('BedMeshGrid.h', 'static inline const char* bedMeshPrefix()', 'static __attribute__((noinline)) void reportBedMeshField(', '358f086c86e21547d402b27d54b967cd1527da17a130304950886070a585d400'),
    ('BedMeshStorage.h', 'bool WorkingBedMesh::loadSector(', 'bool WorkingBedMesh::saveSector(', '4c52ec8c2ddfc86752237f381654b58e5200eeb4ed495035da415f21261e578b'),
    ('BedMeshStorage.h', 'bool WorkingBedMesh::selectSlot(', 'bool WorkingBedMesh::reload(', '1d00e7a40cfb98397a81995a9c7520093b14f5229af23bf157f90ed587f8f776'),
    ('BedMeshStorage.h', 'void WorkingBedMesh::restoreAtStartup(', 'bool WorkingBedMesh::invalidateStoredMarkers(', 'fefd901bf73805f15917d1ddd23e5faf01a19900617eb802063946c5cce6cb69'),
    ('BedMeshCommands.h', 'void adjustBedMesh(', '} // namespace Calibration', 'b99ab52cac31479d2823c509044ec83591713e419a2b717020d25e9425d65af1'),
    ('ZOffsetScan.cpp', 'void ZOffsetScan::initialize()', 'void ZOffsetScan::homeForProbe()', '7db321a7935623980a99320164fcf0cff9a7fe3bca04a74256876c1a8878a627'),
    ('ZOffsetScan.cpp', 'void ZOffsetScan::commitMeshCorrection()', 'void ZOffsetScan::retreatForFinish()', '97ed7c56de7bcb3e07c3c08a7e747ac03d7fd44e3304beac173c0f40b203e6a9'),
    ('ZOffsetScan.cpp', 'static __attribute__((noinline)) bool validIndex', '} // namespace Calibration', '45d8ee1973332898c32142f6e64f6bec3d916dcc00d1c6b9d4e031dfbe69b0d7'),
)
# No additional prints; only existing PSTR arguments. Preserve all numeric
# records, M3902 outcomes, scan-abort catalogue, Error:/Warning: severity.
EDITS = (
    ('BedMeshStorage.h', 'profile unavailable; select Off or scan', 'profile unavailable. Select a valid profile or scan a new mesh.', 2),
    ('BedMeshStorage.h', 'select Off or scan new mesh', 'has no valid slot selection. Select Off or scan a new mesh.', 1),
    ('ZOffsetScan.cpp', 'Scan: free hotend; release filament or wait', 'Scan: Keep the hotend unloaded. Relieve filament tension; allow DMS readings to settle.', 1),
    ('ZOffsetScan.cpp', 'Bed mesh shift out of range', 'Z-offset scan: Invalid or out-of-range bed reference.', 1),
    ('ZOffsetScan.cpp', 'Bed mesh too high for probe start', 'Z-offset scan: Proposed bed reference exceeds probe start limit.', 1),
    ('ZOffsetScan.cpp', 'Warning: clean nozzle and check Z screw', 'Warning: Proposed bed reference above Z=0; clean the nozzle and check the Z screw.', 1),
    ('ZOffsetScan.cpp', 'M3900/M3901: invalid settings', 'M3900/M3901: Invalid settings; use X/Y mesh indices and S (0..100%).', 1),
    ('ZOffsetScan.cpp', 'M3900/M3901: no safe support', 'M3900/M3901: No admissible probe point in the measured area.', 1),
    ('ZOffsetScan.cpp', 'M3900/M3901: S outside 0..100', 'M3900/M3901: S must be 0..100%; previous rate retained.', 1),
    ('ZOffsetScan.cpp', ' Run a bed scan first', ' Select a valid measured bed mesh or run a bed mesh scan.', 1),
)

def extract(src):
    return '\n'.join(src[name][src[name].index(a):src[name].index(b, src[name].index(a))] for name, a, b, _ in PARTS)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('--patch', type=Path, help='write review-only unified diff')
    args = p.parse_args()
    old = {name: (args.source / name).read_text(encoding='utf-8') for name, *_ in PARTS}
    for name, a, b, digest in PARTS:
        part = old[name][old[name].index(a):old[name].index(b, old[name].index(a))]
        assert hashlib.sha256(part.encode()).hexdigest() == digest, (name, a, 'source drift; review before reuse')
    new = old.copy()
    delta = count = 0
    for name, before, after, n in EDITS:
        a, b = f'PSTR("{before}")', f'PSTR("{after}")'
        assert new[name].count(a) == n and b not in new[name]
        new[name] = new[name].replace(a, b)
        delta += (len(after.encode('ascii')) - len(before.encode('ascii'))) * n
        count += n
    reverted = new.copy()
    for name, before, after, n in reversed(EDITS):
        a, b = f'PSTR("{before}")', f'PSTR("{after}")'
        assert reverted[name].count(b) == n
        reverted[name] = reverted[name].replace(b, a)
    assert reverted == old
    if args.patch:
        args.patch.write_text(''.join(''.join(difflib.unified_diff(old[name].splitlines(True), new[name].splitlines(True), 'a/Repetier/'+name, 'b/Repetier/'+name)) for name in old), encoding='utf-8')
    with TemporaryDirectory(prefix='cu065-') as tmp:
        build = Path(tmp)
        for candidate, source in enumerate((old, new)):
            (build / 'handlers.inc').write_text(extract(source), encoding='utf-8')
            exe = build / 'replay'
            subprocess.run([os.environ.get('CXX', 'c++'), '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror', '-fsanitize=undefined,float-cast-overflow', '-fno-sanitize-recover=all', f'-DCANDIDATE={candidate}', '-I', str(build), str(Path(__file__).with_name('transcript.cpp')), '-o', str(exe)], check=True)
            subprocess.run([str(exe)], check=True)
    print(f'{len(PARTS)} SHA256-pinned excerpts; {count} literal occurrences, {delta:+d} source bytes (not linked)')

if __name__ == '__main__':
    main()
