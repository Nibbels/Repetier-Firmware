#!/usr/bin/env python3
"""Archive proof inputs compactly and reconstruct the exact Canonical listing bytes."""

import argparse
import hashlib
import io
import json
import lzma
from pathlib import Path
import subprocess
import tarfile
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
ELF = 'build/Repetier.ino.elf'
HEX = 'build/Repetier.ino.hex'
SYMBOLS = 'symbols.txt'
LISTING = 'disassembly.txt'
TOOLS = ('avr-objcopy', 'avr-nm', 'avr-objdump')
REPORTS = ('summary.json', 'a73-linked.json', 'task0032/irq-cpu.json', 'task0032/uart-wire-bound.json')
SKETCH = ('HAL.cpp', 'Ui.cpp', 'Motion.h', 'Motion.cpp', 'StepExecutor.cpp', 'CompareDeadline.h',
          'ScanProbe.cpp', 'ScanSettings.cpp', 'ScanSettings.h', 'PressureMeasurement.h')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(data):
    return (json.dumps(data, indent=2) + '\n').encode()


def save_reports(out, files):
    with tarfile.open(out, mode='w:xz', preset=9) as archive:
        for name, data in files.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))


def write_zip(path, files):
    with ZipFile(path, 'w') as archive:
        for name, data in files.items():
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            archive.writestr(info, data, compress_type=ZIP_DEFLATED)


def listing_without_source(avr_bin, elf, banner):
    listing = subprocess.check_output([avr_bin / 'avr-objdump', '-h', '-d', '-C', '-z', elf])
    blank, path_line, rest = listing.split(b'\n', 2)
    assert not blank and path_line.endswith(b':     file format elf32-avr')
    return b'\n'.join((blank, banner.encode(), rest))


def pin(artifact, sha, commit, avr_bin, out):
    assert digest(artifact.read_bytes()) == sha
    out.mkdir(parents=True, exist_ok=True)
    with ZipFile(artifact) as archive, tempfile.TemporaryDirectory(prefix='rfx-scan-pin-') as scratch:
        reports = {member: archive.read(member) for member in REPORTS}
        assert json.loads(reports['summary.json'])['sha'] == commit
        assert not json.loads(reports['summary.json'])['failures']
        boards = {}
        elf = Path(scratch) / 'Repetier.ino.elf'
        bare = Path(scratch) / 'bare'
        annotated = Path(scratch) / 'annotated'
        for board in BOARDS:
            files = {name: archive.read(f'{board}/{name}') for name in (ELF, HEX, SYMBOLS, LISTING)}
            banner = files[LISTING].split(b'\n', 2)[1].decode()
            boards[board] = {
                'sha256': {name: digest(raw) for name, raw in files.items()},
                'listing_banner': banner,
            }
            (out / f'{board}.elf.xz').write_bytes(lzma.compress(files[ELF], preset=9))
            elf.write_bytes(files[ELF])
            bare.write_bytes(listing_without_source(avr_bin, elf, banner))
            annotated.write_bytes(files[LISTING])
            # Canonical's -S can interleave source from vanished temporary
            # directories. Store those exact differences, not a second ELF.
            diff = subprocess.run(['diff', '-U0', '--label', 'bare', '--label', 'annotated',
                                   bare, annotated], capture_output=True)
            assert diff.returncode in (0, 1)
            reports[f'listing/{board}.patch'] = diff.stdout
            member = f'{board}/verification.json'
            reports[member] = archive.read(member)
            for name in SKETCH:
                member = f'{board}/build/sketch/{name}'
                reports[member] = archive.read(member)
    save_reports(out / 'ci-inputs.tar.xz', reports)
    manifest = {
        'tested_commit': commit, 'canonical_artifact_sha256': sha, 'boards': boards,
        'tools_sha256': {tool: digest((avr_bin / tool).read_bytes()) for tool in TOOLS},
        'reports_sha256': {name: digest(data) for name, data in reports.items()},
    }
    (out / 'image-manifest.json').write_bytes(json_bytes(manifest))


def reconstruct(inputs, avr_bin, out):
    manifest = json.loads((inputs / 'image-manifest.json').read_text())
    for tool, checksum in manifest['tools_sha256'].items():
        assert digest((avr_bin / tool).read_bytes()) == checksum, tool
    files = {}
    with tarfile.open(inputs / 'ci-inputs.tar.xz') as archive:
        assert set(archive.getnames()) == set(manifest['reports_sha256'])
        for name, checksum in manifest['reports_sha256'].items():
            data = archive.extractfile(name).read()
            assert digest(data) == checksum, name
            files[name] = data
    with tempfile.TemporaryDirectory(prefix='rfx-scan-images-') as scratch:
        elf = Path(scratch) / 'Repetier.ino.elf'
        hex_file = elf.with_suffix('.hex')
        for board in BOARDS:
            row = manifest['boards'][board]
            elf.write_bytes(lzma.decompress((inputs / f'{board}.elf.xz').read_bytes()))
            subprocess.run([avr_bin / 'avr-objcopy', '-O', 'ihex', '-R', '.eeprom', elf, hex_file], check=True)
            symbols = subprocess.check_output([avr_bin / 'avr-nm', '-a', '-S', '-C', elf])
            bare = Path(scratch) / 'bare'
            bare.write_bytes(listing_without_source(avr_bin, elf, row['listing_banner']))
            annotation = files.pop(f'listing/{board}.patch')
            if annotation:
                subprocess.run(['patch', '--quiet', '--fuzz=0', str(bare)],
                               input=annotation, check=True)
            listing = bare.read_bytes()
            board_files = {ELF: elf.read_bytes(), HEX: hex_file.read_bytes(), SYMBOLS: symbols, LISTING: listing}
            for name, data in board_files.items():
                assert digest(data) == row['sha256'][name], (board, name)
                files[f'{board}/{name}'] = data
    write_zip(out, files)
    print(digest(out.read_bytes()), out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--avr-bin', required=True, type=Path)
    modes = parser.add_subparsers(dest='mode', required=True)
    create = modes.add_parser('pin')
    create.add_argument('artifact', type=Path)
    create.add_argument('--sha256', required=True)
    create.add_argument('--commit', required=True)
    create.add_argument('--out', required=True, type=Path)
    restore = modes.add_parser('restore')
    restore.add_argument('inputs', type=Path)
    restore.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    if args.mode == 'pin':
        pin(args.artifact, args.sha256, args.commit, args.avr_bin.resolve(), args.out)
    else:
        reconstruct(args.inputs, args.avr_bin.resolve(), args.out)


if __name__ == '__main__':
    main()
