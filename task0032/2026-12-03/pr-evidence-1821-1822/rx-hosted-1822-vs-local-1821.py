#!/usr/bin/env python3
"""Compare hosted #1822 RX evidence with the independently run #1821/9f70 cases.

The default original mode retains the original-ZIP and extracted-copy checks.
Selected mode uses --mode selected --archive-root with an archive checkout/root;
its fixed manifest and every retained ZIP/member hash must match. It reads the
archived diagnostics ZIP directly, with no original ZIP or extracted copy needed.
Use --help for paths. Only the comparison JSON is written. No repository access,
network, interpreter rerun, mutable manifest pin, or acceptance bypass is used.
This verifies finite replay evidence and binary identity, not release readiness.
"""
import argparse
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import zipfile

sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
MODEL = '9f70cb948a9325c1a8fd3a88b3b1ace3addc8a22'
MERGES = {1821: '95e6c4f1a02da82ba81db09f2ee23fb4552f8d30',
          1822: 'b2f132b9dd67a43e4a5eea089b828410cdb2ef30'}
ARCHIVES = {1821: '59e78f212215ac6f35e4c857135aada0a6ed32fadeb27763b961d194a491378f',
            1822: '0438ce9c83918b38fd096d985a66805619b4df2e26c412c8c0bb86906ac4edab'}
LOCAL_HASHES = {
    'RF1000': 'a71cca04aea797cdda4d4711713c4eadb23251c0fe5e857dbda491e21a33d72b',
    'RF2000': '634fa3e2b76ebf2e4d710d2f74a76b07570ec3b194839c5aad7fb32031105264',
    'RF2000v2': '27b3b6f1a9952ec7b41af90c1e1dc50f3d24358b2d6af7fc562a4e6b3d40a659',
    'RF2000-X44': 'f2aa3b64c583220d44744eaa3fdecc170632ddb92a8ddc852ebcf2e9249241fb',
}
ARCHIVE_COMMIT = '200c94eb7de0d7b73dcd44c8a0a2719932720090'
ARCHIVE_PREFIX = 'task0032/2026-12-03/pr-evidence-1821-1822'
MANIFEST_SHA256 = '91036585214c1dddecd6b3270c6508ba56162037d6b4e12bd2450890097afb0a'
SOURCE_HEADS = {1821: '39ca05497421cce062faf7ba1d144288d5b02818', 1822: MODEL}
DIAGNOSTIC_SHA256 = 'f81520b20d97939e3553bce904576325560585440fbb078ca62e4099409763f0'
DIAGNOSTIC_MEMBERS = {f'rx-smoke-1821-{board}.json': sha for board, sha in LOCAL_HASHES.items()}
DIAGNOSTIC_MEMBERS['reproduce-rx-1821.py'] = '191efd831ea28f78a2fd14a3eb04c54ca898005742247f30d65303d13c8fb40d'
REPLAY = 'task0032/linked-advance-debt.json'
MEMBERS = ('build/Repetier.ino.elf', 'build/Repetier.ino.eep',
           'build/Repetier.ino.hex', 'build/Repetier.ino.with_bootloader.bin',
           'build/Repetier.ino.with_bootloader.hex', 'recovery-text.bin')


def require(value, message):
    if not value:
        raise AssertionError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def archived_json(archive, run, name, extracted_base):
    raw = archive.read(name)
    if extracted_base is not None:
        require(raw == (extracted_base / f'canonical-{run}' / name).read_bytes(),
                f'extracted member differs from original ZIP: {run}/{name}')
    return json.loads(raw)


def verify_members(archive, expected, label):
    names = archive.namelist()
    require(len(names) == len(set(names)), f'{label}: duplicate ZIP member')
    require(set(names) == set(expected), f'{label}: exact member set differs')
    for name, sha in expected.items():
        # Reading the full member also verifies its ZIP CRC.
        require(digest(archive.read(name)) == sha, f'{label}: member SHA256: {name}')


def checked_zip(path, expected, stack):
    require(digest(path.read_bytes()) == expected, f'archive SHA256: {path.name}')
    return stack.enter_context(zipfile.ZipFile(path))


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('original', 'selected'), default='original')
    parser.add_argument('--evidence-dir', type=Path, default=BASE,
        help='Original-mode ZIPs, extracted trees and loose local reports; default: script directory')
    parser.add_argument('--archive-root', type=Path,
        help='Selected-mode root containing the pinned task0032 archive paths')
    parser.add_argument('--manifest', type=Path,
        help='Optional selected-mode manifest location; its content SHA256 remains fixed')
    parser.add_argument('--local-reports-zip', type=Path,
        help='Optional pinned diagnostics ZIP location; selected mode defaults to its archive path')
    parser.add_argument('--output', type=Path,
        help='Report destination; default: script name with .json or .selected.json')
    args = parser.parse_args()
    if args.mode == 'selected' and args.archive_root is None:
        parser.error('selected mode requires --archive-root')
    if args.mode == 'original' and (args.archive_root is not None or args.manifest is not None):
        parser.error('--archive-root and --manifest require selected mode')
    return args


def load_inputs(args, stack):
    archives = {}
    verification = dict(mode=args.mode, allSelectedMemberHashesVerified=False)
    if args.mode == 'original':
        for run, expected in ARCHIVES.items():
            archives[run] = checked_zip(args.evidence_dir / f'canonical-{run}.zip', expected, stack)
        extracted_base = args.evidence_dir
        verification.update(originalArchiveSha256=ARCHIVES, extractedCopiesCompared=True)
    else:
        manifest_path = args.manifest or args.archive_root / ARCHIVE_PREFIX / 'manifest.json'
        raw = manifest_path.read_bytes()
        require(digest(raw) == MANIFEST_SHA256, 'pinned selected manifest SHA256')
        manifest = json.loads(raw)
        entries = [e for e in manifest if e['kind'] == 'canonical']
        require(len(entries) == 2 and {e['number'] for e in entries} == set(MERGES),
                'canonical manifest entries')
        verified = {}
        for entry in entries:
            run = entry['number']
            require(entry['original'] is False and entry['digest'] == ARCHIVES[run]
                and entry['sha'] == MERGES[run] and entry['sourceHead'] == SOURCE_HEADS[run]
                and entry['verifiedRunStatus'] == 'success', 'retained provenance')
            require(entry['retainedPath'] == f'{ARCHIVE_PREFIX}/canonical-{run}/selected.zip',
                    'pinned retained path')
            require(len(entry['memberSha256']) == 819, 'complete retained canonical member inventory')
            archive = checked_zip(args.archive_root / entry['retainedPath'], entry['retainedSha256'], stack)
            verify_members(archive, entry['memberSha256'], f'canonical-{run}/selected.zip')
            archives[run] = archive
            verified[run] = dict(retainedPath=entry['retainedPath'], retainedSha256=entry['retainedSha256'],
                verifiedMemberCount=len(entry['memberSha256']), exactMemberSet=True)
        extracted_base = None  # All used data is read from the fully hash-verified retained ZIPs.
        verification.update(manifestArchiveCommit=ARCHIVE_COMMIT, manifestSha256=MANIFEST_SHA256,
            manifestPath=ARCHIVE_PREFIX+'/manifest.json', selectedArchives=verified,
            allSelectedMemberHashesVerified=True, originalArchivesUsed=False, extractedCopiesUsed=False)
    diagnostics_path = args.local_reports_zip
    if args.mode == 'selected' and diagnostics_path is None:
        diagnostics_path = args.archive_root / ARCHIVE_PREFIX / 'candidate-1821-rx-diagnostics.zip'
    if diagnostics_path is not None:
        diagnostics = checked_zip(diagnostics_path, DIAGNOSTIC_SHA256, stack)
        verify_members(diagnostics, DIAGNOSTIC_MEMBERS, 'candidate-1821-rx-diagnostics.zip')
        read_local = diagnostics.read
        verification['independentReports'] = dict(container='candidate-1821-rx-diagnostics.zip',
            sha256=DIAGNOSTIC_SHA256, verifiedMemberCount=len(DIAGNOSTIC_MEMBERS), exactMemberSet=True)
    else:
        read_local = lambda name: (args.evidence_dir / name).read_bytes()
        verification['independentReports'] = dict(container='loose reports', sha256=LOCAL_HASHES)
    return archives, read_local, extracted_base, verification


def verify_nested(board, row):
    rx = row['actualRx']
    phase = row['initialTimer0PrescalerPhase']
    start = {0: 49151, 32: 49152, 63: 49153}[phase]
    require(row['receiveSchedule'] == dict(firstDetectedStart=start, framePeriod=640,
        completionAfterStart=616, frames=96, analogSamplingValidated=False), 'RX schedule')
    require(row['segments'] == [[192, 192, 1, 1310]] * 3, 'motion segments')
    require(row['maximum'] == 5000 and row['ratioUnits'] == 419430
        and row['advance'] and row['phaseProbeOnly'] and not row['deferSregRestore'],
        'motion/phase fixture')
    require(row['intervalTicks'] == (40 if board == 'RF2000v2' else 36), 'E interval')
    require(row['stableCmpTarget'] == -32 and row['cmpPhysicalRises'] == 32
        and row['completedSlots'] == 576 and row['physicalRises'] == 812
        and row['finalPending'] == 0, 'motion/CMP/E ledger')
    require(row['cmpServiceGateVisits'] > 0 and row['cmpMinimumRiseGap'] > 0
        and row['minimumObservedDirectionSetupCycles'] >= 31, 'exercised gate/timing')
    require(row['observedPrimaryEdgeTiming']['allEdgeGaps']['gaps'] == 575,
            'physical primary edge count')
    require(row['maximumAtomicPending'] == row['signedEpochTrace']['maximumAtomicPending'],
            'atomic debt ledger')
    require(rx['offeredFrames'] == rx['udrReads'] == rx['rxInvocations']
        == rx['softwareRingNewBytes'] == 96 and rx['softwareRingInitialBytes'] == 0,
        'RX byte balance')
    require(rx['lostByteIds'] == [] and rx['dorEvents'] == rx['firmwareLossFlags'] == 0,
            'unexpected RX loss')
    require(rx['nestedRxInvocations'] > 0 and rx['maximumRxOwnCycles'] == 83
        and rx['maximumRxReadPrefixCycles'] == 33, 'actual nested RX execution')
    require(len(rx['byteReads']) == 96, 'read trace length')
    for i, read in enumerate(rx['byteReads']):
        require(read['id'] == i and read['value'] == (73*i+19) % 256
            and read['start'] == start+i*640 and read['complete'] == start+i*640+616
            and read['status'] == 0 and read['readComplete'] == read['readAccess']+1
            and read['readComplete'] >= read['complete'], f'RX frame/read {board}/{phase}/{i}')
    require(rx['maximumFrameCompleteToUdrCycles'] == max(
        r['readComplete']-r['complete'] for r in rx['byteReads']), 'RX latency reduction')
    require(row['releaseProof'] is False and rx['releaseProof'] is False, 'finite evidence scope')


def verify_controls(rows):
    expected = (
        ('held-third-byte', 1886, [0, 1, 2, 3], [], 4, 0, 0),
        ('hardware-overrun', 1921, [0, 1, 3], [2], 2, 8, 0),
        ('software-ring-full', 616, [0], [], 0, 1, 127),
    )
    require(len(rows) == len(expected), 'control count')
    for row, (name, selection, ids, lost, software, flags, initial) in zip(rows, expected):
        rx = row['rx']
        require(row['case'] == name and row['initialSelectionCycle'] == selection, 'control fixture')
        require([r['id'] for r in rx['byteReads']] == ids
            and rx['lostByteIds'] == lost and rx['udrReads'] == len(ids)
            and rx['offeredFrames'] == len(ids)+len(lost), 'control hardware ledger')
        require(rx['softwareRingNewBytes'] == software and rx['firmwareLossFlags'] == flags
            and rx['softwareRingInitialBytes'] == initial and rx['dorEvents'] == len(lost),
            'control software/error ledger')
        for read in rx['byteReads']:
            require(read['value'] == 65+read['id'] and read['start'] == read['id']*640
                and read['complete'] == read['start']+616
                and read['status'] == (8 if name == 'hardware-overrun' and read['id'] == 3 else 0)
                and read['readComplete'] == read['readAccess']+1, 'control payload/status chronology')


def main():
    args = options()
    with ExitStack() as stack:
        archives, read_local, extracted_base, verification = load_inputs(args, stack)
        old, new = archives[1821], archives[1822]
        report = dict(result='PASS', modelSource=MODEL, testedMerges=MERGES,
            canonicalArchiveSha256=ARCHIVES, scriptSha256=digest(Path(__file__).read_bytes()),
            inputVerification=verification,
            comparison='Complete canonical JSON equality, with no excluded fields or numeric tolerance',
            releaseProof=False, boards={})
        summaries = {1821: archived_json(old, 1821, 'summary.json', extracted_base),
                     1822: archived_json(new, 1822, 'summary.json', extracted_base)}
        hosted = archived_json(new, 1822, REPLAY, extracted_base)
        report['hostedReplaySha256'] = digest(new.read(REPLAY))
        require(hosted['candidate_sha'] == MERGES[1822] and hosted['releaseProof'] is False,
                'hosted replay provenance/scope')
        require(hosted['timer0CompareFlagDelayCycles'] == 64, 'Timer0 compare flag convention')
        for run in MERGES:
            require(summaries[run]['sha'] == MERGES[run], 'summary merge')
        for board in BOARDS:
            local_name = f'rx-smoke-1821-{board}.json'
            raw = read_local(local_name)
            require(digest(raw) == LOCAL_HASHES[board], 'independent local report SHA256')
            local = json.loads(raw)
            p = local['provenance']
            require(p['modelRef'] == MODEL and p['testedMerge'] == MERGES[1821]
                and p['archiveSha256'] == ARCHIVES[1821] and p['assertionsEnabled'] is True,
                'local replay provenance')
            rows = hosted['boards'][board]['nestedRxCases']
            controls = hosted['boards'][board]['rxControlCases']
            require(canonical(rows) == canonical(local['rows']), f'{board}: whole nested cases differ')
            require(canonical(controls) == canonical(local['controls']), f'{board}: whole controls differ')
            require([(r['initialTimer0PrescalerPhase'], r['actualRx']['peripheralBeforeReadAtEqualCycle'])
                for r in rows] == [(p, o) for p in (0, 32, 63) for o in (False, True)], 'all six cases')
            for row in rows:
                verify_nested(board, row)
            verify_controls(controls)
            files = {}
            for name in MEMBERS:
                member = f'{board}/{name}'
                before, after = old.read(member), new.read(member)
                require(before == after, f'changed binary bytes: {member}')
                sha = digest(after)
                files[name] = dict(sha256=sha, bytes=len(after), identical=True)
                for run in MERGES:
                    target = summaries[run]['targets'][board]
                    if name.endswith('.elf'):
                        require(sha == target['elf_sha256'] == p['elfSha256']
                            == hosted['metadata'][board]['elf_sha256'], 'ELF provenance')
                    elif name.startswith('build/'):
                        require(sha == target['image_sha256'][Path(name).name], 'image summary hash')
            report['boards'][board] = dict(localReport=local_name,
                localReportSha256=LOCAL_HASHES[board], hostedNestedCases=6, hostedControlCases=3,
                completeCaseEquality=True, exactIdsAndPayloads=True, motionInvariants=True,
                offeredFrames=sum(r['actualRx']['offeredFrames'] for r in rows),
                udrReads=sum(r['actualRx']['udrReads'] for r in rows),
                softwareBytes=sum(r['actualRx']['softwareRingNewBytes'] for r in rows),
                lostFrames=sum(len(r['actualRx']['lostByteIds']) for r in rows),
                completedSlots=sum(r['completedSlots'] for r in rows),
                cmpRises=sum(r['cmpPhysicalRises'] for r in rows),
                physicalERises=sum(r['physicalRises'] for r in rows),
                maximumFrameCompleteToUdrCycles=max(r['actualRx']['maximumFrameCompleteToUdrCycles'] for r in rows),
                maximumCompareResponseCycles=max(r['maximumCompareResponseCycles'] for r in rows),
                maximumAtomicPending=max(r['maximumAtomicPending'] for r in rows),
                maximumDeliveredAgeCycles=max(r['maximumDeliveredAgeCycles'] for r in rows),
                peakStackBytes=max(r['peakStackBytes'] for r in rows), binaryMembers=files)
    values = list(report['boards'].values())
    report['totals'] = {key: sum(v[key] for v in values) for key in (
        'offeredFrames', 'udrReads', 'softwareBytes', 'lostFrames', 'completedSlots',
        'cmpRises', 'physicalERises')}
    report['totals'].update(nestedCases=sum(v['hostedNestedCases'] for v in values),
        controlCases=sum(v['hostedControlCases'] for v in values),
        identicalElfMembers=sum(name.endswith('.elf') for v in values for name in v['binaryMembers']),
        identicalApplicationEepromBootloaderImageMembers=sum(
            name.startswith('build/') and not name.endswith('.elf')
            for v in values for name in v['binaryMembers']),
        identicalRecoveryPayloadMembers=sum(name == 'recovery-text.bin'
            for v in values for name in v['binaryMembers']))
    output = args.output or Path(__file__).with_suffix('.selected.json' if args.mode == 'selected' else '.json')
    output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(result='PASS', output=str(output), sha256=digest(output.read_bytes()),
        scriptSha256=report['scriptSha256'], totals=report['totals']), indent=2))


if __name__ == '__main__':
    main()
