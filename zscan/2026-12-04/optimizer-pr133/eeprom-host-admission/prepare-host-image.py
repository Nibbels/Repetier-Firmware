import argparse
import hashlib
import json
from pathlib import Path
import runpy
from zipfile import ZIP_DEFLATED, ZipFile


def main():
    parser = argparse.ArgumentParser(description='Package verified RF2000v2 native inputs for the warm host-scan replay.')
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--native', required=True, type=Path)
    parser.add_argument('--image', required=True, type=Path)
    parser.add_argument('--transport', required=True, type=Path)
    args = parser.parse_args()
    board = 'RF2000v2'
    base = args.native
    directory = base / board
    summary = json.loads((base / 'summary.json').read_text())
    assert not summary['failures']
    elf = (directory / 'build/Repetier.ino.elf').read_bytes()
    disassembly = (directory / 'disassembly.txt').read_bytes()
    elf_sha = hashlib.sha256(elf).hexdigest()
    assert elf_sha == summary['targets'][board]['elf_sha256']
    with ZipFile(args.image, 'w', ZIP_DEFLATED) as archive:
        for member in ('summary.json', f'{board}/symbols.txt', f'{board}/disassembly.txt',
                       f'{board}/build/Repetier.ino.elf', f'{board}/build/Repetier.ino.hex'):
            archive.write(base / member, member)
    audit = runpy.run_path(str(args.repo / 'tools/task0032/current-transport-linked.py'))['prior']
    rx = audit['path_set'](disassembly.decode(), 25)
    tx = audit['path_set'](disassembly.decode(), 26)
    assert all(len(p['status_reads']) == len(p['read_complete']) == 1 and
               p['status_reads'][0] < p['read_complete'][0] for p in rx)
    assert all(len(p['write_complete']) <= 1 for p in tx)
    result = dict(elf_sha256=elf_sha, disassembly_sha256=hashlib.sha256(disassembly).hexdigest(),
                  rx=audit['summarize'](rx), udre=audit['summarize'](tx),
                  rx_max_cycles=max(p['cycles'] for p in rx), udre_max_cycles=max(p['cycles'] for p in tx))
    args.transport.write_text(json.dumps(dict(candidate_sha=summary['sha'], boards={board: result}),
                                         indent=2) + '\n')


if __name__ == '__main__':
    main()
