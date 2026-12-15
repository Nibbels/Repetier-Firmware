#!/usr/bin/env python3
"""Collect disjoint batches for the complete Task0032 comparisons.

No firmware build and no aggregate pass here. Reassemble the batches and
run the original full-set checks including the eight forced stalls. Pass
the separately pinned fixed or changing ADC checkout as the first argument.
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


def jobs(bench, series):
    offsets = (640, 4096, 16000)
    if series == 'ramp':
        # Keep the original three offsets and zero distinct. Importing the
        # local trial module would change the canonical checker's SHA.
        edges = (1, 80, 160, 320, 480, 800, 1280, 2048, 4800, 8000, 12000,
                 15360, 15920, 16080, 16640, 32000)
        for delay in (0, *offsets):
            for mode, feed in (('on', 44), ('off', 60), ('on', 60)):
                yield 'ramp', ('RF2000', 'sweep', mode, feed, 940, delay)
        for delay in edges:
            yield 'ramp', ('RF2000', 'sweep', 'on', 60, 940, delay)
        return
    for job in bench.cases():
        yield 'joint', job
    for board in bench.BOARDS:
        for feed in (75, 150):
            yield 'stall', (board, 'stall', 'on', feed, 0, 0)
    for delay in offsets:
        for mode, feeds in (('on',(37,38,40,41,42,44,50)),('off',(39,40,42,44,50))):
            for feed in feeds:
                yield 'phase', ('RF2000','sweep',mode,feed,940,delay)
        for feed in (60, 75):
            for mode in ('off','on'):
                yield 'high', ('RF2000','sweep',mode,feed,940,delay)


def filename(bench, item):
    folder, job = item
    if folder == 'stall':
        return Path('joint') / f'stall-{job[0]}-{job[3]}.z'
    return Path(folder) / bench.name(job)


def invocation(bench, job):
    board, kind, mode, feed, finish, delay = job
    opts = ['--feed',str(feed)]
    if kind == 'stall':
        return [bench.HERE/'g1_progress_stall.py', *opts, '--board', board]
    opts.extend(['--advance', mode])
    if kind == 'sweep':
        return [bench.HERE/'g1_combined_sweep.py', *opts, '--offset', str(delay)]
    opts.extend(['--board', board, '--kind', kind])
    if kind in ('long', 'control'):
        return [bench.HERE/'g1_combined_long.py', *opts]
    return [bench.HERE/'g1_combined.py', *opts, '--power', '--finish', str(finish),
            '--start', str(65536+delay)]


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    p = ArgumentParser(description=__doc__)
    p.add_argument('bench', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('series', choices=('fixed','ramp'))
    p.add_argument('part', type=int)
    p.add_argument('--jobs', type=int, default=4)
    p.add_argument('--list', action='store_true')
    a = p.parse_args()
    src = (a.bench/'tools/task0032').resolve()
    sys.path.insert(0, str(src))
    import g1_combined_matrix as bench
    assert bench.HERE == src
    tasks = list(jobs(bench, a.series))
    import g1_combined_check
    assert (bench.SHA, bench.DIGEST) == (g1_combined_check.SHA, g1_combined_check.DIGEST)
    count, parts = (28, 4) if a.series == 'ramp' else (164, 10)
    assert len(tasks) == len({filename(bench, job) for job in tasks}) == count
    assert 0 <= a.part < parts and a.jobs > 0
    chosen = tasks[a.part::parts]
    if a.list:
        for item in chosen:
            print(filename(bench, item), *invocation(bench, item[1]))
        return
    archive = a.archive.resolve()
    out = a.out.resolve()
    assert not out.is_relative_to(src.parents[1])
    assert sha256(archive.read_bytes()).hexdigest() == bench.DIGEST
    with TemporaryDirectory() as evidence:
        with ZipFile(archive) as z:
            assert len(z.namelist()) == len(set(z.namelist()))
            summary = json.loads(z.read('summary.json'))
            assert summary['sha'] == bench.SHA and not summary['failures']
            z.extractall(evidence)

        def collect(item):
            folder, job = item
            board, kind, mode, feed, _, delay = job
            path = out / filename(bench, item)
            path.parent.mkdir(parents=True, exist_ok=True)
            assert not path.exists()
            subprocess.run([sys.executable, '-B', *invocation(bench, job),
                            '--archive', archive, '--evidence', evidence, '--out', path], check=True)
            elf = summary['targets'][board]['elf_sha256']
            if folder == 'stall':
                bench.stall.verify(path, board, feed, elf)
                print(path.name, 'forced cut', sha256(path.read_bytes()).hexdigest(), flush=True)
            else:
                row = bench.verify(path, job, elf)
                assert row['status'] in ('completed', 'rx-loss')
                print(folder, path.name, row['status'], row['captureSha256'], flush=True)
        with ThreadPoolExecutor(a.jobs) as pool:
            list(pool.map(collect, chosen))


if __name__ == '__main__':
    main()
