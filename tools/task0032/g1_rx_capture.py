#!/usr/bin/env python3
"""Collect disjoint batches for the complete Task0032 comparisons.

No firmware build. For --assemble, use the Actions run inventory and collect
only this run’s disjoint partitions. For individual capture jobs pass
the separately pinned fixed or changing ADC checkout as the first argument.
"""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import zlib

PARTITIONS = {'ramp': (28, 4), 'fixed': (164, 10), 'paired': (116, 10), 'ratio': (16, 4)}


def jobs(bench, series):
    offsets = (640, 4096, 16000)
    if series == 'ratio':
        for mode in ('off','on'):
            for timing in ('ratios','bursts'):
                for board in bench.BOARDS:
                    yield 'ratio', (board, timing, mode, None, None, None)
        return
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
    if series == 'paired':
        return
    for delay in offsets:
        for mode, feeds in (('on',(37,38,40,41,42,44,50)),('off',(39,40,42,44,50))):
            for feed in feeds:
                yield 'phase', ('RF2000','sweep',mode,feed,940,delay)
        for feed in (60, 75):
            for mode in ('off','on'):
                yield 'high', ('RF2000','sweep',mode,feed,940,delay)


def filename(bench, item):
    folder, job = item
    if folder == 'ratio':
        return Path(folder) / f'{job[0]}-{job[1]}-{job[2]}.json'
    if folder == 'stall':
        return Path('joint') / f'stall-{job[0]}-{job[3]}.z'
    return Path(folder) / bench.name(job)


def invocation(bench, job):
    board, kind, mode, feed, finish, delay = job
    if kind in ('ratios','bursts'):
        return [bench.HERE/'g1_stream_linked.py', '--board', board,
                '--case', 'xe-eight-128-'+kind+'-'+mode,
                '--archive-sha256', bench.DIGEST, '--tested-sha', bench.SHA]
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


def tasks_for(bench, series):
    tasks = list(jobs(bench, series))
    count, parts = PARTITIONS[series]
    assert len(tasks) == len({filename(bench, job) for job in tasks}) == count
    return tasks, count, parts


def partitions(bench, sha):
    expected = {}
    seen = set()
    for series in ('paired', 'ratio'):
        tasks, _, parts = tasks_for(bench, series)
        for part in range(parts):
            names = {str(filename(bench, item)) for item in tasks[part::parts]}
            assert seen.isdisjoint(names)
            seen.update(names)
            expected[f'rx-{series}-{sha}-{part}'] = names
    assert len(seen) == 108 + 8 + 16
    return expected


def unpack(artifact, archive, names, out):
    assert not artifact['expired'] and archive.stat().st_size == artifact['size_in_bytes']
    digest = sha256(archive.read_bytes()).hexdigest()
    assert artifact['digest'] == 'sha256:' + digest
    hashes = {}
    with ZipFile(archive) as z:
        assert len(z.namelist()) == len(names) and set(z.namelist()) == names
        for member in sorted(names):
            path = out / member
            path.parent.mkdir(parents=True, exist_ok=True)
            data = z.read(member)
            with path.open('xb') as f:
                f.write(data)
            hashes[member] = sha256(data).hexdigest()
    return dict(id=artifact['id'], sha256=digest, hashes=hashes)


def assemble(bench, out):
    repo, run, sha = (os.environ[k] for k in ('GITHUB_REPOSITORY', 'GITHUB_RUN_ID', 'GITHUB_SHA'))
    inventory = json.loads(subprocess.check_output(
        ['gh', 'api', f'repos/{repo}/actions/runs/{run}/artifacts?per_page=100']))
    expected = partitions(bench, sha)
    receipts = {}
    with TemporaryDirectory() as work:
        for artifact in inventory['artifacts']:
            name = artifact['name']
            if name not in expected:
                continue
            assert name not in receipts
            artifact_id = int(artifact['id'])
            archive = Path(work) / f'{artifact_id}.zip'
            with archive.open('xb') as f:
                subprocess.run(['gh', 'api', f'repos/{repo}/actions/artifacts/{artifact_id}/zip'],
                               stdout=f, check=True)
            receipts[name] = unpack(artifact, archive, expected[name], out)
            print(name, artifact_id, receipts[name]['sha256'], flush=True)
    assert receipts.keys() == expected.keys(), expected.keys() - receipts.keys()
    with (out / 'partitions.json').open('x') as f:
        json.dump(dict(testedMerge=bench.SHA, archiveSha256=bench.DIGEST, workflow=sha,
                       run=run, partitions=receipts, releaseProof=False), f, indent=2)


def stalls(bench, summary, out):
    from g1_rx_joint_check import controls
    checked = []
    failures = []
    for item in jobs(bench, 'paired'):
        kind, (board, _, _, feed, _, _) = item
        if kind != 'stall':
            continue
        path = out / filename(bench, item)
        elf = summary['targets'][board]['elf_sha256']
        doc = json.loads(zlib.decompress(path.read_bytes()))
        try:
            row = bench.stall.verify(path, board, feed, elf)
            assert row['rejected'] == 7 and controls(bench.stall, doc) == row['cut']
        except AssertionError:
            # Early guard cuts need an independent witness on the new image.
            # Do not reuse the old X44 PC, grant credit for a missing flag,
            # or lose evidence for the remaining seven cases.
            cut = doc['cut']
            failures.append(dict(file=path.name, capture=sha256(path.read_bytes()).hexdigest(),
                                 fault=cut['fault'], flag5=cut['flag5'], timer5=cut['timer5'],
                                 deadline5=cut['deadline5'], clock=cut['clock']))
            print('Unverified cut:', failures[-1], flush=True)
            continue
        checked.append(dict(row, rejectedPrefix=5))
        print(path.name, row['cut']['pinLow'] - row['cut']['deadline'],
              'cycles past deadline, rejected 7+5', flush=True)
    with (out / 'stalls.json').open('x') as f:
        json.dump(dict(testedMerge=bench.SHA, archiveSha256=bench.DIGEST, verified=checked,
                       unverified=failures, releaseProof=False), f, indent=2)
    assert not failures and len(checked) == 8, failures


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    p = ArgumentParser(description=__doc__)
    p.add_argument('bench', type=Path)
    p.add_argument('archive', type=Path)
    p.add_argument('out', type=Path)
    p.add_argument('series', choices=PARTITIONS, nargs='?')
    p.add_argument('part', type=int, nargs='?')
    action = p.add_mutually_exclusive_group()
    action.add_argument('--assemble', action='store_true')
    action.add_argument('--stalls', action='store_true')
    p.add_argument('--jobs', type=int, default=4)
    p.add_argument('--list', action='store_true')
    p.add_argument('--indices', help='Only missing members of a previously collected set')
    p.add_argument('--parts', type=int, help='Number of partitions for that subset')
    a = p.parse_args()
    src = (a.bench/'tools/task0032').resolve()
    sys.path.insert(0, str(src))
    import g1_combined_matrix as bench
    assert bench.HERE == src
    import g1_combined_check
    assert (bench.SHA, bench.DIGEST) == (g1_combined_check.SHA, g1_combined_check.DIGEST)
    if a.assemble or a.stalls:
        assert a.series is a.part is a.indices is a.parts is None and not a.list
        assert sha256(a.archive.read_bytes()).hexdigest() == bench.DIGEST
        with ZipFile(a.archive) as z:
            summary = json.loads(z.read('summary.json'))
        assert summary['sha'] == bench.SHA and not summary['failures']
        if a.assemble:
            return assemble(bench, a.out)
        sys.path.append(str(Path(os.environ['GITHUB_WORKSPACE']) / 'diagnosis/tools/task0032'))
        return stalls(bench, summary, a.out)
    if a.series is None or a.part is None:
        p.error('capture requires series and part')
    tasks, count, parts = tasks_for(bench, a.series)
    if a.indices:
        indices = [int(i) for i in a.indices.split(',')]
        assert indices == sorted(set(indices)) and 0 <= min(indices) <= max(indices) < count
        tasks = [tasks[i] for i in indices]
        assert a.parts and 1 <= a.parts <= len(tasks)
        parts = a.parts
    else:
        assert a.parts is None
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
            if folder == 'ratio':
                # Run g1_ratio_matrix --verify-only on the full reassembled set.
                print(path.name, sha256(path.read_bytes()).hexdigest(), flush=True)
            elif folder == 'stall':
                bench.stall.verify(path, board, feed, elf)
                print(path.name, 'forced cut', sha256(path.read_bytes()).hexdigest(), flush=True)
            else:
                row = bench.verify(path, job, elf)
                assert row['status'] in ('completed', 'rx-loss')
                if a.series == 'paired':
                    assert row['status'] == 'completed', (job, row['status'])
                print(folder, path.name, row['status'], row['captureSha256'], flush=True)
        with ThreadPoolExecutor(a.jobs) as pool:
            list(pool.map(collect, chosen))


if __name__ == '__main__':
    main()
