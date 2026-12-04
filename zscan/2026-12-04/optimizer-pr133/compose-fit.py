#!/usr/bin/env python3
"""Bind elapsed fit and heater-age budgets to the candidate AVR images."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from zipfile import ZipFile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--previous-composition', type=Path, required=True,
                        help='Pinned #1875 arbitrary-COMPB-phase composition')
    parser.add_argument('--timer1', type=Path, required=True)
    parser.add_argument('--fit-results', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    base = args.previous_composition.absolute()
    loader = importlib.util.spec_from_file_location('stationary_fit', base)
    previous = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(previous)
    idle = read(args.timer1)
    replay = read(args.fit_results / 'replay-summary.json')
    artifact_sha = sha(args.archive.read_bytes())
    assert idle['archive_sha256'] == artifact_sha
    assert replay['candidate_archive_sha256'] == artifact_sha
    with ZipFile(args.archive) as archive:
        def load(name):
            return json.loads(archive.read(name))
        commit = load('summary.json')['sha']
        irq, uart = (load('task0032/' + name) for name in ('irq-cpu.json', 'uart-wire-bound.json'))
        a73 = load('a73-linked.json')
        assert commit == irq['testedMerge'] == uart['testedMerge'] == idle['tested_commit'] == replay['tested_sha']
        assert commit == a73['merge']
        boards = {}
        for board, row in irq['boards'].items():
            own = read(args.fit_results / f'{board}.bound.json')
            small = read(args.fit_results / f'{board}.fixed-bound.json')
            assert own['complete'] and own['tested_sha'] == commit
            assert own['fit_mask_and_admission_allowance_cycles'] == previous.FIT_MASK
            assert small['maximum_captured_points_premise'] == 9
            assert small['complete'] and small['tested_sha'] == commit
            assert small['fit_mask_and_admission_allowance_cycles'] == previous.FIT_MASK
            assert small['input_sha256'] == own['input_sha256']
            for name, checksum in own['input_sha256'].items():
                assert checksum == idle['images'][board][name] == sha(archive.read(f'{board}/{name}'))
            wire = uart['boards'][board]
            assert wire['elfSha256'] == own['input_sha256']['build/Repetier.ino.elf']
            fit = {
                'first_setup': own['own_cycle_bounds']['firstSetup'],
                'any_advance': own['own_cycle_bounds']['advanceFit'],
                'up_to_nine_points_first_setup': small['own_cycle_bounds']['firstSetup'],
                'up_to_nine_points_any_advance': small['own_cycle_bounds']['advanceFit'],
            }
            renewal = a73['boards'][board]['renewBound']
            cases = {}
            for case, cycles in fit.items():
                answer = previous.result(row, wire['costs'], idle['boards'][board]['idle'], cycles)
                budget = answer['grant_age_plus_post_fit_budget_cycles']
                cases[case] = {
                    'own_cycles': cycles,
                    **answer,
                    'from_previous_timer3_write_cycles': budget - renewal['timer3_cycles'],
                    'from_previous_timer5_write_cycles': budget - renewal['timer5_cycles'],
                }
            cases['fixed_trace_first_observed_own_cycles'] = replay['boards'][board]['fixed_trace_candidate_first_own_cycles']
            boards[board] = cases
    args.out.write_text(json.dumps({
        'tested_commit': commit, 'analysis_input_sha256': artifact_sha,
        'composition_script_sha256': sha(base.read_bytes()), 'boards': boards,
        'scope': 'Healthy stationary fit, arbitrary inherited COMPB phase, no TX publisher within the fit. '
                 'The nine-point bounds constrain only capture size. The observed value labels a specific trace. '
                 'Heater proof needs the measured or bounded caller and successful fresh-sample renewals.',
        'release_proof': False,
    }, indent=2) + '\n')


if __name__ == '__main__':
    main()
