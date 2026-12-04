#!/usr/bin/env python3
import argparse
import json
from pathlib import Path


BOOTLOADER_START = 0x3E000
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
BASE = 'b168c1a5604b3b05fe3c98d2b9ed087341d03975'
MERGE = '73423f514c995be735e607614b561d6144ab946b'


def load(stem, board, sha):
    report = json.loads(stem.with_name(f'{stem.name}-{board}').joinpath('summary.json').read_text())
    assert report['sha'] == sha and report['profile'] == 'native-avr-recovery'
    assert not report['failures']
    row = report['targets'][board]
    padding = row['recovery_verification']['padding_bytes']
    gap = BOOTLOADER_START - 1 - int(row['recovery_verification']['last_application_byte'], 16)
    assert padding >= 256 and gap >= 256
    return {
        'avr_gcc_sha256': report['toolchain_sha256']['avr-gcc'],
        'bootloader_sha256': report['bootloader_fixture_sha256'],
        'raw_flash_bytes': row['flash_bytes'] - padding,
        'external_gap_bytes': gap,
        'internal_padding_bytes': padding,
        'static_sram_bytes': row['global_sram_bytes'],
        'elf_sha256': row['elf_sha256'],
        'hex_sha256': row['image_sha256']['Repetier.ino.hex'],
    }


def main():
    parser = argparse.ArgumentParser(description='Compare four pinned native recovery builds')
    parser.add_argument('base_prefix', type=Path)
    parser.add_argument('merge_prefix', type=Path)
    args = parser.parse_args()
    boards = {}
    for board in BOARDS:
        base = load(args.base_prefix, board, BASE)
        merge = load(args.merge_prefix, board, MERGE)
        for key in ('avr_gcc_sha256', 'bootloader_sha256'):
            assert base[key] == merge[key]
        boards[board] = {
            'base': base,
            'merge': merge,
            'raw_flash_delta_bytes': merge['raw_flash_bytes'] - base['raw_flash_bytes'],
            'static_sram_delta_bytes': merge['static_sram_bytes'] - base['static_sram_bytes'],
        }
    print(json.dumps({'base': BASE, 'tested_merge': MERGE, 'boards': boards}, indent=2))


if __name__ == '__main__':
    main()
