#!/usr/bin/env python3
"""Exercise the actual board scheduler with small real spawned processes.

Full original/serial/parallel AVR report equality is a separate linked check.
These tests cover scheduling, process isolation, failure and publication only.
"""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools/task0032'))
replay = importlib.import_module('advance-debt-linked')
SENTINEL = 'fresh process'


def ordered_probe(task):
    board, directory, wait = task
    marker = Path(directory) / 'second-completed'
    if wait:
        deadline = time.monotonic() + 10
        while not marker.exists():
            if time.monotonic() >= deadline:
                raise RuntimeError('second worker never completed')
            time.sleep(0.01)
    result = dict(board=board, pid=os.getpid(), sentinel=SENTINEL,
                  completed=time.monotonic_ns())
    if not wait:
        marker.write_text(str(result['completed']))
    return result


def failing_probe(task):
    if task == 'exception':
        raise RuntimeError('directed board failure')
    if task == 'process-exit':
        os._exit(17)
    return task


def rejected(function, exception):
    try:
        function()
    except exception:
        return
    raise AssertionError('failure was not propagated')


def process_order_and_isolation(directory):
    global SENTINEL
    SENTINEL = 'parent-only mutation'
    result = replay.run_board_jobs(ordered_probe,
        [('first', str(directory), True), ('second', str(directory), False)], 2)
    assert [row['board'] for row in result] == ['first', 'second']
    assert result[1]['completed'] < result[0]['completed']
    assert len({row['pid'] for row in result}) == 2
    assert all(row['pid'] != os.getpid() for row in result)
    assert all(row['sentinel'] == 'fresh process' for row in result)
    serial = replay.run_board_jobs(ordered_probe,
        [('serial', str(directory), False)], 1)
    assert serial[0]['pid'] == os.getpid()
    assert serial[0]['sentinel'] == SENTINEL


def worker_failures():
    for jobs in (1, 2):
        rejected(lambda: replay.run_board_jobs(failing_probe,
            ['healthy', 'exception'], jobs), RuntimeError)
    from concurrent.futures.process import BrokenProcessPool
    rejected(lambda: replay.run_board_jobs(failing_probe,
        ['healthy', 'process-exit'], 2), BrokenProcessPool)
    rejected(lambda: replay.run_board_jobs(failing_probe, [], 0), ValueError)


def atomic_publication(directory):
    output = directory / 'report.json'
    output.write_text('previous complete report\n')
    rejected(lambda: replay.write_report(output, {'unserializable': object()}),
             TypeError)
    assert output.read_text() == 'previous complete report\n'
    assert sorted(p.name for p in directory.iterdir()) == ['report.json']
    report = {'boards': {'first': {'value': 1}, 'second': {'value': 2}},
              'releaseProof': False}
    replay.write_report(output, report)
    assert output.read_text() == json.dumps(report, indent=2) + '\n'
    assert sorted(p.name for p in directory.iterdir()) == ['report.json']


def cli_failures(directory):
    output = directory / 'stale.json'
    # sys.dont_write_bytecode is process-local; fresh CLI interpreters need -B.
    command = [sys.executable, '-B', str(ROOT / 'tools/task0032/advance-debt-linked.py'),
               '--evidence', str(directory / 'missing-evidence'), '--out', str(output)]
    for value in ('0', '-1', '1.5', 'many'):
        result = subprocess.run(command + ['--jobs', value], capture_output=True,
                                text=True, timeout=20)
        assert result.returncode == 2
        assert 'positive integer' in result.stderr
    output.write_text('stale result must not survive a failed rerun\n')
    result = subprocess.run(command + ['--jobs', '2'], capture_output=True,
                            text=True, timeout=20)
    assert result.returncode != 0
    assert not output.exists()


def main():
    with tempfile.TemporaryDirectory() as temporary:
        root = Path(temporary)
        for name, check in (('processes', process_order_and_isolation),
                            ('publication', atomic_publication),
                            ('cli', cli_failures)):
            directory = root / name
            directory.mkdir()
            check(directory)
        worker_failures()
    print('PASS: real spawn isolation, concurrent completion with ordered results, '
          'serial compatibility, exception/process-exit propagation, atomic publication, '
          'invalid job rejection and stale-output removal')


if __name__ == '__main__':
    main()
