"""Exact Task0032 ownership review. See Task0032-p0-ownership.md.

Replay the reviewed PC partition on the original image, never execute a
build input in A73. review-lto-stores.py independently reconstructs the
partition from trusted LTO inputs. The valid-object and ABI premises of
P0 apply to typed data, the stack, CRT and libc destinations throughout.
"""
from bisect import bisect_right
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
import re

import linked_response as response
import linked_stack
import linked_structure
import system_register_sites

# SHA-256 over board, complete ELF, sources, symbols, listing and store review.
REVIEW = {
    'RF1000': '42f2c05b22e373cd7b6bae3841601d24cd4b6dcbd72876e28e10eee424a94443',
    'RF2000': '349595bc7adfd48fe98ea1e567a0d7f8668d38b76ca9088989a7b6ead7944fa2',
    'RF2000v2': 'c31e02c7d7f81b9ca08c67a6600f1b003f814bc631970f64e9770bca0fda4a77',
    'RF2000-X44': '67a756e4f9ca5ef0ad53da0a692691d0a72b17e872efb11ecc6e8afd02bdcfe1',
}
# The second fingerprints include the new ELF and objdump hashes.
# All original ownership, GPIO and timing walks run on the actual inputs.
REVIEW_DEC28 = {
    'RF1000': '0e08257be14a7dfb769a011233cde497db46e776e584eab9b21baf8b3d69f6d4',
    'RF2000': '4c101dded073b15d063445b85864f34c52aa6ecc8cc33f3693efae344a10894e',
    'RF2000v2': 'ab810e7309a275b41e0de4f53bc39300fae8d541a951f4fa0a18e74871587d74',
    'RF2000-X44': '361881b5f9389636b81380c182ea9a8f4e56dae3042447efe2f8c6877f3707b5',
}
LIB = {'.do_clear_bss_loop': 1, '__do_copy_data': 1, 'strtod': 8, 'memcpy': 1, 'memcpy_P': 1}


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def literal_sites(board, labels):
    """Data-space addresses at byte offsets of the reviewed LTO functions."""
    small = board == 'RF1000'
    sites = {}

    def add(owner, offsets, destinations):
        entry, = [pc for pc, label in labels.items()
                  if label.removeprefix('(anonymous namespace)::').startswith(owner+'(')]
        assert len(offsets) == len(destinations)
        for offset, addr in zip(offsets, destinations):
            assert entry+offset not in sites
            sites[entry+offset] = addr

    add('UsbSerial::begin', [4, 60], [0xc1]*2)
    if board != 'RF2000-X44':
        add('failHeaterLease', [20], [0x102])
    if small:
        add('broadcastRegister', [22,38,50,62,74,106,118,130,142,154], ([0x105]+[0x10b]*4)*2)
        add('lcdStartController', [10,20,26,32,38,52,64,76], [0x107,0x10a]+[0x107]*3+[0x108]*3)
        add('cutMachineOutputsForReset', [20,36], [0x10b,0x108])
    else:
        add('broadcastRegister', [22,38,58,70,102,114,134,146], ([0x105]+[0x10b]*3)*2)
        add('lcdStartController', [10,22,28,34,48,60,72], [0x107,0x104,0x107,0x107]+[0x108]*3)
        add('AccessoryOutputs::initializeCaseLight', [8,14,28,38,88,92],
            [0xa0,0xa1,0x102,0x101,0xa0,0xa1])
        add('cutMachineOutputsForReset', [28,44,54] if board == 'RF2000-X44' else [30,48,58],
            [0x108,0x102,0xa0])
    return sites


def indirect(board, code, ins, labels):
    """Include cold stores. decode_linked removed the 13 inline dispatch tables."""
    first = linked_structure.START_STOP[board][0]+2
    assert labels[first] == '__ctors_end'
    # The vector/constant region has one apparent STD in the math constants.
    assert {p for p, (_, op, _) in ins.items() if p < first and op in ('st','std')} == {0xf8}
    literals = literal_sites(board, labels)
    ordered = sorted(labels)
    result = {}
    library = Counter()
    for pc, (width, op, args) in sorted(ins.items()):
        if pc < first or op not in ('st', 'std'):
            continue
        assert width == 2
        start = ordered[bisect_right(ordered, pc)-1]
        name = labels[start]
        if pc in literals:
            role = literals.pop(pc)
        elif name.startswith('ZMotion::guardedRise('):
            assert pc == start+42 and response.word(code, pc) == 0x8360
            role = 'step'
        elif name == '__vector_21':
            assert response.word(code, pc) in (0x8391, 0x8380)
            role = 'pendingSteps'
        elif name in LIB or name == 'memset':
            library[name] += 1
            role = name
        else:
            role = 'object'
        result[pc] = role
    dual = board in ('RF2000', 'RF2000v2')
    assert not literals and library == (LIB if dual else dict(LIB, memset=1))
    assert list(result.values()).count('step') == 1
    assert list(result.values()).count('pendingSteps') == (4 if dual else 2)
    return result


def direct(board, code, ins, row, irq):
    """Cross-check the reached register set against the complete code region."""
    first = linked_structure.START_STOP[board][0]+2
    system = response.direct_writes(row['foregroundMask'], irq)
    assert len(system) == 115 and response.digest(system) == response.write_digest(board, row)
    assert not any(reg in {'CLKPR','GTCCR','PRR0','PRR1','EIMSK','PCICR',
                           'SPCR','ACSR','SMCR','SPMCSR','UCSR1B','UCSR2B','UCSR3B'}
                   for _, reg, _ in system)
    # FirmwareMain clears both masks on entry, before starting Timer0.
    for timer in (2, 4):
        (pc, op, contexts), = [(p, op, owners) for (p, reg, op), owners in system.items()
                               if reg == f'TIMSK{timer}']
        assert op == 'sts' and contexts == ['fg'] and response.word(code, pc) == 0x9210
    found, sites = set(), []
    for pc, (w, op, operands) in sorted(ins.items()):
        if pc < first or op not in ('sts', 'out', 'sbi', 'cbi'):
            continue
        addr = int(operands.split(',')[0], 0) + (0 if op == 'sts' else 32)
        if addr >= 0x200:
            continue
        assert 0x20 <= addr < 0x200
        sites.append((pc, addr, code[pc:pc+w].hex()))
        site = system_register_sites.register_site(pc, op, operands)
        if site and site[1] != 'SREG':
            found.add((pc, site[1], op))
    # CRT watchdog reset-mode change before main, I=0. No other unwalked writer.
    p = first+32
    assert code[p-4:p+8] == bytes.fromhex('a895 88e1 8093 6000 1092 6000')
    assert found == set(system) | {(p, 'WDTCSR', 'sts'), (p+4, 'WDTCSR', 'sts')}
    return sites


def ldi(code, pc, reg):
    w = response.word(code, pc)
    assert w & 0xf0f0 == 0xe000 | (reg-16) << 4
    return (w & 15) | ((w >> 4) & 240)


def pending_steps(code, ins, symbols, entries, roles):
    # The inline extruder pulses store a two-byte balance through Z.
    # Both branches share the same literal SRAM address on dual boards.
    pairs = [p for p, role in roles.items() if role == 'pendingSteps']
    dst, size = response.symbol(symbols, 'Printer::extrusionOutput')
    lo = pairs[0] - (50 if len(pairs) == 4 else 6)
    assert size == 17 and 0x800200 <= dst <= 0x802200-size
    assert ldi(code, lo, 30) + 256*ldi(code, lo+2, 31) == dst-0x800000
    for p in range(lo+2, pairs[0], 2):
        assert all(lo <= src < p for src in entries.get(p, ()))
        if p >= lo+4 and p in ins:
            _, op, args = ins[p]
            assert op in ('sbi','lds','cpse','rjmp','sub','sbc','sbrc','inc','ld','and','breq','cpi','sts')
            assert not args.startswith(('r30,','r31,'))
    if len(pairs) == 4:
        assert entries[pairs[2]-2] == {lo+36} and ins[lo+36][1] == 'breq'
        assert ins[pairs[2]-4][1] == 'rjmp'
    for high, low in zip(pairs[::2], pairs[1::2]):
        assert low == high+2 and not entries.get(high) and not entries.get(low)
        assert code[high:low+2] == bytes.fromhex('9183 8083')


def step(board, code, ins, symbols, entries):
    entry, length = response.symbol(symbols, r'ZMotion::guardedRise\(.*')
    assert code[entry:entry+46] == bytes.fromhex(
        '0f93 1f93 fc01 0115 1105 81e0 2807 3105 e8f4 9081 692b 7727 '
        '80918400 90918500 b199 05c0 8017 9107 10f0 6083 7395')
    assert {x: entries[x] for x in range(entry+2, entry+46, 2) if entries.get(x)} == {entry+36: {entry+32}}
    assert all(entry <= p < entry+length for x in range(entry+46, entry+length, 2)
               for p in entries.get(x, ()))

    pins = []
    for pc in sorted(entries[entry]):
        assert ins[pc][1] == 'call' and response.absolute(code, pc, 0x940e) == entry
        assert not any(entries.get(x) for x in range(pc-4, pc+2, 2))
        pins.append((ldi(code, pc-4, 24)+256*ldi(code, pc-2, 25), ldi(code, pc-6, 22)))
    assert sorted(pins) == sorted([(0x31,1), (0x31,64), (0x10b if board == 'RF1000' else 0x31,8)])
    return pins


def verify(z, board, row, code, symbols, ins, labels, entries):
    assert __debug__ and linked_stack.accepted(board, row, row['interrupts'])
    assert not re.search(r'\b(port_to_\w+_PGM|digital_pin_to_\w+_PGM|digitalWrite|pinMode)\b', symbols)
    flags = re.findall(r'^compiler\.cpp\.extra_flags=(.*)$', z.read(board+'/properties.txt').decode(), re.M)
    suffix = 'RF2000 -DNUM_EXTRUDER=1' if board == 'RF2000-X44' else board
    assert flags == ['-DMOTHERBOARD=DEVICE_TYPE_'+suffix]
    assert b'774/774 identical instruction sequences' in z.read('host/fastio-template.txt')
    reg = direct(board, code, ins, row, row['interrupts'])
    ptr = indirect(board, code, ins, labels)
    pending_steps(code, ins, symbols, entries, ptr)
    return dict(board=board, sourceFingerprint=row['sourceOwnershipFingerprint'],
                elf=row['hashes']['build/Repetier.ino.elf'], inputDigest=row['conservativeStack']['inputDigest'],
                directMmio=len(reg), peripheralWriteSites=115, earlyWatchdogStores=2,
                writeSiteSha256=row['checkedLeaseResponse']['directWrites'],
                directSha256=digest(reg), indirectStores=len(ptr),
                indirectSha256=digest([(p, response.word(code,p), role) for p, role in ptr.items()]),
                literalMmio=sum(isinstance(role, int) for role in ptr.values()),
                stepPins=[list(pin) for pin in step(board, code, ins, symbols, entries)],
                genericGpioTablesAbsent=True, allocatorSymbolsAbsent=True, baselineGuardCallersMatched=True,
                additionalLifetimeExclusions=False, reviewedImageMatched=True, softwareReleaseDecision=False)


def accepted(board, row, irq):
    review = row['reviewedImageOwnership']
    fg = row['foreground']
    image = linked_structure.crossing(board, row)
    reviewed = (image.ownership,) if image else (REVIEW[board], REVIEW_DEC28[board])
    return (digest(review) in reviewed and review['board'] == board
            and review['sourceFingerprint'] == row['sourceOwnershipFingerprint']
            and review['elf'] == row['hashes']['build/Repetier.ino.elf']
            and review['inputDigest'] == linked_structure.listing_digest(board, row)
            and review['writeSiteSha256'] == response.digest(response.direct_writes(row['foregroundMask'], irq))
            and linked_stack.accepted(board, row, irq) and not fg['phaseHypothesesApplied']
            and not fg['reviewedLifetimeCallers'] and set(fg['guardCallers']) == set(linked_stack.GUARDS)
            and all(fg['guardCallers'][g] and all(c.startswith(prefix) for c in fg['guardCallers'][g])
                    for g, (prefix, *_) in linked_stack.GUARDS.items()))


def self_test(row, check):
    """Neither an old GPIO assertion nor a matching cycle count grants ownership."""
    owner, timing = 'exactReviewedSourceElfMmio', 'progressCheckToPublication'
    assert check(row)[owner] and check(row)[timing]
    invalid = (
        lambda r: r['reviewedImageOwnership'].update(gpioTablesMatched=True),
        lambda r: r['reviewedImageOwnership'].update(reviewedImageMatched=False),
        lambda r: r['reviewedImageOwnership'].update(literalMmio=0),
        lambda r: r['reviewedImageOwnership'].update(indirectSha256=''),
        lambda r: r['reviewedImageOwnership'].update(directSha256=''),
        lambda r: r['reviewedImageOwnership']['stepPins'][0].reverse(),
        lambda r: r['reviewedImageOwnership'].update(inputDigest=''),
        lambda r: r.update(sourceOwnershipFingerprint=''),
        lambda r: r['hashes'].update({'build/Repetier.ino.elf':'0'*64}),
        lambda r: r['foregroundMask']['explicitSystemRegisterSites'].clear(),
        lambda r: r['foreground']['guardCallers'].clear(),
        lambda r: r['foreground'].update(phaseHypothesesApplied=True),
        lambda r: r.pop('conservativeStack'),
    )
    for mutate in invalid:
        damaged = deepcopy(row)
        mutate(damaged)
        result = check(damaged)
        assert not result[owner] and not result[timing]
    for key in row['progressGrantBound']:
        damaged = deepcopy(row)
        for group in ('progressGrantBound', 'progressGrantDiagnostic'):
            value = damaged[group][key]
            if isinstance(value, list):
                damaged[group][key] = list(reversed(value))
            elif isinstance(value, str):
                damaged[group][key] = '0x0'
            elif isinstance(value, bool):
                damaged[group][key] = not value
            else:
                damaged[group][key] -= 1
        assert not check(damaged)[timing], key
    damaged = deepcopy(row)
    damaged['progressGrantDiagnostic']['verified'] = False
    assert not check(damaged)[timing]
    return len(invalid)+len(row['progressGrantBound'])+1
