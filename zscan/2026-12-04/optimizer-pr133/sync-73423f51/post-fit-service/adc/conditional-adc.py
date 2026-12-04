#!/usr/bin/env python3
"""Compose a two-COMPB-window publication lemma from exact #1883 reports."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


SHA = '73423f514c995be735e607614b561d6144ab946b'
CLOCKS_PER_MS = 16_000
P = 4096
ADC_PRESCALER = 128
WARM_CONVERSION_AND_PHASE = 14 * ADC_PRESCALER
CONVERSIONS_PER_BATCH = 32
TICK_PERIOD = 391 * P
TIMER3_TICK = 256
MAX_AGE = 6250 * TIMER3_TICK
LIVENESS = (12500 - 4 - 1) * TIMER3_TICK


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('canonical', type=Path)
    p.add_argument('fit_elapsed', type=Path)
    p.add_argument('out', type=Path)
    args = p.parse_args()
    fit = json.loads(args.fit_elapsed.read_text())
    sha = hashlib.sha256(args.canonical.read_bytes()).hexdigest()
    assert fit['analysis_input_sha256'] == sha and fit['tested_commit'] == SHA
    rows = {}
    with ZipFile(args.canonical) as archive:
        irqs = json.loads(archive.read('task0032/irq-cpu.json'))
        summary = json.loads(archive.read('summary.json'))
        assert irqs['testedMerge'] == summary['sha'] == SHA
        for board, row in irqs['boards'].items():
            symbols = archive.read(f'{board}/symbols.txt').decode().splitlines()
            channels, = [int(line.split()[1], 16) for line in symbols if 'temperatureAdcChannels' in line]
            assert channels in (2, 3, 4)
            pwm = row['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']
            assert pwm['compareSpacingCycles'] == P and not row['22']['interruptOpenSites']
            first = fit['boards'][board]['first_setup']
            start_delay = first['compb_write_cover_cycles'] - pwm['bodyThroughOcr0bWriteUpperCycles']
            equality_to_end = pwm['compareFlagDelayCycles'] + start_delay + pwm['phaseRestrictedPeakBodyCycles']
            assert first['compb_write_cover_cycles'] <= first['compb_write_deadline_cycles']
            spacing = 2 * P - equality_to_end
            assert spacing > WARM_CONVERSION_AND_PHASE
            publication_gap = 2 * P * CONVERSIONS_PER_BATCH * channels + equality_to_end
            max_batch_age = 2 * P * CONVERSIONS_PER_BATCH * (channels + 1) + equality_to_end
            reserve_consume_allowance = MAX_AGE - max_batch_age - TIMER3_TICK
            read_lateness = TICK_PERIOD - publication_gap - 1
            case = {
                'adc_channels': channels,
                'equality_to_compb_end_cycles': equality_to_end,
                'two_period_minimum_start_to_check_cycles': spacing,
                'warm_conversion_and_phase_cycles': WARM_CONVERSION_AND_PHASE,
                'same_channel_publication_gap_cycles': publication_gap,
                'sample_batch_age_upper_cycles': max_batch_age,
                'reserve_consume_allowance_cycles': reserve_consume_allowance,
                'max_previous_read_lateness_cycles': read_lateness,
                'max_previous_read_lateness_ms': read_lateness / CLOCKS_PER_MS,
                'max_tick_equality_to_commit_cycles': LIVENESS - TICK_PERIOD,
                'first_fit_elapsed_cycles': first['arbitrary_initial_compb_phase_fit_cycles'],
                'any_fit_elapsed_cycles': fit['boards'][board]['any_advance']['arbitrary_initial_compb_phase_fit_cycles'],
                'any_fit_up_to_nine_points_elapsed_cycles': fit['boards'][board]['up_to_nine_points_any_advance']['arbitrary_initial_compb_phase_fit_cycles'],
            }
            rows[board] = case
    args.out.write_text(json.dumps({
        'tested_sha': SHA, 'canonical_sha256': sha, 'boards': rows,
        'scope': 'Conditional same-image steady COMPB epoch, no missed rearm and fit-domain interrupt admission and foreground masks throughout the interval. Warm intact ADC clock. Publication is not a successful thermal grant without healthy reservation continuity and caller response bounds.',
        'release_proof': False,
    }, indent=2)+'\n')


if __name__ == '__main__':
    main()
