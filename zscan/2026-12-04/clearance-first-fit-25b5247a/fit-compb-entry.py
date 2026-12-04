#!/usr/bin/env python3
"""Recompute the arbitrary-COMPB-phase stationary fit on the integrated #1875 images."""

import argparse
import hashlib
import json
from pathlib import Path


TESTED_SHA = '25b5247a677c3649e54c19c59614cefd7b705c80'
CANONICAL_SHA = '339197f33cfa1cbe54f968a8f95465b0ec133742e205a505c0266995e9a0ca7e'
CI_INPUTS_SHA = '9deeec05a1e502536db29202eaa4eeafef4953e8d9c08fa29ce63d57c3987d0b'
COMPARE_PERIOD = 4096
FLAG_VISIBILITY = 64
TIMER1_PERIOD = 3001
DISPATCH = 15
FIT_MASK = 5
LEASE_TICKS = 12_500
RENEWAL_GUARD_TICKS = 4
QUANTIZATION_TICKS = 1
LEASE_TICK_CYCLES = 256


def fixed_point(demand, seed):
    trace = [seed]
    while True:
        candidate = demand(trace[-1])
        if candidate == trace[-1]:
            return trace
        assert trace[-1] < candidate < 10_000_000
        trace.append(candidate)


def result(row, wire, idle_timer1, own):
    timer1 = idle_timer1['timer1_own_body_upper_cycles'] + DISPATCH
    compb = row['22']['eventCostDiagnostic']
    phase = compb['phaseAndRearmDiagnostic']
    assert phase['compareSpacingCycles'] == COMPARE_PERIOD
    assert phase['compareFlagDelayCycles'] == FLAG_VISIBILITY
    assert not row['22']['interruptOpenSites']
    lower_or_equal = max(phase['phaseRestrictedPeakBodyCycles'] + DISPATCH,
                         *(row[v]['ownCpuBodyCycles'] + DISPATCH for v in ('23', '25', '26', '32')))
    timer1_response = lower_or_equal + timer1 + 2 * FIT_MASK
    assert timer1_response < TIMER1_PERIOD

    # Test the pending-to-write deadline directly. A lower or equal vector
    # can already be in progress, and a higher Timer1 can return to one more
    # masked foreground episode. Reserve those episodes independently.
    deadline = COMPARE_PERIOD - FLAG_VISIBILITY - 1
    competing_timer1 = deadline // TIMER1_PERIOD + 2
    write_cover = (lower_or_equal + DISPATCH + phase['bodyThroughOcr0bWriteUpperCycles']
                   + competing_timer1 * timer1 + (competing_timer1 + 2) * FIT_MASK)
    assert write_cover <= deadline

    def costs(t):
        # OCR0B += 64 retains its low-six-bit phase. Every hardware match is
        # on one lattice, including after a missed rearm. Look back 64 clocks
        # for delayed visibility and charge one older sticky pending match.
        pwm = (t + FLAG_VISIBILITY) // COMPARE_PERIOD + 2
        spacing = compb['candidateMinAverageSpacingInvocations']
        pwm_events = {key: (pwm + 1) // 2 + 2 if key == 'keyScan' else (pwm + n - 1) // n
                      for key, n in spacing.items()}
        n_wire = t // 640 + 4
        return {
            'timer1_cycles': (t // TIMER1_PERIOD + 2) * timer1,
            'compb_invocations': pwm,
            'compb_cycles': pwm * (compb['baseBodyCycles'] + DISPATCH)
            + sum(pwm_events[k] * compb['eventSurchargeCycles'][k] for k in pwm_events),
            'overflow_cycles': (t // 16384 + 3) * (row['23']['ownCpuBodyCycles'] + DISPATCH),
            'rx_cycles': n_wire * (wire['rx'] + 5),
            'tx_cycles': min(64, n_wire) * (wire['tx'] + 5) + wire['empty'] + 5,
        }

    trace = fixed_point(lambda t: own + sum(v for k, v in costs(t).items() if k.endswith('_cycles')), own)
    return {
        'timer1_response_upper_cycles': timer1_response,
        'compb_write_cover_cycles': write_cover,
        'compb_write_deadline_cycles': deadline,
        'arbitrary_initial_compb_phase_fit_cycles': trace[-1],
        'fit_ms_at_16mhz': trace[-1] / 16000,
        'fixed_point_trace_cycles': trace,
        'grant_age_plus_post_fit_budget_cycles':
            (LEASE_TICKS - RENEWAL_GUARD_TICKS - QUANTIZATION_TICKS) * LEASE_TICK_CYCLES - trace[-1],
        'end_demand': costs(trace[-1]),
    }


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    assert __debug__
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--carry', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()

    idle_raw = args.carry.read_bytes()
    idle = json.loads(idle_raw)
    assert idle['canonical_archive_sha256'] == CANONICAL_SHA
    selection = Path(__file__).with_name('ci-inputs.json').read_bytes()
    assert digest(selection) == CI_INPUTS_SHA
    ci = json.loads(selection)
    assert TESTED_SHA == ci['tested_commit'] == idle['tested_merge']
    assert ci['canonical_sha256'] == CANONICAL_SHA
    checked_files = {}
    boards = {}
    for board, row in ci['boards'].items():
        fit_raw = (args.inputs / f'conditional-fit-{board}.json').read_bytes()
        fit = json.loads(fit_raw)
        assert fit['tested_merge'] == TESTED_SHA
        assert fit['canonical_artifact_sha256'] == CANONICAL_SHA
        assert fit['fit_mask_and_admission_allowance_cycles'] == FIT_MASK
        assert len(fit['avr_stack_pointer_cli_sites']) == 7
        assert fit['input_sha256'] == row['members']
        elf_hash = fit['input_sha256']['build/Repetier.ino.elf']
        checked_files[board] = {'own_fit_result_sha256': digest(fit_raw), 'elf_sha256': elf_hash}
        boards[board] = result(row['irq'], row['uart'],
                               idle['boards'][board]['idle'], fit['own_cycle_bounds']['advanceFit'])
    args.out.write_text(json.dumps({
        'tested_merge': TESTED_SHA,
        'canonical_archive_sha256': CANONICAL_SHA,
        'canonical_reports': ci['report_sha256'],
        'timer1_report_sha256': digest(idle_raw),
        'board_inputs': checked_files,
        'release_proof': False,
        'premises': ['same-image idle Timer1 release/own-cost/invocation envelope',
                     'healthy nonterminal fit; the isolated numerical frame has no UART TX publisher',
                     'Timer0 normal /64, COMPB enabled, OCR0B advanced only by +64',
                     'arbitrary initial COMPB phase and one possibly old sticky match allowed',
                     'heater renewal age and callers excluded',
                     'conditional hardware lease arithmetic with four renewal-guard ticks and one quantization tick removed'],
        'boards': boards,
    }, indent=2) + '\n')


if __name__ == '__main__':
    main()
