#!/usr/bin/env python3
"""Collect extra RF2000 phases for a subsequent complete verify-only pass.

This task-only runner produces individual captures, never a qualification
result. Check the complete set with g1_rx_phases.py and g1_rx_high.py.
"""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from g1_combined_matrix import DIGEST, HERE, SHA, name, verify


def phases():
    for delay in (640, 4096, 16000):
        for mode, feeds in (('on',(37,38,40,41,42,44,50)),('off',(39,40,42,44,50))):
            for feed in feeds:
                yield 'phase', ('RF2000','sweep',mode,feed,940,delay)
        for feed in (60, 75):
            for mode in ('off','on'):
                yield 'high', ('RF2000','sweep',mode,feed,940,delay)


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    p = ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('part', type=int, choices=range(4))
    p.add_argument('--jobs', type=int, default=4)
    p.add_argument('--list', action='store_true')
    a = p.parse_args()
    jobs = list(phases())
    assert len(jobs) == len({name(job) for _, job in jobs}) == 48
    # Four lots of twelve, each covering all three delays.
    chosen = jobs[a.part::4]
    assert len(chosen) == 12 and a.jobs > 0
    if a.list:
        for folder, job in chosen:
            print(folder, name(job))
        return
    archive = a.archive.resolve()
    out = a.out.resolve()
    assert not out.is_relative_to(HERE.parents[1])
    assert sha256(archive.read_bytes()).hexdigest() == DIGEST
    with TemporaryDirectory() as evidence:
        with ZipFile(archive) as z:
            assert len(z.namelist()) == len(set(z.namelist()))
            summary = json.loads(z.read('summary.json'))
            assert summary['sha'] == SHA and not summary['failures']
            z.extractall(evidence)

        def collect(item):
            folder, job = item
            board, kind, mode, feed, _, delay = job
            path = out / folder / name(job)
            path.parent.mkdir(parents=True, exist_ok=True)
            assert not path.exists()
            subprocess.run([sys.executable, '-B', HERE/'g1_combined_sweep.py',
                            '--archive', archive, '--evidence', evidence, '--out', path,
                            '--advance', mode, '--feed', str(feed), '--offset', str(delay)], check=True)
            row = verify(path, job, summary['targets'][board]['elf_sha256'])
            assert row['status'] in ('completed', 'rx-loss')
            print(folder, path.name, row['status'], row['captureSha256'], flush=True)
        with ThreadPoolExecutor(a.jobs) as pool:
            list(pool.map(collect, chosen))


if __name__ == '__main__':
    main()
