#!/usr/bin/env python3
"""Replay Task0032 XE on Canonical #2876 (POSIX Python 3.10+).

Use the original artifact zip, a fresh directory outside the checkout, and
a source tree matching the archived firmware. Four boards x two Advance
modes plus the X44 X-only control. With --historical-x44, select only
the two-order #2853 control in a separate matching historical checkout.
Raw captures are temporary local data. Re-validate with --verify-only.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
FULL = 'x-eight-128-slow-prefix-1000'
CANONICAL = ('f1895773b9d61255afc4535dc4945d5165905d59',
             'd8cab5820964926fd2a0ff032f888229384525f4b15fb7b35af10dc5f94f3077')
HISTORY = ('b35d9670f62ee85cba0bc2ef5faef3aa59ed20bb',
           '3543d09cba61dfa74ef9ac38fbca81b61096367c3eb7ac6318ff7b66d03cbef6')
BOARDS = ('RF2000v2', 'RF1000', 'RF2000', 'RF2000-X44')


def main():
    if not __debug__:
        raise RuntimeError('Assertions required')
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--archive', type=Path, required=True)
    ap.add_argument('--work', type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--verify-only', action='store_true', help='reuse all raw captures in work')
    ap.add_argument('--historical-x44', action='store_true')
    args = ap.parse_args()
    archive, work = args.archive.resolve(), args.work.resolve()
    sha, digest = HISTORY if args.historical_x44 else CANONICAL
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == digest, 'wrong canonical zip'
    assert not work.is_relative_to(HERE.parents[1]), 'choose a directory outside the checkout'
    if not args.verify_only:
        work.mkdir(parents=True, exist_ok=False)
    summary = work/'summary.json'
    summary.unlink(missing_ok=True)
    tasks = [('RF2000-X44', FULL)]
    if not args.historical_x44:
        tasks[:0] = [(b, 'xe-eight-128-'+m) for b in BOARDS for m in ('off','on')]

    def run(pair):
        board, case = pair
        raw = work/(board+'-'+case+'.json')
        checked = raw.with_suffix('.check')
        common = ['--archive', archive, '--evidence', evidence]
        if not args.verify_only:
            subprocess.run([sys.executable, '-B', HERE/'g1_stream_linked.py', *common,
                            '--board', board, '--case', case, '--out', raw,
                            '--archive-sha256', digest, '--tested-sha', sha], check=True)
        subprocess.run([sys.executable, '-B', HERE/'g1_multistep_ring.py', *common,
                        '--report', raw, '--output', checked], check=True)
        report = json.loads(checked.read_bytes())
        assert (report['testedMerge'],report['archiveSha256']) == (sha,digest)
        expected = 2 if args.historical_x44 or pair==('RF2000v2','xe-eight-128-off') else 1
        assert len(report['executions']) == expected
        rows = []
        for e in report['executions']:
            assert (e['board'],e['case']) == pair
            assert len(e['negativeControls']) == (16 if case==FULL else 35)
            timer = e.pop('numerical')['timer']
            e['timer'] = {k:v for k,v in timer.items() if isinstance(v,int)}
            rows.append(e)
        return dict(captureSha256=report['captureSha256'], elfSha256=report['image']['elfSha256'],
                    executions=rows)

    with TemporaryDirectory(dir=work) as evidence:
        with ZipFile(archive) as z:
            assert len(z.namelist()) == len(set(z.namelist()))
            assert json.loads(z.read('summary.json'))['sha'] == sha
            z.extractall(evidence)
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            cases = list(pool.map(run,tasks))
    summary.write_text(json.dumps(dict(testedMerge=sha, archiveSha256=digest,
                                      cases=cases, releaseProof=False),indent=2)+'\n')
    print(summary)


if __name__ == '__main__':
    main()
