"""Regress the EventLog word alias in the X44 native #1380 failure dump.

Supply the reviewed recovery-link.py and the unchanged #1380 native ZIP.
No firmware bytes are emitted. Mutations are confined to audit input.
"""
from hashlib import sha256
from pathlib import Path
import re
import runpy
import sys
from zipfile import ZipFile

ARCHIVE = '21635062b4d98e3a09ef26baff1b47379947270e0372f761c6c468d4b42b275e'


def test(audit, archive):
    assert sha256(archive.read_bytes()).hexdigest() == ARCHIVE
    with ZipFile(archive) as z:
        prefix = 'layout-evidence/native/RF2000-X44-verification-failed/'
        dump = z.read(prefix+'disassembly.txt').decode()
        symbols = z.read(prefix+'symbols.txt').decode()
    assert re.search(r'^0001ff00 A __rf_watchdog_padding_start$', symbols, re.M)
    assert re.search(r'^008017d3 00000004 B heaterResetCookie$', symbols, re.M)
    check = runpy.run_path(str(audit))['verify_watchdog_instructions']
    result = check(dump, 0x17d3, 0x100)
    assert result['proven_parser_table_ranges'] == [['0x12aa0', '0x12ae0']]
    assert [w['address'] for w in result['wdr_sites']] == ['0x51fe','0x32642','0x361f2']
    # Preserve the apparent WDR word while breaking each premise. Also
    # reject actual extra resets at either boundary and direct jumps into
    # the dispatch interior or table (same-function relative destinations).
    changes = [
        ('12a8c', 'e0 32', 'e1 32'),
        ('12a8e', '08 f0', '08 f4'),
        ('12a96', 'e0 5b', 'e1 5b'),
        ('12a9c', '0d 94 af e0', '0d 94 ae e0'),
        ('12aa2', '94 95', '96 95'),
        ('12b50', '6c e0', '6b e0'),
        ('12b52', 'c7 cf', 'c6 cf'),
        ('12a86', '1f 73', 'a8 95'),
        ('12ae0', '61 e0', 'a8 95'),
        ('12b54', '66 e2', 'a8 95'),
        ('12b54', '66 e2', 'a5 cf        rjmp .-182 ; 0x12aa0'),
        ('12b54', '66 e2', '9e cf        rjmp .-196 ; 0x12a92'),
    ]
    for pc, before, replacement in changes:
        line, = re.findall(r'^\s*'+pc+r':[^\n]*', dump, re.M)
        assert before in line
        if 'rjmp ' in replacement or replacement == 'a8 95':
            new = line.split(before)[0] + replacement
            if replacement == 'a8 95':
                new += '        wdr'
        else:
            new = line.replace(before, replacement)
        try:
            check(dump.replace(line, new), 0x17d3, 0x100)
        except AssertionError:
            continue
        raise AssertionError((pc, 'accepted', replacement))
    print('Rejected', len(changes), 'EventLog, control flow and WDR mutations')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    test(*map(Path, sys.argv[1:]))
