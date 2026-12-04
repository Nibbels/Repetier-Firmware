#!/usr/bin/env python3
"""Verify the Actions artifact and export only the inputs consumed by this proof."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

TESTED_SHA = '25b5247a677c3649e54c19c59614cefd7b705c80'
CANONICAL_SHA = '339197f33cfa1cbe54f968a8f95465b0ec133742e205a505c0266995e9a0ca7e'
MEMBERS = ('build/Repetier.ino.elf', 'build/Repetier.ino.hex', 'symbols.txt', 'disassembly.txt')
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
REPORTS = ('summary.json', 'task0032/irq-cpu.json', 'task0032/uart-wire-bound.json', 'a73-linked.json')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def export(canonical):
    assert sha(canonical.read_bytes()) == CANONICAL_SHA
    with ZipFile(canonical) as archive:
        raw = [archive.read(name) for name in REPORTS]
        summary, irq, uart, a73 = map(json.loads, raw)
        assert summary['sha'] == irq['testedMerge'] == uart['testedMerge'] == a73['merge'] == TESTED_SHA
        result = {
            'tested_commit': TESTED_SHA, 'canonical_sha256': CANONICAL_SHA,
            'report_sha256': {name: sha(data) for name, data in zip(REPORTS, raw)},
            'boards': {},
        }
        for board in BOARDS:
            files = {path: sha(archive.read(f'{board}/{path}')) for path in MEMBERS}
            assert files[MEMBERS[0]] == uart['boards'][board]['elfSha256']
            vectors = irq['boards'][board]
            compb = vectors['22']['eventCostDiagnostic']
            compb_fields = ('baseBodyCycles', 'eventSurchargeCycles', 'candidateMinAverageSpacingInvocations')
            phase_fields = ('compareSpacingCycles', 'compareFlagDelayCycles', 'phaseRestrictedPeakBodyCycles',
                            'bodyThroughOcr0bWriteUpperCycles')
            phase = compb['phaseAndRearmDiagnostic']
            mask = a73['boards'][board]['foregroundMask']
            result['boards'][board] = {
                'members': files,
                'disassembly_banner': archive.read(f'{board}/disassembly.txt').splitlines()[1].decode(),
                'uart': uart['boards'][board]['costs'],
                'irq': {vector: {'ownCpuBodyCycles': vectors[vector]['ownCpuBodyCycles']}
                        for vector in ('23', '25', '26', '32')},
                'foreground_mask': {
                    'unrestricted_cycles': mask['continuousForegroundHeaterResponseCycles'],
                    'timer3_wrap_refinement': mask['conditionalTimer3SnapshotRefinement'],
                },
            }
            result['boards'][board]['irq']['22'] = {
                'interruptOpenSites': vectors['22']['interruptOpenSites'],
                'eventCostDiagnostic': {key: compb[key] for key in compb_fields},
            }
            result['boards'][board]['irq']['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic'] = {
                key: phase[key] for key in phase_fields
            }
    return result


def pack(archived_boards, inputs, out):
    with ZipFile(out, 'w') as archive:
        for board in BOARDS:
            with ZipFile(archived_boards / f'{board}.zip') as source:
                for name, expected in inputs['boards'][board]['members'].items():
                    member = f'{board}/{name}'
                    data = source.read(member)
                    if name == 'disassembly.txt' and sha(data) != expected:
                        blank, banner, rest = data.split(b'\n', 2)
                        assert not blank and banner.endswith(b':     file format elf32-avr')
                        expected_banner = inputs['boards'][board]['disassembly_banner'].encode()
                        data = b'\n'.join((blank, expected_banner, rest))
                    assert sha(data) == expected, member
                    archive.writestr(member, data)
        archive.writestr('summary.json', json.dumps({'sha': TESTED_SHA}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--canonical', type=Path, help='Original hosted artifact to export')
    mode.add_argument('--archived-boards', type=Path,
                      help='Directory with the four archived Homing board ZIPs')
    parser.add_argument('--out', type=Path, help='Exact binary inputs to package for replay')
    args = parser.parse_args()
    if args.canonical:
        args.inputs.write_text(json.dumps(export(args.canonical), indent=2) + '\n')
    else:
        if not args.out:
            parser.error('--archived-boards requires --out')
        inputs = json.loads(args.inputs.read_text())
        assert inputs['canonical_sha256'] == CANONICAL_SHA and inputs['tested_commit'] == TESTED_SHA
        pack(args.archived_boards, inputs, args.out)


if __name__ == '__main__':
    main()
