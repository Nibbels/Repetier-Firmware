"""Reapply the complete pair inventory to #2943/#1379 without changing #2935."""
from pathlib import Path
import sys
from zipfile import ZipFile

import distribution_inputs as inventory


def run(canonical, native):
    inventory.SOURCE = '32aaa27be99367a2d2836580fc2b2e042d80c9e8'
    inventory.CANONICAL = 'e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870'
    inventory.NATIVE = '7f755af39582d67821e516c1810fa16b62df562c7d9f183362880485603c0964'
    assert inventory.digest(canonical.read_bytes()) == inventory.CANONICAL
    assert inventory.digest(native.read_bytes()) == inventory.NATIVE
    with ZipFile(canonical) as c, ZipFile(native) as n:
        inventory.review(c, n)
        for z, count in ((c, 77), (n, 51)):
            assert z.testzip() is None
            for board in inventory.BOARDS:
                deps = [z.read(f) for f in z.namelist()
                        if f.startswith(board + '/build/') and f.endswith('.d')]
                assert len(deps) == count
                for path in (b'tools/task0032/', b'tools/task0033/', b'research/task0032-', b'/tests/'):
                    assert not any(path in d for d in deps)
                for header in (b'PreparedDirectProfile.h', b'StopTailEnergy.h'):
                    assert sum(header in d for d in deps) == 42
                print('DEPS', board, count, 'production headers 42 each')
        for line in n.read('task0044/diagonal-long.txt').decode().splitlines():
            if 'RF1000' in line:
                print('DIAGONAL', line[:480])


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit('Require assertions, canonical ZIP and native ZIP')
    run(*map(Path, sys.argv[1:]))
