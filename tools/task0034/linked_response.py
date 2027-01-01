"""Cross-check the conditional Timer3-to-last-PORT response on the Task0032 links.

Requires the exact ELF/source match, pinned symbols/listing and A73 graph
walks. Covers direct timer operations under the stated clock, ownership and
ABI premises. No inference about indirect aliases, actual power or release.
"""
from collections import Counter, defaultdict
from copy import deepcopy
import hashlib
import json
import re
from struct import pack, unpack_from

import linked_structure
from lease_response_bound import compose

# Largest masked foreground region, nominal composition, with EECR charges.
LIMITS = {
    'RF1000': (921, 22149, 22156),
    'RF2000': (1193, 22994, 23001),
    'RF2000v2': (1193, 22994, 23001),
    'RF2000-X44': (994, 22350, 22357),
}
# Direct writes including the exact set of contexts reaching each site.
WRITES = {
    'RF1000': 'd00bad2b0dd21fa3d893243b34f2c0e49920d494d47a5c43d0dccfdc96fb3f16',
    'RF2000': 'b24a57ab68ef7970197f9b03fea51cc3e9cd6622d70167cab80dba5e7d4423e7',
    'RF2000v2': 'd9467acdbe3595b6591aeb9a2e0f24acbd05b0283bacc2a5748c4ab06a873400',
    'RF2000-X44': 'ab2761dde3048c75e238202bd4c5e8fa1d27cc24fdb6123d7e6c68dc96d81a72',
}


def write_digest(board, row):
    image = linked_structure.crossing(board, row)
    return image.direct if image else WRITES[board]


def symbol(symbols, pattern):
    (addr, size), = re.findall(r'^([0-9a-f]{8}) ([0-9a-f]{8}) \w ' + pattern + '$', symbols, re.M)
    return int(addr, 16), int(size, 16)


def word(code, pc):
    return unpack_from('<H', code, pc)[0]


def absolute(code, pc, opcode):
    high, low = unpack_from('<HH', code, pc)
    assert high in (opcode, opcode+1)
    return 2*((high & 1)*65536 + low)


def raw_cuts(board, code, symbols, terminal):
    """Decode from vector JMP, without relying on objdump operands or comments."""
    dual = board in ('RF2000', 'RF2000v2')
    count = 3 if dual else 2
    leaf, length = symbol(symbols, r'\(anonymous namespace\)::failHeaterLease\(\).*')

    def owner(name, size):
        addr, n = symbol(symbols, r'(?:\(anonymous namespace\)::' + name +
                         r'|_ZN12_GLOBAL__N_1\d+' + name + r'E\.lto_priv\.\d+)')
        assert n == size and 0x800200 <= addr <= 0x802200-size
        return addr-0x800000

    duties = owner('requestedDuty', count+2)
    failed = owner('heaterLeaseFailed', 1)
    progress = owner('heaterGrantProgress', 1)
    assert failed != progress and all(not duties <= p < duties+count+2 for p in (failed, progress))
    assert terminal['leaf'] == leaf == absolute(code, terminal['cutCall'], 0x940e)

    def cut(pc, clocks, inline):
        def take(data, cost):
            nonlocal pc, clocks
            expected = bytes.fromhex(data) if isinstance(data, str) else data
            assert code[pc:pc+len(expected)] == expected, (board, hex(pc))
            clocks += cost
            pc += len(expected)
            return clocks

        take(pack('<5H', 0xe081, 0x9380, failed, 0x9210, progress), 5)
        pins = {'PB4': take('2c98', 2)}
        if board != 'RF2000-X44':
            mask = '8f7d' if board == 'RF1000' else '8f7b'
            # PORTH, absolute in COMPA and through Z in the leaf.
            pins['PH5' if board == 'RF1000' else 'PH6'] = (
                take('8091 0201 '+mask+' 8093 0201', 5) if inline else
                take('e2e0 f1e0 8081 '+mask+' 8083', 7))
        if board != 'RF1000':
            pins['PE2'] = take('7298', 2)
        if not inline:
            for register, value in ((30, duties & 255), (31, duties >> 8)):
                take(pack('<H', 0xe000 | (value & 240) << 4 | (register-16) << 4 | value & 15), 1)
        for i in range(count):
            take(pack('<HH', 0x9210, duties+i) if inline else pack('<H', 0x8210+i), 2)
        take('1092 7100', 2)  # TIMSK3 off only after all duties and pins are low.
        if not inline:
            take('0895', 5)
            assert pc == leaf+length
        return pins, pc

    fallback = {}
    lease = set()
    for v in (17, 21, 22, *range(32, 32+count)):
        pc = absolute(code, 4*v, 0x940c)
        if v >= 32:
            lease.add(pc)
        # Save r1, r0, SREG and RAMPZ. Clear r1 before using it as zero.
        assert code[pc:pc+14] == bytes.fromhex('1f92 0f92 0fb6 0f92 1124 0bb6 0f92')
        pc += 14
        clocks = 11
        while word(code, pc) & 0xfe0f == 0x920f:
            pc += 2
            clocks += 2
        if v == 22:
            assert code[pc:pc+4] == bytes.fromhex('cdb7 deb7')
            pc += 4
            clocks += 2
        if v < 32:
            flag, read = pc, clocks+1
            assert code[pc:pc+10] == bytes.fromhex('88b3 9091 7100 8923 '+('8e70' if dual else '8670'))
            branch = word(code, pc+10)
            assert branch & 0xfe07 == 0xf001  # forward BREQ skips precisely the cut
            pc += 12
            skip = pc+2*((branch >> 3) & 63)
            clocks += 6  # IN, LDS, AND, ANDI, branch not taken
        if v == 21:
            pins, end = cut(pc, clocks, True)
            assert end == skip
        else:
            assert absolute(code, pc, 0x940e) == leaf
            assert v >= 32 or pc+4 == skip
            pins, _ = cut(leaf, clocks+5, False)
        if v < 32:
            fallback[str(v)] = dict(flagReadSite=hex(flag), cyclesToFlagRead=read,
                normalCheckCycles=7, cyclesFromFirstHandlerInstruction=pins)
    assert len(lease) == 1
    assert max(cut(leaf, 15, False)[0].values()) == terminal['entryToAllLowCycles']
    return dict(cyclesFromFirstHandlerInstruction=pins, clockHz=16000000, priorityFallback=fallback)


def direct_writes(mask, irq):
    sites = defaultdict(list)
    for owner, group in [('fg', mask), *((str(v), irq[v]) for v in sorted(irq))]:
        for pc, reg, op in group['explicitSystemRegisterSites']:
            if reg != 'SREG' and op in ('out', 'sts', 'sbi', 'cbi'):
                sites[int(pc, 16), reg, op].append(owner)
    return sites


def digest(sites):
    return hashlib.sha256(json.dumps(sorted(sites.items()), separators=(',', ':')).encode()).hexdigest()


def transfer_entries(ins, tables, target):
    entries = defaultdict(set)
    for p, (width, op, args) in ins.items():
        if op in ('jmp', 'call', 'rjmp', 'rcall') or (op.startswith('br') and op != 'break'):
            entries[target(args)].add(p)
        elif op in ('cpse', 'sbis', 'sbic', 'sbrs', 'sbrc') and p+width in ins:
            entries[p+width+ins[p+width][0]].add(p)
    for p, targets in tables.items():
        for dest in targets:
            entries[dest].add(p)

    return entries


def timers(code, symbols, ins, tables, target, mask, irq):
    """Check the direct post-setup Timer0 writers and the Timer3 clock."""
    ee = [(op, word(code, int(p, 16))) for p, reg, op in mask['explicitSystemRegisterSites'] if reg == 'EECR']
    assert Counter(ee) == {('sbic', 0x99f9):4, ('sbi', 0x9af8):2, ('sbi', 0x9afa):1,
                           ('sbi', 0x9af9):1, ('out', 0xba1f):1}
    assert not any(reg == 'EECR' for d in irq.values() for _, reg, _ in d['explicitSystemRegisterSites'])
    writes = direct_writes(mask, irq)
    main, size = symbol(symbols, 'main')
    setup = max(p for p, reg, _ in writes if reg == 'TCCR3B' and main <= p < main+size)
    # From the last clock stop through clearing all three compares, /256
    # restart, Timer0 normal /64, pending flag clear and enabling COMPB.
    ready, n = symbol(symbols, r'_ZN12_GLOBAL__N_116heaterLeaseReadyE\.lto_priv\.\d+')
    assert n == 1
    assert code[setup-58:setup+48] == (
        bytes.fromhex('8fb7 f894 10927100 10929100 10929000 10929200 10929500 10929400 '
                      '10929d00 10929c00 10929b00 10929a00 10929900 10929800 9fe0 98bb '
                      '94e0 90939100 21e0 2093') + pack('<H', ready-0x800000) +
        bytes.fromhex('8fbf 14bc 83e0 85bd 80916e00 8d7f 80936e00 14bc 2fb7 f894 '
                      '95bb 80916e00 8460 80936e00 2fbf'))
    terminal = mask['terminalHeaterOffProof']
    assert code[terminal['cutCall']+4:terminal['machineCutCall']] == bytes.fromhex('10929100')
    assert code[terminal['machineLeaf']:terminal['machineLeaf']+8] == bytes.fromhex('10926f00 10926e00')

    entries = transfer_entries(ins, tables, target)

    def straight(p, pattern):
        raw = bytes.fromhex(pattern)
        assert code[p:p+len(raw)] == raw, (hex(p), pattern)
        assert all(p <= src < t for t in range(p+2, p+len(raw), 2) for src in entries.get(t, ())), hex(p)

    assert not any(entries.get(t) for t in range(setup-56, setup+48, 2))

    # Every caller passes a TIMSK0 snapshot in r22. startTimer saves it
    # in r19 and only sets OCIE0A. Exclude entry past a load or the save.
    start, length = symbol(symbols, r'ExtrusionOutput::startTimer\(.*')
    assert len(entries[start]) == 6 and length == 204
    for p in entries[start]:
        assert ins[p][1] in ('call', 'jmp')
        if word(code, p-4) == 0xfd61:
            # ECMP extra pulse. SBRC r22,1 skips the first RJMP only
            # when OCIE0A is clear. Both exits return to the same block.
            straight(p-8, '60916e00 61fd 29cf')
            assert absolute(code, p, 0x940e) == start and word(code, p+4) == 0xcf26
            assert entries[p] == {p-4} and not entries.get(p+4)
            continue
        offset = 6 if word(code, p-2) == 0xff61 else 10
        straight(p-offset, '60916e00 61ff' if offset == 6 else '60916e00 61fd 03c0 ce01')
        assert p not in entries
    prev, = [p for p in (start-4, start-2) if p in ins and p+ins[p][0] == start]
    assert ins[prev][1] in ('ret', 'reti', 'jmp', 'rjmp')
    assert all(start < p < start+length for t in entries if start < t < start+length for p in entries[t])
    assert word(code, start) == 0x2f36
    assert [p-start for p, (_, op, arg) in sorted(ins.items()) if start <= p < start+length
            and ('r19' in arg.split(';')[0] or op in ('call', 'rcall', 'icall', 'eicall')
                 or (op == 'movw' and arg.startswith('r18,')))] == [0, 196, 198]
    straight(start+196, '3260 30936e00')
    assert word(code, start+202) == 0x9508

    def runtime(reg):
        return {p for p, name, _ in writes if name == reg and not main <= p < setup+48}
    assert not any(runtime(reg) for reg in ('TCNT0', 'TCCR0A', 'TCCR0B', 'TCNT3H', 'TCNT3L',
                                           'TCCR3A', 'TCCR3C', 'GTCCR', 'CLKPR', 'PRR0', 'PRR1'))
    assert runtime('TCCR3B') == {terminal['cutCall']+4}
    p, = runtime('OCR0B')
    assert writes[p, 'OCR0B', 'out'] == ['22']
    straight(p-4, '88b5 805c 88bd')  # PWM advances OCR0B by 64
    assert len(runtime('TIFR0')) == 3
    for p in runtime('TIFR0'):
        straight(p-2, '82e0 85bb')  # acknowledge only COMPA
    stops = runtime('TIMSK0') - {terminal['machineLeaf']+4, start+198}
    assert len(stops) == 3
    for p in stops:
        straight(p-6, '20916e00 2d7f 20936e00' if word(code, p) == 0x9320 else '80916e00 8d7f 80936e00')
    # Only the overflow tick and the previously inactive channel can
    # acknowledge flags after setup. Revoke and regrant semantics are
    # separate premises of the exact source/MMIO review.
    assert len(runtime('TIFR3')) == 2
    for p in runtime('TIFR3'):
        if writes[p, 'TIFR3', 'out'] == ['fg', '22']:
            straight(p-2, '81e0 88bb')
        else:
            assert code[p-4:p+2] == bytes.fromhex('9110 01c0 08bb')


def envelope(mask, irq, gpio):
    """Enumerate possible carry-in stacks once COMPB and expiry are visible.

    Only vectors 17/21/22 can then beat COMPB and each tests the expiry.
    Charge any preselected non-nesting vector, the masked part of an old
    Timer1 and the full foreground blackout. Each return may start another
    mask with its mandatory resumed instruction. Count the latter even if
    the first instruction is already included by the mask walker.
    """
    entry = 10
    flight = mask['maxInFlightInstructionCycles']
    body = {v:d['acyclicAdmissionMaskedBodyCycles'] for v, d in irq.items()}
    active = {v:entry+flight+c for v, c in body.items()}
    base = mask['continuousForegroundHeaterResponseCycles'] + flight
    non_nesting = [()] + [(v,) for v in active if v != 17]
    pending = max(base + sum(active[v]+flight for v in timer1+other)
                  for timer1 in ((), (17,)) for other in non_nesting)
    # A previous COMPB may have missed expiry and just rewritten OCR0B.
    # A complete normal-mode wrap plus flag delay covers every new value.
    wait = 256 + active[22] + 257*64
    last = max(max(g['cyclesFromFirstHandlerInstruction'].values())
               for g in [gpio, *gpio['priorityFallback'].values()])
    return wait + pending + entry + last


def charged(row):
    mask = row['foregroundMask']
    return dict(row, foregroundMask={**mask, **mask['eepromAdmission']})


def verify(board, row, code, symbols, ins, tables, target):
    if not __debug__:
        raise RuntimeError('response analysis requires enabled assertions')
    irq = {int(v):d for v, d in row['interrupts'].items()}
    mask = row['foregroundMask']
    assert row['conservativeStack']['inputDigest'] == linked_structure.listing_digest(board, row)
    gpio = raw_cuts(board, code, symbols, mask['terminalHeaterOffProof'])
    assert gpio == row['leaseGpio']
    timers(code, symbols, ins, tables, target, mask, irq)
    sites = direct_writes(mask, irq)
    assert len(sites) == 115 and digest(sites) == write_digest(board, row)
    priced = charged(row)
    result = compose(priced)
    for data, response in ((row, row['conditionalLeaseResponse']), (priced, result)):
        assert envelope(data['foregroundMask'], irq, gpio) == response['fromCompareEqualityCycles']
    return dict(result, gpio=gpio, eeprom=deepcopy(mask['eepromAdmission']), directWrites=digest(sites),
                inputDigest=linked_structure.listing_digest(board, row))


def accepted(board, row, irq, ceiling):
    """A missing new walk never inherits a historical response, even if faster."""
    local, nominal, total = LIMITS[board]
    mask = row['foregroundMask']
    gpio = row['leaseGpio']
    sites = direct_writes(mask, irq)
    ee = sorted(hex(p) for p, reg, _ in sites if reg == 'EECR')
    expected = dict(sites=ee, extraPerVisit=4, largestClosedLocalCycles=local,
                    maxInFlightInstructionCycles=6, continuousForegroundHeaterResponseCycles=local+6)
    if (len(ee) != 5 or mask.get('eepromAdmission') != expected or len(sites) != 115
            or digest(sites) != write_digest(board, row) or 'checkedLeaseResponse' not in row):
        return False
    priced = charged(row)
    response = compose(priced)
    return (row['checkedLeaseResponse'] == dict(response, gpio=gpio, eeprom=expected,
                directWrites=write_digest(board, row), inputDigest=linked_structure.listing_digest(board, row))
            and response['timerOwnershipReviewRequired'] is True and response['releaseProof'] is False
            and mask['maxInFlightInstructionCycles'] == 5
            and mask['continuousForegroundHeaterResponseCycles'] == local+5
            and mask['largestClosedLocalCycles'] == local ==
                max(r['localPlusClosedCalleeCycles'] for r in mask['rows'])
            and mask['cumulativeForeground']['maxForegroundClocksByOpenInstructionCount'][0] == local
            and linked_structure.startup(board, row) and linked_structure.terminal(board, mask, row)
            and linked_structure.inventory(board, irq)
            and all(not d['maskedDelayReturnChains'] for d in irq.values())
            and all(d['acyclicAdmissionMaskedBodyCycles'] == d['ownCpuBodyCycles']
                    for v, d in irq.items() if v != 17)
            and irq[17]['interruptOpenSites'] == 53
            and envelope(mask, irq, gpio) == row['conditionalLeaseResponse']['fromCompareEqualityCycles'] == nominal
            and envelope(priced['foregroundMask'], irq, gpio) == response['fromCompareEqualityCycles'] == total
            and nominal < total <= ceiling)


def self_test(row, check):
    key = 'physicalGpioCutAndComposedResponse'
    assert check(row)[key] is True
    index = int if 17 in row['interrupts'] else str

    def replace_pin(r):
        pins = r['leaseGpio']['cyclesFromFirstHandlerInstruction']
        pins['wrong'] = pins.pop('PB4')

    def wrong_mask(r):
        # Keep the peak body and hence the composed scalar unchanged.
        r['interrupts'][index(25)]['acyclicAdmissionMaskedBodyCycles'] += 1

    def wrong_eecr(r):
        m = r['foregroundMask']
        m['eepromAdmission']['sites'].pop()
        r['checkedLeaseResponse']['eeprom'] = m['eepromAdmission']

    cases = (
        lambda r: r.pop('checkedLeaseResponse'),
        lambda r: r.update(sourceOwnershipFingerprint=''),
        lambda r: r['hashes'].update({'build/Repetier.ino.elf':'0'*64}),
        lambda r: r['checkedLeaseResponse'].update(timerOwnershipReviewRequired=False),
        lambda r: r['checkedLeaseResponse'].update(fromCompareEqualityCycles=1),
        lambda r: r['conditionalLeaseResponse'].update(fromCompareEqualityCycles=1),
        lambda r: r['checkedLeaseResponse']['winner'].update(winningGuardEntryAndAllLow=1),
        lambda r: r['checkedLeaseResponse'].update(inputDigest=''),
        lambda r: r['foregroundMask'].pop('eepromAdmission'),
        lambda r: r['foregroundMask']['eepromAdmission'].update(extraPerVisit=0),
        lambda r: r['foregroundMask']['terminalHeaterOffContexts'].pop(),
        lambda r: r['interrupts'][index(17)].update(interruptOpenSites=52),
        lambda r: r['interrupts'][index(22)]['explicitSystemRegisterSites'].clear(),
        lambda r: r['leaseGpio']['priorityFallback']['21'].update(cyclesToFlagRead=1),
        replace_pin, wrong_mask, wrong_eecr,
    )
    for mutate in cases:
        damaged = deepcopy(row)
        mutate(damaged)
        assert check(damaged)[key] is False, ('accepted response mutation', mutate)
    return len(cases)
