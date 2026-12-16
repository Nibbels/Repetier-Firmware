#!/usr/bin/env python3
"""Verify all 108 unmodified #8 motion captures, separately from fault injection.

Default to #2909. For a separately bound run, pass --trial with the trial
name, exact tested commit and ZIP SHA-256 from the workflow.
Pass the g1_rx_joint.py meter, the directory of joint captures and a new
report path. Use g1_rx_joint_check.py and g1_rx_guard_cut.py for stalls.
"""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile
import zlib


def verify_row(args):
    meter, path, job, elf = args
    sys.path.insert(0, meter)
    try:
        import g1_combined_matrix as g
        from g1_rx_uart import margin
    finally:
        sys.path.pop(0)
    result = g.verify(path, job, elf)
    assert result['status'] == 'completed' and 'alternateOrder' not in result, path
    detail, = json.loads(zlib.decompress(path.read_bytes()))['rows']
    result['ledger'] = g.account(detail, 160)
    result['rejectedInternal'] = g.controls(detail, 160)
    centre = result['ledger']['middleWindow']
    assert centre['steps'] * 16_000_000 / centre['ticks'] == result['motion']['middle']
    result['uart'] = margin(detail, job, result)
    print(path.name, result['uart']['gap'], result['transport']['udrToCommitBacklog'], flush=True)
    return result


def trial_args(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--plateau', nargs=2, metavar=('TESTED_SHA', 'ZIP_SHA256'))
    group.add_argument('--trial', nargs=3, metavar=('NAME', 'TESTED_SHA', 'ZIP_SHA256'))
    args = parser.parse_args()
    if args.plateau is not None:
        args.trial = ['plateau', *args.plateau]
    if args.trial and args.trial[0] not in ('plateau', 'grant', 'three', 'entry', 'axis', 'fold', 'slotaxis', 'slotcurve', 'pwm159','equal'):
        parser.error('expected plateau, grant, three, entry, axis, fold, slotaxis, slotcurve, pwm159 or equal')
    return args


def check_binding(meter, trial, g):
    archive = meter.parent/'build-paired.zip'
    assert g.DIGEST == sha256(archive.read_bytes()).hexdigest()
    with ZipFile(archive) as z:
        meta = json.loads(z.read('summary.json'))
    assert not meta['failures'] and meta['sha'] == g.SHA
    if trial is None:
        assert g.SHA == 'b9137506e93b537b9f9953c8eebf504b9a688bee'
    else:
        from g1_rx_ring import TRIALS
        name, sha, digest = trial
        assert (sha, digest) == (g.SHA, g.DIGEST)
        git = ['git', '-C', meter.parent/'paired']
        head, tree = subprocess.check_output(git + ['rev-parse', 'HEAD', 'HEAD:Repetier'],
                                             text=True).splitlines()
        assert head == g.SHA and tree == TRIALS[name]
        subprocess.run(git + ['diff', '--quiet', 'HEAD', '--', 'Repetier'], check=True)
    return meta


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    arg = ArgumentParser(description=__doc__)
    for name in ('meter', 'joint', 'report'):
        arg.add_argument(name, type=Path)
    arg.add_argument('--jobs', type=int, default=2)
    a = trial_args(arg)
    meter = str((a.meter/'tools/task0032').resolve())
    sys.path.insert(0, meter)
    import g1_combined_matrix as g
    meta = check_binding(a.meter, a.trial, g)
    jobs = [(meter, a.joint/g.name(job), job, meta['targets'][job[0]]['elf_sha256'])
            for job in g.cases()]
    assert len(set(path for _, path, _, _ in jobs if path.is_file())) == len(jobs) == 108
    with ProcessPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(verify_row, jobs))
    report = g.compare(rows)
    assert report['completed'] == 108 and not report['observedRxLosses']
    report['minGap'] = min((r['uart']['gap'], r['uart']['job']) for r in rows)
    report['maxBacklog'] = max((r['transport']['udrToCommitBacklog'], r['uart']['job']) for r in rows)
    with a.report.open('x') as out:
        json.dump(report, out)
    print({k:v for k,v in report.items() if k != 'rows'})
