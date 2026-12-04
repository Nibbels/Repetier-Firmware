#!/usr/bin/env python3
"""Run the linked clearance and heater diagnostics from the archived images."""

import argparse
import json
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path, help='Firmware checkout at the tested commit')
    parser.add_argument('--archived-boards', required=True, type=Path, help='Four Homing #1874 board ZIPs')
    parser.add_argument('--out', required=True, type=Path, help='Result directory')
    args = parser.parse_args()
    evidence = Path(__file__).resolve().parent
    repo = args.repo.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    ci_inputs = evidence / 'ci-inputs.json'
    ci = json.loads(ci_inputs.read_text())
    assert subprocess.check_output(['git', '-C', repo, 'rev-parse', 'HEAD'], text=True).strip() == ci['tested_commit']

    def run(script, *arguments):
        subprocess.run([sys.executable, evidence / script, *arguments], check=True)

    image = out / 'verified-inputs.zip'
    carry = out / 'carry.json'
    fit = out / 'fit-compb-entry.json'
    run('ci-inputs.py', ci_inputs, '--archived-boards', args.archived_boards.resolve(), '--out', image)
    run('carry-1875.py', '--repo', repo, '--archive', image, '--out', carry)
    for board in ci['boards']:
        run('scan-fit-own-cycle-bound.py', '--repo', repo, '--evidence', image,
            '--board', board, '--out', out / f'conditional-fit-{board}.json')
    run('fit-compb-entry.py', '--inputs', out, '--carry', carry, '--out', fit)
    run('transition-budget.py', '--repo', repo, '--archive', image, '--carry', carry,
        '--fit', fit, '--out', out / 'transition-budget.json')
    run('short-top-witness.py', '--repo', repo, '--archive', image, '--out', out / 'short-top-witness.json')
    run('scan-thermal-grant-witness.py', '--repo', repo, '--out', out / 'scan-thermal-grant-25b5247a.json')


if __name__ == '__main__':
    main()
