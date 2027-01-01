"""Verify #1956 through #1963 from the two archives or regenerate both reports.

Python 3.11+. Pass the clean checkout of a listed commit and the
same SHA or a local documentation successor in that repository. Optional: phase ZIP, linked-cost ZIP.
The two tests are host models. Neither one measures X44 interrupt latency.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import check_output
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

SOURCE = 'c48c392c0f0d8cd2fa074e57079126c48d5ed70c'
PHASE = '66410e673c04050a3877fd94399451feeb001fb88fdef29dfdf53283b09be427'
COST = 'dd8ea3a603dcd8a61afe83d133327fef1765b9bdc3da0235a9fbefbc534a3462'


BUILDS = {
    SOURCE: (PHASE, COST),
    '64cd6eefc3847c3d96bcda732c37d0db136f45ec': (
        '46e27b97b6513c157e4d6e9bf74d11072cbf18346a3d4e71d7ba8a5543c5219c',
        '3a717d79d323498a70dd216e2b853d67b9ee8f905438596c70f97f82d6308c18'),
    'f37aed6bc53913fe7100cc0869e352e302e53b6a': (
        'e52d22dc40b6e79e38b7ebb13485d0c1e8d6bb7bdb24c812f78af572f31d5774',
        '7a5608e1f0ee5d54768f15c3ccdd98ff3f114b0ddcd883db6dac019ca9192578'),
    '25b4c05f56cc565847e700b24ff268916e51787f': (
        '39e379e877ab1ed5b0b51737ed001a894bad4e6d0c705ae7777d005bffb1057a',
        '8c53be5dd86d6fbbf17acb1f709b32f4e4befa3f673841df582ca54405ab71f7'),
    '40a98a217828e93f432119ed5cdaab15132be397': (
        '7e83893ae22d9790d9f516d968294062e2b23f9c8108c56329d69a2f43f6cd08',
        'c08f28c53120bf156979d6e0f10ef213685e1c967df9433fba4cbeb01652373a'),
    '137bd1678cc3a74fe0a9a078c19d10f6c8c6aee3': (
        'ae9fbc0717ec257f38e1b7ee5df2d001007799ffa4e2b5ca9294a6805f165ca6',
        '931c588af4fd193449f8e204f3aaab3dc307adca48ce47de2ff975984874844d'),
    '28e1858993da11ef2d3a5470f8c3ee63fc26de21': (
        '06e942916d8098a215e7a376f1599f4c23b88c58042824b27bc13d4a36db3585',
        '736a508ab5db809c16a4074411cea69b554ef924f0660f6e739cd8524d6b6e56'),
    '1f6acee1620b7bbcfa29eea233b76f39011e60a2': (
        '96a4386db6f60dcb25dd09f4b82fc7c631ac172ce0a85dec0d43c6df0493aae0',
        'ded6b7e227986030c02dae5ff37c05610a2bab0e666ed0160bc976f369f3d446'),
}


def archive(root, path, source, digest, manifest, result):
    assert sha256(path.read_bytes()).hexdigest() == digest
    with ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None
        assert z.read('checkout-sha.txt') == (source+'\n').encode()
        entries = z.read(manifest).decode().splitlines()
        for row in entries:
            expected, name = row.split('  ')
            assert sha256((root/name).read_bytes()).hexdigest() == expected
        assert z.read(result[0]) == result[1]
        return len(entries)


def check(root, head, *archives):
    def command(*args):
        return check_output(args, cwd=root)

    def git(*args):
        return command('git', *args).decode().strip()

    source = git('rev-parse', 'HEAD')
    phase_pin, cost_pin = BUILDS[source]
    assert not git('status', '--porcelain')
    assert re.fullmatch('[a-f0-9]{40}', head)
    git('merge-base', '--is-ancestor', source, head)
    # Check every intermediate path, including changes reverted by the tip.
    history = git('log', '--format=', '--name-only', '-m', source+'..'+head)
    names = set(history.splitlines()) - {''}
    assert (names or source == head) and all(re.fullmatch(r'coordination/tasks/[^/]+\.md', n) for n in names)
    changes = git('diff', '--name-only', source, head).splitlines()
    assert set(changes) <= names
    with TemporaryDirectory() as work:
        binary = str(Path(work)/'phase')
        command('g++', '-std=c++11', '-O2', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=undefined', '-fno-sanitize-recover=all',
                'tools/task0032/compare-phase-clock-replay.cpp', '-o', binary)
        phase = command(binary)
    cost = command('node', 'tools/task0032/linked-cost-sweep.cjs')
    data = json.loads(cost)
    for key in ('step', 'planner', 'transport'):
        pin = data['provenance'][key]
        assert git('rev-parse', source+':'+pin['path']) == pin['blob']
    assert len(data['rows']) == 1440 and b'no premature admission' in phase
    if archives:
        a, b = archives
        assert archive(root, a, source, phase_pin, 'tool-sha256.txt', ('replay.log', phase)) == 2
        assert archive(root, b, source, cost_pin, 'source-sha256.txt', ('linked-cost-sweep.json', cost)) == 12
    print(head, git('rev-list', '--count', source+'..'+head), len(names), len(changes),
          'archives compared:', bool(archives))
    print(phase.decode().strip())
    print('phase', sha256(phase).hexdigest(), 'cost', sha256(cost).hexdigest())


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) not in (3, 5):
        raise SystemExit(__doc__)
    check(Path(sys.argv[1]), sys.argv[2], *map(Path, sys.argv[3:]))
