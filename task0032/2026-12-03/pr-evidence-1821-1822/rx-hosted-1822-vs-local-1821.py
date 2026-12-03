#!/usr/bin/env python3
"""Compare hosted #1822 RX evidence with the independently run #1821/9f70 cases.

Run from any directory; inputs and output reside beside this script.
Only the comparison JSON is written. No interpreter rerun or repository write.
This verifies finite replay evidence and binary identity, not release readiness.
"""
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


def archived_json(archive, run, name):
    raw = archive.read(name)
    require(raw == (BASE / f'canonical-{run}' / name).read_bytes(),
            f'extracted member differs from original ZIP: {run}/{name}')
    return json.loads(raw)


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
    for run, expected in ARCHIVES.items():
        require(digest((BASE / f'canonical-{run}.zip').read_bytes()) == expected,
                f'original archive SHA256: {run}')
    report = dict(result='PASS', modelSource=MODEL, testedMerges=MERGES,
        canonicalArchiveSha256=ARCHIVES, scriptSha256=digest(Path(__file__).read_bytes()),
        comparison='Complete canonical JSON equality, with no excluded fields or numeric tolerance',
        releaseProof=False, boards={})
    with zipfile.ZipFile(BASE / 'canonical-1821.zip') as old, zipfile.ZipFile(BASE / 'canonical-1822.zip') as new:
        summaries = {1821: archived_json(old, 1821, 'summary.json'),
                     1822: archived_json(new, 1822, 'summary.json')}
        hosted = archived_json(new, 1822, REPLAY)
        report['hostedReplaySha256'] = digest(new.read(REPLAY))
        require(hosted['candidate_sha'] == MERGES[1822] and hosted['releaseProof'] is False,
                'hosted replay provenance/scope')
        require(hosted['timer0CompareFlagDelayCycles'] == 64, 'Timer0 compare flag convention')
        for run in MERGES:
            require(summaries[run]['sha'] == MERGES[run], 'summary merge')
        for board in BOARDS:
            local_path = BASE / f'rx-smoke-1821-{board}.json'
            raw = local_path.read_bytes()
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
            report['boards'][board] = dict(localReport=local_path.name,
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
    output = Path(__file__).with_suffix('.json')
    output.write_text(json.dumps(report, indent=2)+'\n')
    print(json.dumps(dict(result='PASS', output=str(output), sha256=digest(output.read_bytes()),
        scriptSha256=report['scriptSha256'], totals=report['totals']), indent=2))


if __name__ == '__main__':
    main()
