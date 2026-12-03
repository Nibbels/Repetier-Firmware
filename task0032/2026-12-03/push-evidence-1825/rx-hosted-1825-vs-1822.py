#!/usr/bin/env python3
"""Verify exact hosted RX replay and firmware-binary continuity from #1822 to #1825.

Original mode uses ZIPs beside this script unless --evidence-dir is supplied.
Selected mode uses --mode selected --archive-root with a retained archive root;
both manifest pins, both ZIP hashes, and all 819 members per ZIP are checked.
Only the JSON report is written. Standard library only; no repository, network,
original extraction or model rerun. Scope: declared software RX-event schedules,
not a silicon-level loss claim.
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
PINS = {
    1822: dict(sha='b2f132b9dd67a43e4a5eea089b828410cdb2ef30',
        zipSha256='0438ce9c83918b38fd096d985a66805619b4df2e26c412c8c0bb86906ac4edab'),
    1825: dict(sha='75b8538e3a94385f75a7a55375e0eec4e54f1fd5',
        zipSha256='5190490c51d225e755c59d1ff1fa6d5c6e1d9f99e7a6c6e7566d141e92ff7ec4'),
}
RETAINED = {
    1822: dict(commit='200c94eb7de0d7b73dcd44c8a0a2719932720090',
        manifest='task0032/2026-12-03/pr-evidence-1821-1822/manifest.json',
        manifestSha256='91036585214c1dddecd6b3270c6508ba56162037d6b4e12bd2450890097afb0a',
        path='task0032/2026-12-03/pr-evidence-1821-1822/canonical-1822/selected.zip',
        sha256='ac3b1111b905bcb84596cb6c4868072fab632d450a320e6833dbcf70c0b50156',
        event='pull_request'),
    1825: dict(commit='1198ec953adf6b727069a74c35d11fe4f2767e85',
        manifest='task0032/2026-12-03/push-evidence-1825/manifest.json',
        manifestSha256='0fe203a49a7147cce554dfdcc2f181e12cc84d7ddeb4329c9acf2017ce6bc394',
        path='task0032/2026-12-03/push-evidence-1825/canonical-1825/selected.zip',
        sha256='220a47715571555ef60a739347d3573fd8a1635eff36f68c0180f777b52172c0',
        event='push'),
}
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
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def verify_members(archive, expected, label):
    names = archive.namelist()
    require(len(names) == len(set(names)), f'{label}: duplicate ZIP member')
    require(set(names) == set(expected), f'{label}: exact member set differs')
    for name, sha in expected.items():
        # Reading the full member also verifies its ZIP CRC.
        require(digest(archive.read(name)) == sha, f'{label}: member SHA256: {name}')


def load_inputs(args, stack):
    archives = {}
    verification = dict(mode=args.mode, originalZipSha256={n: p['zipSha256'] for n, p in PINS.items()})
    if args.mode == 'selected':
        verification.update(originalArchivesUsed=False, manifests={}, verifiedCanonicalMembers=0)
    for run, pin in PINS.items():
        if args.mode == 'original':
            path, expected, members = args.evidence_dir / f'canonical-{run}.zip', pin['zipSha256'], None
        else:
            retained = RETAINED[run]
            raw = (args.archive_root / retained['manifest']).read_bytes()
            require(digest(raw) == retained['manifestSha256'], f'pinned manifest SHA256: {run}')
            entries = [e for e in json.loads(raw) if e['kind'] == 'canonical' and e['number'] == run]
            require(len(entries) == 1, f'canonical manifest entry: {run}')
            entry = entries[0]
            require(entry['original'] is False and entry['digest'] == pin['zipSha256']
                and entry['sha'] == pin['sha'] and entry['verifiedRunStatus'] == 'success'
                and entry['verifiedRunEvent'] == retained['event'], f'retained provenance: {run}')
            require(entry['retainedPath'] == retained['path']
                and entry['retainedSha256'] == retained['sha256'], f'retained ZIP identity: {run}')
            path, expected, members = args.archive_root / retained['path'], retained['sha256'], entry['memberSha256']
            require(len(members) == 819, f'complete retained inventory: {run}')
        require(digest(path.read_bytes()) == expected, f'{args.mode} ZIP SHA256: {run}')
        archive = stack.enter_context(zipfile.ZipFile(path))
        if members is not None:
            verify_members(archive, members, f'canonical-{run}/selected.zip')
            verification['manifests'][run] = dict(RETAINED[run], verifiedMemberCount=len(members), exactMemberSet=True)
            verification['verifiedCanonicalMembers'] += len(members)
        archives[run] = archive
    return archives, verification


def check_rows(rows, controls):
    require(len(rows) == 6 and len(controls) == 3, 'case counts')
    require([(r['initialTimer0PrescalerPhase'], r['actualRx']['peripheralBeforeReadAtEqualCycle'])
        for r in rows] == [(p, o) for p in (0, 32, 63) for o in (False, True)], 'phase/order coverage')
    for row in rows:
        require(row['completedSlots'] == 576 and row['cmpPhysicalRises'] == 32
            and row['physicalRises'] == 812 and row['finalPending'] == 0, 'motion/CMP/E balance')
        require(row['cmpServiceGateVisits'] > 0 and row['releaseProof'] is False, 'gate/scope')
        rx, schedule = row['actualRx'], row['receiveSchedule']
        require(rx['offeredFrames'] == rx['udrReads'] == rx['softwareRingNewBytes'] == 96
            and rx['lostByteIds'] == [] and rx['dorEvents'] == rx['firmwareLossFlags'] == 0,
            'RX byte/error balance')
        require(len(rx['byteReads']) == 96 and rx['nestedRxInvocations'] > 0, 'actual RX trace')
        require(schedule['frames'] == 96 and schedule['framePeriod'] == 640
            and schedule['completionAfterStart'] == 616
            and schedule['analogSamplingValidated'] is False and rx['releaseProof'] is False,
            'declared software event schedule')
        for i, read in enumerate(rx['byteReads']):
            require(read['id'] == i and read['value'] == (73*i+19) % 256 and read['status'] == 0
                and read['start'] == schedule['firstDetectedStart']+640*i
                and read['complete'] == read['start']+616
                and read['readComplete'] == read['readAccess']+1
                and read['readComplete'] >= read['complete'], 'RX ID/payload/read chronology')
    expected = (
        ('held-third-byte', [0, 1, 2, 3], [], 4, 0),
        ('hardware-overrun', [0, 1, 3], [2], 2, 8),
        ('software-ring-full', [0], [], 0, 1),
    )
    for row, (name, ids, lost, software, flags) in zip(controls, expected):
        rx = row['rx']
        require(row['case'] == name and [r['id'] for r in rx['byteReads']] == ids
            and rx['lostByteIds'] == lost and rx['softwareRingNewBytes'] == software
            and rx['firmwareLossFlags'] == flags, 'control result')
        for read in rx['byteReads']:
            require(read['value'] == 65+read['id']
                and read['status'] == (8 if name == 'hardware-overrun' and read['id'] == 3 else 0),
                'control payload/flag association')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('original', 'selected'), default='original')
    parser.add_argument('--evidence-dir', type=Path, default=BASE)
    parser.add_argument('--archive-root', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.mode == 'selected' and args.archive_root is None:
        parser.error('selected mode requires --archive-root')
    if args.mode == 'original' and args.archive_root is not None:
        parser.error('--archive-root requires selected mode')
    if args.output is None:
        args.output = Path(__file__).with_suffix('.selected.json' if args.mode == 'selected' else '.json')
    report = dict(result='PASS', scope='Exact hosted software replay continuity under declared RX-event timing',
        releaseProof=False, siliconLossClaim=False, scriptSha256=digest(Path(__file__).read_bytes()),
        testedShas={n: p['sha'] for n, p in PINS.items()}, inputs={}, boards={})
    with ExitStack() as stack:
        archives, verification = load_inputs(args, stack)
        report['inputVerification'] = verification
        summaries, hosted = {}, {}
        for run, archive in archives.items():
            summary_raw, replay_raw = archive.read('summary.json'), archive.read(REPLAY)
            summaries[run], hosted[run] = json.loads(summary_raw), json.loads(replay_raw)
            require(summaries[run]['sha'] == hosted[run]['candidate_sha'] == PINS[run]['sha'], 'report SHA identity')
            require(hosted[run]['releaseProof'] is False and hosted[run]['timer0CompareFlagDelayCycles'] == 64,
                    'scope/Timer0 compare convention')
            require(set(hosted[run]['boards']) == set(BOARDS), 'four-board coverage')
            report['inputs'][run] = dict(summarySha256=digest(summary_raw), hostedReplaySha256=digest(replay_raw))
        for board in BOARDS:
            before, after = hosted[1822]['boards'][board], hosted[1825]['boards'][board]
            for key in ('nestedRxCases', 'rxControlCases'):
                require(canonical(before[key]) == canonical(after[key]), f'{board}: complete {key} differ')
            rows, controls = after['nestedRxCases'], after['rxControlCases']
            check_rows(rows, controls)
            binary = {}
            for name in MEMBERS:
                member = board+'/'+name
                old, new = archives[1822].read(member), archives[1825].read(member)
                require(old == new, f'changed binary bytes: {member}')
                sha = digest(new)
                for run in PINS:
                    target = summaries[run]['targets'][board]
                    if name.endswith('.elf'):
                        require(sha == target['elf_sha256'] == hosted[run]['metadata'][board]['elf_sha256'], 'ELF identity')
                    elif name.startswith('build/'):
                        require(sha == target['image_sha256'][Path(name).name], 'image identity')
                binary[name] = dict(bytes=len(new), sha256=sha, identical=True)
            report['boards'][board] = dict(completeNestedCasesEqual=len(rows), completeControlsEqual=len(controls),
                nestedCasesSha256=digest(canonical(rows)), controlsSha256=digest(canonical(controls)),
                offeredFrames=sum(r['actualRx']['offeredFrames'] for r in rows),
                udrReads=sum(r['actualRx']['udrReads'] for r in rows),
                softwareBytes=sum(r['actualRx']['softwareRingNewBytes'] for r in rows),
                lostFrames=sum(len(r['actualRx']['lostByteIds']) for r in rows),
                completedSlots=sum(r['completedSlots'] for r in rows),
                cmpRises=sum(r['cmpPhysicalRises'] for r in rows), physicalERises=sum(r['physicalRises'] for r in rows),
                maximumFrameCompleteToUdrCycles=max(r['actualRx']['maximumFrameCompleteToUdrCycles'] for r in rows),
                maximumCompareResponseCycles=max(r['maximumCompareResponseCycles'] for r in rows),
                maximumAtomicPending=max(r['maximumAtomicPending'] for r in rows),
                maximumDeliveredAgeCycles=max(r['maximumDeliveredAgeCycles'] for r in rows), binaryMembers=binary)
    values = list(report['boards'].values())
    report['totals'] = {key: sum(v[key] for v in values) for key in (
        'completeNestedCasesEqual', 'completeControlsEqual', 'offeredFrames', 'udrReads', 'softwareBytes',
        'lostFrames', 'completedSlots', 'cmpRises', 'physicalERises')}
    report['totals'].update(identicalElfMembers=sum(n.endswith('.elf') for v in values for n in v['binaryMembers']),
        identicalApplicationEepromBootloaderImageMembers=sum(n.startswith('build/') and not n.endswith('.elf')
            for v in values for n in v['binaryMembers']),
        identicalRecoveryPayloadMembers=sum(n == 'recovery-text.bin' for v in values for n in v['binaryMembers']))
    args.output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(result='PASS', output=str(args.output), sha256=digest(args.output.read_bytes()),
        scriptSha256=report['scriptSha256'], totals=report['totals']), indent=2))


if __name__ == '__main__':
    main()
