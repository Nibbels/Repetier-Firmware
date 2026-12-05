#!/usr/bin/env python3
"""Summarize complete native rebuild pairs and all four linked oracle runs."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
BASE = '9fb264ee63f16d806495b809f337a18eec6b6eb1'
MERGE = '7641eb3d179086c147e46bd938c8764c5ddb85a6'
PREVIOUS = 'b1397c4df76048382b400435ec729c663ae0475e'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def conventional_json(data):
    return json.dumps(data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()

def signature(case):
    # Compare computed values, status and each numerical phase. Cycle/stack data
    # describe the compiled implementation and are reported separately.
    return [case[k] for k in ('name', 'count', 'status', 'result')] + [
        [[s[k] for k in ('kind', 'phase_before', 'index_before', 'status')] for s in case['slices']]]

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('work', type=Path)
    p.add_argument('previous_fit_proof', type=Path)
    a = p.parse_args()
    root = a.work
    report = {'base': BASE, 'pr_head': '72ecd72aa6961f769008e7bd2d8e948f6bfe55c2',
              'tested_merge': MERGE, 'fit_reference_merge': PREVIOUS,
              'fit_reference_zip_sha256': sha(a.previous_fit_proof.read_bytes()),
              'boards': {}}
    with ZipFile(a.previous_fit_proof) as previous:
        for board in BOARDS:
            record = report['boards'][board] = {}
            for mode, commit in (('base', BASE), ('source', MERGE)):
                output = root / f'out-{mode}-{board}'
                own = json.loads((output / 'summary.json').read_text())
                assert own['sha'] == commit and not own['failures'] and own['profile'] == 'native-avr-recovery'
                target = own['targets'][board]
                linked = json.loads((root / f'stack-{mode}-{board}.json').read_text())
                assert linked['sha'] == commit and linked['board'] == board
                binary = 'Repetier.ino.hex'
                check = target['recovery_verification']
                assert target['image_sha256'][binary] == sha((output / board / 'build' / binary).read_bytes())
                record[mode] = {
                    'avr_gcc_sha256': own['toolchain_sha256']['avr-gcc'],
                    'boot_fixture_sha256': own['bootloader_fixture_sha256'],
                    'application_hex_sha256': target['image_sha256'][binary],
                    'inspected_local_elf_sha256': target['elf_sha256'],
                    'raw_flash_bytes': target['flash_bytes'] - check['padding_bytes'],
                    'global_sram_bytes': target['global_sram_bytes'],
                    'internal_pad_bytes': check['padding_bytes'],
                    'gap_to_bootloader_bytes': 0x3e000 - int(check['last_application_byte'], 16) - 1,
                    'boot_replay_cases': check['boot_replay']['cases'],
                    'conditional_stack': {k: linked[k] for k in ('staticFree','foreground','nestedIrq','conditionalFree')},
                    'deepest_conditional_foreground_chain': [f['function'] for f in linked['witness']],
                }
            record['delta'] = {k: record['source'][k] - record['base'][k] for k in ('raw_flash_bytes', 'global_sram_bytes')}
            current = json.loads((root / f'case-{board}.json').read_text())
            prev = json.loads(previous.read(f'results/{board}.results.json'))
            assert current['source_sha'] == MERGE and prev['source_sha'] == PREVIOUS
            assert current['selection_completed'] and current['execution_requested'] and set(current['boards']) == {board}
            new, old = [x['boards'][board] for x in (current, prev)]
            measured = [signature(c) for c in new['cases']]
            assert len(measured) == 73 and measured == [signature(c) for c in old['cases']]
            record['linked_fit'] = {'cases': len(measured), 'matches_reference_fields_and_phase_order': True,
                                    'ordered_result_and_phase_sha256': sha(conventional_json(measured)),
                                    'peak_observed_numeric_stack_including_entry_bytes': new['maximum_observed_stack_bytes'],
                                    'peak_observed_own_slice_cycles': new['maximum_observed_slice_cycles']}
    print(json.dumps(report, indent=2, ensure_ascii=True))

if __name__ == '__main__':
    main()
