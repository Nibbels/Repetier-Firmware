"""Cross-check #2976 and #2977 from the two canonical ZIPs in that order.

Set PYTHONPATH to tools/task0032 and tools/task0034. Compare the candidate
against the digest-bound previous switch tables and direct register sites.
The archived decoder, CRT and ABI assumptions of h3_control still apply.
This is a relative check. No proof of arbitrary pointer stores, conservative
stack use, the completeness of reachability or physical output timing.
"""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
import os
from unittest.mock import patch
from zipfile import ZipFile

import h3_flow as h3

junction = runpy.run_path(str(Path(__file__).with_name('task0032-junction-images.py')))
OLD = '4e4870942e02e6897d69dd43316d119885a1c26c'
NEW = 'f3eb2e0e0b90f65de5eb040e3f81317a1f583374'
BASE = '8fc55adba0b83ab750886f2895a91be606c6b91410389e8cff8be48643e4ab13'
DIGEST = '2ea7914b817afb25c22cbf0f65a5710eb5c69aea96fc82b444815b492f253c44'
FILTER = 'a12ffa57325dd66c60916ec7986a286efdde93176cef6826ee1ed7b69152f024'


def reference_shape(z, board, row):
    ctl = h3.ctl
    image = ctl.CRT['elf_text'](z.read(board + '/build/Repetier.ino.elf'))
    listing = z.read(board + '/disassembly.txt').decode()
    ins, tables, labels = ctl.FG.decode_linked(listing, board, image)
    cert = ctl.SWITCH['prove_tables'](ins, tables, labels, ctl.FG.target)
    return ctl.shape_digest(ctl.shape_rows(cert, row['verifiedSwitchTableRanges'], ins, labels))


def direct(z, board, target, row):
    with patch.object(h3, 'ELF', {board: target['elf_sha256']}), \
         patch.object(h3, 'FLOW', row['sourceOwnershipFingerprint']):
        return h3.scan(z, board, False, {})


def main(before, after):
    assert sha256(before.read_bytes()).hexdigest() == BASE
    assert sha256(after.read_bytes()).hexdigest() == DIGEST
    with ZipFile(before) as a, ZipFile(after) as b:
        x, y = junction['inspect'](a, OLD), junction['inspect'](b, NEW)
        for group in ('REVOKE', 'CLOCKS', 'TIMER01', 'PORTS'):
            os.environ['H3_' + group] = '1'
        h3.ctl.SWITCH['self_test']()
        for board in h3.ctl.BOARDS:
            u, v = h3.sources(a, board), h3.sources(b, board)
            assert len(u) == 200 and u.keys() == v.keys()
            assert [k for k in u if u[k] != v[k]] == ['MotionPlanner.cpp']
            for source, expected in ((u, junction['PAIR']), (v, FILTER)):
                assert sha256(source['MotionPlanner.cpp'].split(b'\n', 1)[1]).hexdigest() == expected
            junction['compare_caps'](x[2][board], y[2][board])
            shape = reference_shape(a, board, x[1][board])
            with patch.dict(h3.ctl.SHAPE, {board: shape}):
                h3.ctl.check_board(b, board, y[1][board], y[0][board])
            old = direct(a, board, x[0][board], x[1][board])
            new = direct(b, board, y[0][board], y[1][board])
            if old != new:
                print('removed', old-new, 'added', new-old, flush=True)
            h3.check(old, new)
            site = next(k for k in new if k[-1])
            for i, wrong in enumerate(('unknown', site[1]+2, 'other', 'mov', '0000', False)):
                changed = new.copy()
                del changed[site]
                changed[site[:i] + (wrong,) + site[i+1:]] = 1
                h3.ctl.reject(h3.check, old, changed)
            print(board, shape, '117 matched sites, 6 controls, releaseProof=False', flush=True)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*map(Path, sys.argv[1:]))
