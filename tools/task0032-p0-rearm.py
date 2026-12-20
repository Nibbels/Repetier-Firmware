"""#2943: two local barriers against rearming a heater after a lease fault.

Assume persistent heaterLeaseFailed, ordinary AVR ABI (including r1=0),
valid stack, no aliases and normal function entries and returns. Model
other calls as returning with no hidden rearm. IRQ entry clears I. This
does not cover other writers, interrupted RMWs elsewhere, reset or timing.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
from struct import pack, unpack_from
import sys
from zipfile import ZipFile

cut = runpy.run_path(str(Path(__file__).with_name('task0032-p0-cut.py')))


def owners(elf, fitted):
    result = cut['cut_symbols'](elf, fitted)
    ns = '_ZN12_GLOBAL__N_1'
    extra = {
        ns+'16heaterLeaseReadyE': ('ready', 1),
        ns+'14watchdogActiveE': ('active', 1),
        '_ZZ11__vector_22E11pwm_pos_set': ('frame', fitted+1),
        ns+'17checkHeaterLeasesEv': ('check', None),
        ns+'20watchdogProgressLiveEv': ('progress', None),
        '_ZN3HAL13setHeaterDutyEhhPNS_12HeaterSampleE': ('grant', None),
        '__vector_22': ('pwm', None),
        '_ZL18revokeHeaterLockedh': ('revoke', None),
        ns+'12pingWatchdogEv': ('ping', None),
        ns+'19heaterClockSnapshotERj': ('snapshot', None),
        '_ZN9PrintLine22hasStoppableDirectMoveEv': ('hasMove', None),
        '_ZN9PrintLine14stopDirectMoveEv': ('stopMove', None),
        'millis': ('millis', None),
    }
    for symbol, value, size, info, owner in cut['elf_symbols'](elf):
        name = re.sub(r'\.lto_priv\.\d+$', '', symbol)
        if name not in extra:
            continue
        key, expected = extra[name]
        assert owner is not None
        assert key not in result and owner[3] <= value < value+size <= owner[3]+owner[5]
        if expected is None:
            assert info & 15 == 2 and owner[2] & 6 == 6 and not (value | size) & 1
        else:
            assert info & 15 == 1 and owner[2] & 3 == 3 and size == expected
            value -= 0x800000
            assert 0x200 <= value <= 0x2200-size
        result[key] = (value, size)
    assert all(key in result for key, _ in extra.values())
    return result


def signed(x, bits):
    sign = 1 << (bits-1)
    return (x & (sign-1)) - (x & sign)


def word(code, pc):
    return unpack_from('<H', code, pc)[0]


def far(code, pc, opcode):
    w = word(code, pc)
    assert w in (opcode, opcode+1)
    return 2*((w & 1)*65536 + word(code, pc+2))


def graph(code, bounds, exit_op):
    """AVR local edges. Keep both outcomes of every branch and skip."""
    start, size = bounds
    after, edges, calls = {}, {}, {}
    pc = start
    while pc < start+size:
        w = word(code, pc)
        wide = w & 0xfe0c == 0x940c or w & 0xfc0f == 0x9000  # JMP/CALL, LDS/STS
        after[pc] = pc + (4 if wide else 2)
        pc = after[pc]
    assert pc == start+size
    for pc, nxt in after.items():
        w = word(code, pc)
        edges[pc] = {nxt}
        if w == exit_op:
            edges[pc] = set()
        elif w & 0xf000 == 0xc000:  # RJMP
            edges[pc] = {nxt + 2*signed(w, 12)}
        elif w & 0xf800 == 0xf000:
            edges[pc].add(nxt + 2*signed(w >> 3, 7))
        elif w & 0xfc00 == 0x1000 or w & 0xfd00 == 0x9900 or w & 0xfc08 == 0xfc00:
            assert nxt in after
            edges[pc].add(after[nxt])
        elif w & 0xfe0e == 0x940e:
            calls[pc] = far(code, pc, 0x940e)
        else:
            # No RCALL, absolute JMP, indirect transfers, other returns or SEI.
            assert w & 0xf000 != 0xd000 and w & 0xfe0e != 0x940c
            assert w not in (0x9409, 0x9419, 0x9509, 0x9519, 0x9508, 0x9518, 0x9478)
        assert edges[pc] <= after.keys(), hex(pc)
    return edges, calls


def reachable(edges, start):
    todo, seen = [start], set()
    while todo:
        pc = todo.pop()
        if pc not in seen:
            seen.add(pc)
            todo.extend(edges[pc] - seen)
    return seen


def direct_writes(code, edges, blocked, at, pins):
    """Direct MMIO in the two caller bodies, excluding modeled callees.

    Reject writes via PIN (toggle) or DDR too. Indirect ST remains
    conditional on the no-alias assumption.
    """
    fixed = {0x71, at['heaterLeaseFailed'], at['heaterGrantProgress'],
             *range(at['requestedDuty'], at['requestedDuty']+len(pins))}
    for pc in blocked:
        w = word(code, pc)
        if w & 0xfe0f == 0x9200:  # STS
            address = word(code, pc+2)
        elif w & 0xf800 == 0xb800:  # OUT
            address = 0x20 + ((w >> 5) & 0x30) + (w & 15)
        elif w & 0xfd00 == 0x9800:  # CBI / SBI
            address = 0x20 + ((w >> 3) & 31)
            if w in (0x982c, 0x9872):  # PB4 / PE2 clear
                continue
        else:
            continue
        assert address not in fixed | {0x23, 0x24, 0x25, 0x2c, 0x2d, 0x2e, 0x100, 0x101}, hex(pc)
        if address == 0x102:  # only the actual contiguous PORTH clear
            assert 'PH5' in pins or 'PH6' in pins
            mask = 0x7d8f if 'PH5' in pins else 0x7b8f
            assert code[pc-6:pc+4] == pack('<5H', 0x9180, 0x102, mask, 0x9380, 0x102)
            for dest, prev in ((pc, pc-2), (pc-2, pc-6)):
                assert {x for x in blocked if dest in edges[x]} == {prev}


def check(code, name, board, symbols):
    pins = cut['PINS'][name]
    at = {key: pair[0] for key, pair in symbols.items()}
    row = board['progressGrantDiagnostic']
    leaf, test = at['failHeaterLease'], at['check']
    cut['check'](code, name, board, symbols)
    mutations = {}

    def expect(pc, *words):
        assert code[pc:pc+2*len(words)] == pack('<'+'H'*len(words), *words), hex(pc)

    # ready == 0 returns r24 unchanged at RET. Otherwise failed != 0
    # does not skip RJMP, which must set r24 to zero before returning.
    ret = test + symbols['check'][1] - 2
    expect(test, 0x9180, at['ready'], 0x2388, 0xf001 | ((ret-test-8)//2 << 3),
           0x9190, at['heaterLeaseFailed'], 0x1191, 0xc000 | ((ret-2-test-16)//2))
    assert 0 < ret-test-8 < 128 and far(code, ret-6, 0x940e) == leaf
    expect(ret-2, 0xe080, 0x9508)
    mutations['wrong latch'] = test+10, at['ready']
    mutations['skip zero'] = test+14, word(code, test+14)+1

    # Foreground. The exact watchdog helper touches r18,r19,r24,r25 and
    # SREG only, preserving r13 (false) and r10 (saved SREG) on both exits.
    live, size = symbols['progress']
    assert code[live:live+size] == bytes.fromhex(
        '80912801 90912901 20912401 30912501 0597 821b 930b 803d 9043 '
        '30f4 8ab3 8695 8170 91e0 8927 0895 80e0 0895')
    p = int(row['progressCallSite'], 16)
    commit = int(row['grantCommitSite'], 16)
    expect(p-18, 0xb6af, 0x94f8)  # IN r10,SREG / CLI
    assert far(code, p-14, 0x940e) == test and far(code, p, 0x940e) == live
    expect(p-10, 0x2ed8, 0x9180, at['active'], 0x2388, 0xf021)
    expect(p+4, 0x1181, 0xc004)
    assert far(code, p+8, 0x940e) == leaf
    # Inactive or dead watchdog calls failHeaterLease then restores SREG.
    # A live watchdog goes to TST r13 / BREQ to that same restore.
    expect(p+12, 0xbeaf)
    expect(p+16, 0x20dd, 0xf3e1)
    expect(commit-14, 0x9380, at['heaterGrantProgress'], 0x01d6, 0x92bc,
           0x9180, 0x71, 0x2b08, 0x9300, 0x71)
    entry = at['grant']
    edges, calls = graph(code, symbols['grant'], 0x9508)
    normal = reachable(edges, entry)
    assert {p-18, p+18, commit-14, commit-8, commit} <= normal
    # External edges to fail closed or restore are safe. No external
    # edge may enter the middle of the verdict calculation.
    assert not any(p-18 < dest < p+20 for pc in normal if not p-18 <= pc < p+20
                   for dest in edges[pc] if dest not in (p+8, p+12))
    assert p+12 in edges[p+18]
    edges[p+18] = {p+12}
    blocked = reachable(edges, entry)
    assert {p-18, p, p+8, p+12, p+18} <= blocked
    assert max(blocked) == p+18 and any(not edges[x] for x in blocked)
    assert {calls[x] for x in blocked & calls.keys()} == {test, live, leaf, at['revoke']}
    direct_writes(code, edges, blocked, at, pins)
    mutations['no cli'] = p-16, 0
    mutations['overwrite saved verdict'] = live+30, 0x2ed8
    mutations['ignore saved verdict'] = p+18, 0

    # COMPB. The nonzero result path consists of a full per-pin duty
    # test and a rising edge. Bind every recorded HIGH to this exact block.
    pwm = at['pwm']
    assert far(code, 4*22, 0x940c) == pwm
    edges, calls = graph(code, symbols['pwm'], 0x9518)
    guard, = [pc for pc, dest in calls.items() if dest == test]
    expect(guard+4, 0x2388)
    branch = guard+6
    if name == 'RF1000':
        assert word(code, branch) & 0xfc07 == 0xf001  # BREQ
        zero = branch+2 + 2*signed(word(code, branch) >> 3, 7)
        first = branch+2
    else:
        expect(branch, 0xf409)  # BRNE skips RJMP
        assert word(code, branch+2) & 0xf000 == 0xc000
        zero = branch+4 + 2*signed(word(code, branch+2), 12)
        first = branch+4
    highs, frame, pc = [], at['frame'], first
    for i, pin in enumerate(pins):
        expect(zero+4*i, 0x9210, frame+i)
        expect(pc, 0x9180, at['requestedDuty']+i, 0x7f8e, 0x9380, frame+i)
        pc += 10
        if pin in ('PB4', 'PE2'):
            expect(pc, 0x1181, 0x9a2c if pin == 'PB4' else 0x9a72)
            highs.append(pc+2)
            pc += 4
        else:
            expect(pc, 0x2388, 0xf029, 0x9180, 0x102, 0x6280 if pin == 'PH5' else 0x6480,
                   0x9380, 0x102)
            highs.append(pc+10)
            pc += 14
    assert highs == [int(x, 16) for x in row['pwmHighSites']]
    resume = zero + 4*len(pins)
    assert word(code, resume) & 0xf000 == 0xc000 and edges[resume] == {pc}
    normal = reachable(edges, pwm)
    assert {guard, zero, *highs} <= normal
    assert set(calls.values()) == {test, live, leaf, at['ping'], at['snapshot'],
                                    at['millis'], at['hasMove'], at['stopMove']}
    # Collapse only the exact CALL, TST and zero-result branch above.
    # Other transfers into their interior or the entire rising block fail.
    edges[guard] = {zero}
    inhibited = reachable(edges, pwm)
    assert {guard, zero, resume, pc} <= inhibited and any(not edges[x] for x in inhibited)
    assert not any(guard < x < pc for x in inhibited)
    direct_writes(code, edges, inhibited, at, pins)
    # Inject a bypass immediately after the priority fallback returns.
    after_cut = int(board['leaseGpio']['priorityFallback']['22']['flagReadSite'], 16)+16
    assert calls[after_cut-4] == leaf and after_cut in inhibited
    mutations['invert PWM branch'] = branch, word(code, branch) ^ 0x400
    mutations['stale frame'] = zero+2, frame+1
    # A conditional branch keeps the original path reachable as well.
    skip = (highs[1]-after_cut-2)//2
    assert 0 < skip < 64
    mutations['branch to second HIGH'] = after_cut, 0xf401 | (skip << 3)
    mutations['additional HIGH'] = after_cut, 0x9a2c
    return highs, commit, mutations


def main(path):
    assert sha256(path.read_bytes()).hexdigest() == cut['ARCHIVE']
    with ZipFile(path) as z:
        data = json.loads(z.read('a73-linked.json'))
        assert data['boards'].keys() == cut['PINS'].keys()
        for name, board in data['boards'].items():
            code = cut['flash'](z, name, board)
            symbols = owners(z.read(name+'/build/Repetier.ino.elf'), len(cut['PINS'][name]))
            highs, commit, mutations = check(code, name, board, symbols)
            for label, (pc, replacement) in mutations.items():
                mutant = code.copy()
                assert word(code, pc) != replacement
                mutant[pc:pc+2] = pack('<H', replacement)
                try:
                    check(mutant, name, board, symbols)
                except AssertionError:
                    continue
                raise AssertionError((name, label, hex(pc)))
            print('P0_REARM', name, 'excluded HIGH', list(map(hex, highs)),
                  'excluded grant', hex(commit), 'rejected', len(mutations), 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(Path(sys.argv[1]))
