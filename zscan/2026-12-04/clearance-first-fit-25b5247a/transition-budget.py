#!/usr/bin/env python3
"""Compute the stationarity invariant and the thermal budget of the linked fit."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from importlib.machinery import SourceFileLoader

TIMER1_TOP = 3000
TIMER1_CLAMP = 128
ENTRY_AND_RESTART_ALLOWANCE = 30


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--carry', type=Path, required=True)
    parser.add_argument('--fit', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    directory = Path(__file__).parent
    carry_module = SourceFileLoader('carry', str(directory / 'carry-1875.py')).load_module()
    tail = carry_module.import_path('tail', args.repo / 'tools/task0032/current-compare-tail-linked.py')
    renew = carry_module.import_path('renew', args.repo / 'tools/task0034/renew-bound.py')
    ci = json.loads((directory / 'ci-inputs.json').read_text())
    carry = json.loads(args.carry.read_text())
    fit = json.loads(args.fit.read_text())
    assert ci['tested_commit'] == carry['tested_merge'] == fit['tested_merge'] == carry_module.INTEGRATION

    boards = {}
    with ZipFile(args.archive) as archive:
        for board, row in ci['boards'].items():
            mask = row['foreground_mask']['timer3_wrap_refinement']['conditionalContinuousForegroundCycles']
            phase = row['irq']['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']
            lower_carry = max(phase['phaseRestrictedPeakBodyCycles'],
                              *(row['irq'][v]['ownCpuBodyCycles'] for v in ('23', '25', '26', '32')))
            temp_write = carry['boards'][board]['temp_write_prefix']['timer1_own_body_upper_cycles']
            prefix = mask + lower_carry + temp_write + ENTRY_AND_RESTART_ALLOWANCE
            tail_cycles = tail.analyze(tail.avr.Image(args.archive, board))['max_cycles']
            assert prefix < TIMER1_TOP + 1 and tail_cycles < TIMER1_CLAMP
            renewal = renew.audit(archive.read(f'{board}/disassembly.txt').decode())
            board_fit = fit['boards'][board]
            boards[board] = {
                'conditional_returning_foreground_mask_cycles': mask,
                'longest_healthy_lower_vector_carry_cycles': lower_carry,
                'idle_equality_to_temporary_top_write_upper_cycles': prefix,
                'clean_long_top_min_interval_cycles': TIMER1_TOP + 1,
                'timer1_final_counter_sample_to_reti_upper_cycles': tail_cycles,
                'timer1_final_top_min_clamp_ticks': TIMER1_CLAMP,
                'fit_cycles': board_fit['arbitrary_initial_compb_phase_fit_cycles'],
                'age_at_fit_plus_next_commit_from_previous_timer_sample_cycles':
                    board_fit['grant_age_plus_post_fit_budget_cycles'],
                'renewal_linked_diagnostics': renewal,
            }
    args.out.write_text(json.dumps({
        'tested_commit': ci['tested_commit'],
        'scope': 'Healthy scan after final motion, no queued/direct/CMP work, physical E inhibited. '
                 'The long-TOP invariant begins after a clean idle rearm. Reachability from '
                 'the short TOP and heater-grant ages are independent obligations.',
        'boards': boards,
    }, indent=2) + '\n')


if __name__ == '__main__':
    main()
