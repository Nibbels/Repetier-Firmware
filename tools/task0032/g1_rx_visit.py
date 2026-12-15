"""Model-only visit-length experiment on the warm wide RF2000 build.

Host credit remains 127. Change only the decoded immediate for the ordinary
readFrame visit counter, keeping addresses, instruction costs and clocks.
The original firmware and ELF do not contain this setting. Results are
sensitivity probes only and must not enter the canonical result set.
"""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import zlib

from g1_rx_cadence import settle
from g1_rx_ring import edit, run


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    mode, limit = sys.argv[1:]
    assert mode in ('on', 'off') and limit in ('127', '191', '255')
    build = Path('build-wide')
    kind = f'wide-model{limit}-{mode}-fixed'
    target = Path(f'{kind}-64')
    assert not target.exists()
    with tempfile.TemporaryDirectory() as tmp:
        meter = Path(tmp) / 'meter'
        shutil.copytree('wide-fixed-64', meter, ignore=shutil.ignore_patterns('.git', '__pycache__'))
        src = meter / 'tools/task0032'
        settle(src)
        probe = """
    assert summary['targets'][board]['elf_sha256']=='6f8d695b27446f9a04ed3ea965bb32b03ea8e335aaee8f2e0badc88732543445'
    assert image.symbols['GCodeInput::readFrame()']==0x141ca
    old=image.code[0x1433c]
    assert old[:3]==(2,'ldi',('r16','0x7F')), old
    assert image.code[0x143ac][:3]==(2,'subi',('r16','0x01'))
    image.code[0x1433c]=(2,'ldi',('r16','0x%02X'))+old[3:]
""" % int(limit)
        edit(src / 'g1_combined_sweep.py', [
            ('    assert summary[\'sha\']==SHA', '    assert summary[\'sha\']==SHA'+probe),
            ('doc=dict(sources=sources', f'doc=dict(modelOnly=True, simulatedVisit={limit}, sources=sources')])
        target.symlink_to(meter, target_is_directory=True)
        try:
            run(kind, 64, mode, 75, 0, build.with_suffix('.zip'), build)
        finally:
            target.unlink()
    path = Path('pairs') / target / f'RF2000.sweep.{mode}.75.z'
    doc = json.loads(zlib.decompress(path.read_bytes()))
    assert doc['modelOnly'] and not doc['releaseProof'] and doc['simulatedVisit'] == int(limit)


if __name__ == '__main__':
    main()
