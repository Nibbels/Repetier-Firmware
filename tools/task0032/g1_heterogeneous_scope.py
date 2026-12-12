#!/usr/bin/env python3
"""Verify the declared heterogeneous X chain on four actual CI images.

This consumer never executes firmware. It requires complete raw captures,
their exact Canonical archive and the maintained independent slot oracle.
The existing static image authenticator and raw Timer1 consumer remain the
owners of instruction binding and compare arithmetic.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

sys.dont_write_bytecode = True

import g1_heterogeneous as heterogeneous
import g1_energy_witness as energy
import g1_period_scope as period_scope


ROOT = Path(__file__).resolve().parents[2]
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
PRODUCERS = (
    'g1_stream_linked.py', 'g1_manifest.py', 'g1_queue_witness.py',
    'g1_helper_profile.py', 'g1_activity_witness.py', 'foreground_fixture.py',
    'g1_energy_witness.py', 'g1_heterogeneous.py', 'command_foreground.py',
    'advance_arrival.py', 'advance_chain_linked.py', 'ecmp_float_linked.py',
)
DECLARED_SOURCES = (
    'RFx000Defaults.h', 'GCodeFields.h', 'GCode.h', 'GCodeInput.cpp',
    'Printer.cpp', 'Motion.cpp', 'MotionPlanner.cpp', 'MoveQueue.h',
    'MotionNumericDomain.h', 'FastRoot98.h', 'PreparedQueuedProfile.h',
)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bind_consumer_root(root):
    """This strict CLI has no mixed producer/consumer source-root mode."""
    root = Path(root).resolve()
    assert root == ROOT, 'heterogeneous verifier requires its own resolved source root'
    actual = Path(period_scope.__file__).resolve()
    expected = ROOT / 'tools/task0032/g1_period_scope.py'
    assert actual == expected, 'period scope consumer must be loaded from the own source root'
    return root, digest(actual)


def bind_declared_sources(root, archive, board, *, grid=False):
    """Bind actual staged inputs; only Arduino #line directives are removed."""
    normalize = lambda raw: re.sub(br'^#line .*\n', b'', raw, flags=re.M)
    bindings = {}
    with ZipFile(archive) as bundle:
        for name in DECLARED_SOURCES + (('MoveQueue.cpp','Motion.h') if grid else ()):
            member = board + '/build/sketch/' + name
            raw = bundle.read(member)
            local = (root / 'Repetier' / name).read_bytes()
            assert normalize(raw) == normalize(local), ('declared source differs from actual image input', member)
            bindings[name] = dict(member=member, bytes=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(),
                normalizedSourceSha256=hashlib.sha256(normalize(raw)).hexdigest())
    return bindings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reports', nargs='+', type=Path)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--timer-evidence', type=Path, required=True)
    parser.add_argument('--timer-archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--grid', action='store_true', help='explicitly require the fully joined 0044 grid case')
    args = parser.parse_args()
    root, period_scope_hash = bind_consumer_root(args.root)
    assert len(args.reports) == len(BOARDS), 'exactly four complete board captures required'
    assert len({p.resolve() for p in args.reports}) == len(BOARDS), 'duplicate report path'
    assert digest(__file__) == digest(root / 'tools/task0032' / Path(__file__).name)
    assert digest(heterogeneous.__file__) == digest(root / 'tools/task0032/g1_heterogeneous.py')
    assert digest(energy.__file__) == digest(root / 'tools/task0032/g1_energy_witness.py')
    producers = PRODUCERS + (('grid_publication.py',) if args.grid else ())
    producer_hashes = {name: digest(root / 'tools/task0032' / name) for name in producers}
    archive_hash = digest(args.timer_archive)
    source_review = period_scope.review_pacing_source(root)
    results = []
    tested = set()
    seen = set()
    for path in args.reports:
        document = json.loads(path.read_text())
        assert len(document['rows']) == 1, 'this finite case requires one unambiguous complete trace'
        row = document['rows'][0]
        board = row['board']
        assert board in BOARDS and board not in seen, ('duplicate/unknown board', board)
        seen.add(board)
        assert row['case'] == heterogeneous.CASE_NAME
        assert row['inputs'] == heterogeneous.CASE
        assert document['observerSourceSha256'] == producer_hashes, 'exact complete producer set required'
        assert document['archiveSha256'] == archive_hash
        assert document['releaseProof'] is False and row['releaseProof'] is False
        assert row['newGenerationExactPeriodProof'] is False
        tested.add(document['testedMerge'])
        timer_image = period_scope.load_timer_image(document, root, args.timer_evidence, args.timer_archive, grid=args.grid)
        staged_sources = bind_declared_sources(root, args.timer_archive, board, grid=args.grid)
        oracle = heterogeneous.declared_oracle(board, grid=args.grid)
        verified = heterogeneous.verify_row(row, oracle, timer_image['layout'])
        results.append(dict(board=board, testedMerge=document['testedMerge'],
            elfSha256=document['elfSha256'], reportPath=str(path.resolve()),
            reportSha256=digest(path), timerImageBinding=timer_image['binding'],
            declaredArchiveSourceBindings=staged_sources, verification=verified))
        print('Heterogeneous cadence verified', board, flush=True)
    assert seen == set(BOARDS) and len(tested) == 1, 'one exact Canonical source revision required'
    assert producer_hashes == {name: digest(root / 'tools/task0032' / name) for name in producers}
    assert bind_consumer_root(root) == (root, period_scope_hash), 'period scope consumer changed during verification'
    result = dict(
        scope='Complete declared 64/128/256-slot X chain on four authenticated images; independent numeric, admission, logical-slot, raw Timer1 and physical-edge checks. No firmware execution or general deadline/release proof.',
        testedMerge=tested.pop(), archiveSha256=archive_hash,
        case=heterogeneous.CASE_NAME, boards=list(BOARDS),
        verifierSha256=digest(__file__), oracleSha256=digest(heterogeneous.__file__),
        energyBoundaryVerifierSha256=digest(energy.__file__),
        periodScopeVerifierSha256=period_scope_hash,
        producerSourceSha256=producer_hashes, sourceContract=source_review,
        results=sorted(results, key=lambda row: BOARDS.index(row['board'])),
        heterogeneousCadenceScopeVerified=True, firmwareExecutions=0,
        **(dict(gridScope='fully joined 0044 X chain, distinct physical slots; no shared-slot energy or reduced-rate proof') if args.grid else {}),
        armToTimerDeadlineBoundaryObserved=False, fullCaseExactPeriodProof=False,
        releaseProof=False)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print('Four-board heterogeneous cadence scope PASS; general obligations remain open', flush=True)


if __name__ == '__main__':
    main()
