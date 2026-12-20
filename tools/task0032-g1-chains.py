"""Require equal #2943 Z/E projections for a foreground-only G1 candidate."""
from collections import defaultdict
import json
import os
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile


def compare(reference, candidate):
    assert candidate.keys() == reference.keys()
    changes = defaultdict(list)
    for key in sorted(reference):
        before, after = reference[key], candidate[key]
        assert before.keys() == after.keys()
        for field in before:
            if after[field] != before[field]:
                changes[key[1], field].append((key[0], key[2], before[field], after[field]))
    for field, rows in sorted(changes.items()):
        print('DIFFERENCE', field, len(rows), str(rows[:2])[:350])
    assert not changes, 'Review changed motion projections before integration'


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    old, new = sys.argv[1:]
    module = runpy.run_path(str(Path(__file__).with_name('task0032-planner-chains.py')))
    read = module['read']
    a = read(old, '32aaa27be99367a2d2836580fc2b2e042d80c9e8',
             'e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870',
             module['EXPECTED_ELF'][1])
    with ZipFile(new) as z:
        targets = json.loads(z.read('summary.json'))['targets']
        elfs = [targets[board]['elf_sha256'] for board in module['BOARDS']]
    b = read(new, os.environ['TARGET_SHA'], os.environ['ZIP_SHA'], elfs)
    compare(a, b)
    print('PASS 264 Z and 136 E projections equal to #2943. No release proof.')
