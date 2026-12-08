#!/usr/bin/env python3
"""CU-022: inspect existing canonical linked evidence; no build or WCET proof.

Use matched, qualified input images. Deltas alone are not attributable to CU-022
if unrelated firmware/compiler/test modes differ. All hashes and frame values
refer to the actual archived ELF/disassembly, not a source-size estimate.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
RULE_BITS = (0x3ee66666, 0x3fcccccd, 0x3da3d70a, 0x3ee8ba2e,
             0x400ccccd, 0x3e228a28, 0x3f266666, 0x3fcccccd,
             0x3e23d70a, 0x3ee66666, 0x40400000, 0x3da3d70a)
PREPARED = '_ZN21TemperatureController19autotunePIDPrepared'
WRAPPER = '_ZN21TemperatureController11autotunePID'
MENU = '_ZN9UIDisplay12finishAction'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def elf_inventory(elf, disassembly):
    require(elf[:7] == b'\x7fELF\x01\x01\x01' and struct.unpack_from('<H', elf, 18)[0] == 83,
            'expected ELF32 little-endian AVR image')
    with TemporaryDirectory(prefix='cu022-elf-') as tmp:
        path = Path(tmp) / 'firmware.elf'
        path.write_bytes(elf)
        raw = subprocess.check_output(['readelf', '-sW', str(path)], text=True, timeout=30)
        secs = subprocess.check_output(['readelf', '-SW', str(path)], text=True, timeout=30)
    sections = {int(i): (name, int(addr, 16), int(off, 16), int(size, 16))
                for i, name, addr, off, size in re.findall(
                    r'^\s*\[\s*(\d+)\]\s+(\.\S+)\s+\S+\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)', secs, re.M)}
    symbols = [dict(address=int(a, 16), bytes=int(n), kind=k, section=int(i), name=name)
               for a, n, k, i, name in re.findall(
                   r'^\s*\d+:\s+([0-9a-f]+)\s+(\d+)\s+(FUNC|OBJECT)\s+\S+\s+\S+\s+(\d+)\s+(\S+)$', raw, re.M)]
    def symbol_bytes(s):
        section, addr, off, size = sections[s['section']]
        start = s['address'] - addr
        require(section == '.text' and 0 <= start <= size - s['bytes'], 'rule table is not within .text')
        return elf[off + start:off + start + s['bytes']]
    rules = [s for s in symbols if s['kind'] == 'OBJECT' and s['name'].startswith('_ZZ' + PREPARED[2:])
             and s['name'].endswith('5rules')]
    require(len(rules) == 1 and rules[0]['bytes'] == 48, 'expected one 48-byte linked rule table; review if optimized differently')
    rule_data = symbol_bytes(rules[0])
    require(struct.unpack('<12I', rule_data) == RULE_BITS, 'linked rule coefficients changed')
    functions = [s for s in symbols if s['kind'] == 'FUNC' and s['name'].startswith((PREPARED, WRAPPER, MENU))]
    prepared = [s for s in functions if s['name'].startswith(PREPARED)]
    require(prepared and any(s['name'].startswith(MENU) for s in functions), 'prepared/menu function symbol missing; inspect new layout')
    labels = {}
    instructions = {}
    callers = []
    current = None
    targets = {s['address'] for s in prepared}
    for line in disassembly.splitlines():
        label = re.match(r'^([0-9a-f]+) <(.*)>:$', line)
        if label:
            current = int(label[1], 16)
            labels[current] = label[2]
            continue
        op = re.match(r'^\s*([0-9a-f]+):\s+(?:[0-9a-f]{2}\s+)+([a-z]+)\s*(.*)$', line)
        if not op:
            continue
        address, opcode, operands = int(op[1], 16), op[2], op[3]
        instructions[address] = (opcode, operands.split(';', 1)[0].strip().lower())
        if opcode in ('call', 'rcall', 'jmp', 'rjmp'):
            target = re.search(r';\s*0x([0-9a-f]+)\s+<', operands)
            if target and int(target[1], 16) in targets and current not in targets:
                callers.append(dict(site=address, instruction=opcode, target=int(target[1], 16),
                                    caller=labels.get(current, '?')))
    require(callers, 'no direct Prepared entry found; inspect indirect callers/changed lowering')
    addresses = sorted(instructions)
    def entry_frame(s):
        i = addresses.index(s['address'])
        ops = [instructions[a] for a in addresses[i:i + 32]]
        pushes = 0
        while ops and ops[0][0] == 'push':
            pushes += 1
            ops.pop(0)
        # Only recognize the actual straightforward AVR GCC entry sequence.
        # Anything else needs disassembly review; never guess a frame size.
        norm = [(op, arg.replace(' ', '').replace('\t', '')) for op, arg in ops]
        if norm[:2] != [('in', 'r28,0x3d'), ('in', 'r29,0x3e')]:
            return None
        low = re.fullmatch(r'r28,0x([0-9a-f]+)', norm[2][1]) if norm[2][0] == 'subi' else None
        high = re.fullmatch(r'r29,0x([0-9a-f]+)', norm[3][1]) if norm[3][0] == 'sbci' else None
        suffix = [('in', 'r0,0x3f'), ('cli', ''), ('out', '0x3e,r29'),
                  ('out', '0x3f,r0'), ('out', '0x3d,r28')]
        if low and high and norm[4:9] == suffix:
            locals_ = int(low[1], 16) + (int(high[1], 16) << 8)
            return dict(savedRegisters=pushes, locals=locals_, returnPC=3,
                        entryBytes=pushes + locals_ + 3)
        return None
    for s in prepared:
        s['entryFrame'] = entry_frame(s)
    allocated = b''.join(elf[off:off+size] for name, addr, off, size in sections.values()
                         if name in ('.text', '.data'))
    state = [s for s in symbols if s['kind'] == 'OBJECT' and re.match(r'^_ZL\d+autotune', s['name'])]
    frames = [s['entryFrame'] for s in prepared]
    return dict(prepared=prepared, functions=functions, directPreparedEntries=callers,
                preparedLinkedBytes=sum(s['bytes'] for s in prepared),
                wrapperLinkedBytes=sum(s['bytes'] for s in functions if s['name'].startswith(WRAPPER)),
                menuLinkedBytes=sum(s['bytes'] for s in functions if s['name'].startswith(MENU)),
                preparedEntryFrameMax=max(f['entryBytes'] for f in frames) if all(frames) else None,
                directPreparedEntryCount=len(callers),
                ruleTable=rules[0], ruleBits=list(RULE_BITS), ruleBytesSha256=sha(rule_data),
                namedAutotuneStateBytes=sum(s['bytes'] for s in state), state=state,
                savedTextOccurrences=allocated.count(b'PID autotune finished; saved\0'),
                reportOnlyTextOccurrences=allocated.count(b'PID autotune finished; values not saved\0'))


def inspect(path, expected_sha, digest=None):
    archive_digest = sha(path.read_bytes())
    require(digest is None or archive_digest == digest.removeprefix('sha256:'), 'ZIP digest mismatch')
    with ZipFile(path) as archive:
        require(len(set(archive.namelist())) == len(archive.namelist()) and archive.testzip() is None,
                'duplicate member or CRC failure')
        summary = json.loads(archive.read('summary.json'))
        a73 = json.loads(archive.read('a73-linked.json'))
        require(summary['sha'] == a73['merge'] == expected_sha, 'unexpected tested SHA')
        require(not summary['failures'] and not a73['archiveFailures'], 'archive reports failed checks')
        require(set(summary['targets']) == set(a73['boards']) == set(BOARDS), 'incomplete four-board set')
        boards = {}
        for board in BOARDS:
            s, a = summary['targets'][board], a73['boards'][board]
            elf = archive.read(board + '/build/Repetier.ino.elf')
            dis = archive.read(board + '/disassembly.txt')
            require(sha(elf) == s['elf_sha256'] == a['hashes']['build/Repetier.ino.elf'], 'ELF hash mismatch: ' + board)
            require(sha(dis) == a['hashes']['disassembly.txt'], 'disassembly hash mismatch: ' + board)
            info = elf_inventory(elf, dis.decode())
            info.update(elfSha256=sha(elf), flash=s['flash_bytes'], globalSram=s['global_sram_bytes'],
                        recoveryPadding=s['recovery_verification']['padding_bytes'],
                        foregroundDiagnosticBytes=a['foreground']['diagnosticBytes'],
                        conditionalFreeBytes=a['conditionalFreeBytes'],
                        conditionalLeaseCycles=a['conditionalLeaseResponse']['fromCompareEqualityCycles'],
                        renewal=a['renewBound'],
                        preparedWitness=[w for w in a['foreground']['witness'] if 'autotunePIDPrepared(' in w['function']])
            boards[board] = info
    return dict(testedSha=expected_sha, zipSha256=archive_digest, a73ReleaseProof=a73['releaseProof'], boards=boards)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('--sha', required=True)
    p.add_argument('--digest')
    p.add_argument('--candidate', type=Path)
    p.add_argument('--candidate-sha')
    p.add_argument('--candidate-digest')
    args = p.parse_args()
    require(bool(args.candidate) == bool(args.candidate_sha), 'candidate requires exact candidate SHA')
    report = {'baseline': inspect(args.archive, args.sha, args.digest)}
    if args.candidate:
        report['candidate'] = inspect(args.candidate, args.candidate_sha, args.candidate_digest)
        keys = ('flash', 'globalSram', 'recoveryPadding', 'foregroundDiagnosticBytes', 'conditionalFreeBytes',
                'conditionalLeaseCycles', 'namedAutotuneStateBytes', 'savedTextOccurrences', 'reportOnlyTextOccurrences',
                'preparedLinkedBytes', 'wrapperLinkedBytes', 'menuLinkedBytes', 'preparedEntryFrameMax',
                'directPreparedEntryCount')
        def delta(b, k):
            before, after = report['baseline']['boards'][b][k], report['candidate']['boards'][b][k]
            return after - before if before is not None and after is not None else None
        report['delta'] = {b: {k: delta(b, k) for k in keys} for b in BOARDS}
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
