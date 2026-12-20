"""Independent #2943 instruction checks from the canonical ELF and application HEX.

From handler entry to the last fitted heater PORT clear. Assumes the
configured pads, normal ATmega2560 semantics, valid stack and no aliases.
For priority fallback the enabled expiry is already visible at the read.
No claim about earlier admission, later writes, terminal-path dominance,
electrical response, host approval or the software release decision.
"""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

ARCHIVE = 'e19fcbb3ca9a244423fba8005ae640c6f735ca6f5fab251f85fe06eef7e9f870'
PINS = {'RF1000': ('PB4', 'PH5'), 'RF2000-X44': ('PB4', 'PE2'),
        'RF2000': ('PB4', 'PH6', 'PE2'), 'RF2000v2': ('PB4', 'PH6', 'PE2')}
OPEN = {'exactReviewedSourceElfMmio', 'crtAndSwitchTargets', 'terminalOffDominance',
        'progressCheckToPublication', 'physicalGpioCutAndComposedResponse',
        'conservativeStackAndSram', 'separateThroughputEvidence'}


def flash(z, name, board):
    elf, ihex = [z.read(name + '/build/Repetier.ino.' + ext) for ext in ('elf', 'hex')]
    for ext, raw in (('elf', elf), ('hex', ihex)):
        assert sha256(raw).hexdigest() == board['hashes']['build/Repetier.ino.' + ext]
    assert elf[:6] == b'\x7fELF\x01\x01' and unpack_from('<H', elf, 18)[0] == 83
    start, = unpack_from('<I', elf, 28)
    stride, n = unpack_from('<HH', elf, 42)
    assert stride == 32
    image = bytearray()
    for i in range(n):
        kind, offset, _, base, size = unpack_from('<5I', elf, start+i*stride)
        if kind == 1 and size:
            assert base == len(image) and offset+size <= len(elf)
            image.extend(elf[offset:offset+size])
    actual, segment = bytearray(), 0
    lines = ihex.decode('ascii').splitlines()
    assert lines[-1] == ':00000001FF'
    for line in lines[:-1]:
        raw = bytes.fromhex(line[1:])
        assert line[0] == ':' and sum(raw) % 256 == 0 and raw[0]+5 == len(raw)
        addr, tag, data = int.from_bytes(raw[1:3], 'big'), raw[3], raw[4:-1]
        if tag == 2:
            assert not addr and len(data) == 2
            segment = int.from_bytes(data, 'big') << 4
        else:
            assert tag == 0 and len(actual) == segment + addr
            actual.extend(data)
    assert actual == image
    return image


def check(code, name, board):
    pins = PINS[name]
    fitted = len(pins)
    gpio = board['leaseGpio']
    terminal = board['foregroundMask']['terminalHeaterOffProof']
    mutations, results = set(), {}

    def jump(pc, op):
        first, low = unpack_from('<HH', code, pc)
        assert first in (op, op+1)   # 17-bit word address, JMP or CALL
        return 2 * ((first & 1)*65536 + low)

    def cut(pc, elapsed, inline):
        # LDI r24,1 / STS flag,r24 / STS progress,r1. Both stores
        # address ordinary SRAM and cannot alias a port or interrupt mask.
        assert code[pc:pc+4] == bytes.fromhex('81e0 8093')
        assert code[pc+6:pc+8] == bytes.fromhex('1092')
        for where in (pc+4, pc+8):
            assert 0x200 <= unpack_from('<H', code, where)[0] < 0x2200
        elapsed += 5
        pc += 10
        lows = {}
        for pin in pins:
            if pin in ('PB4', 'PE2'):
                pattern = '2c98' if pin == 'PB4' else '7298'  # CBI
                elapsed += 2
            else:
                mask = '8f7d' if pin == 'PH5' else '8f7b'  # ANDI r24
                # PORTH 0x0102 via absolute or Z-addressed read-modify-write.
                pattern = ('8091 0201 '+mask+' 8093 0201' if inline else
                           'e2e0 f1e0 8081 '+mask+' 8083')
                elapsed += 5 if inline else 7
            expected = bytes.fromhex(pattern)
            assert code[pc:pc+len(expected)] == expected
            pc += len(expected)
            mutations.add(pc-2)
            lows[pin] = elapsed
        return lows

    # Decode the actual vector table without symbol or disassembly addresses.
    for vec in (17, 21, 22, *range(32, 32+fitted)):
        mutations.add(4*vec)
        pc = jump(4*vec, 0x940c)
        assert code[pc:pc+14] == bytes.fromhex('1f92 0f92 0fb6 0f92 1124 0bb6 0f92')
        pc += 14
        cycles = 11  # four pushes, two IN, CLR
        while unpack_from('<H', code, pc)[0] & 0xfe0f == 0x920f:
            pc += 2
            cycles += 2
        if vec == 22:
            assert code[pc:pc+4] == bytes.fromhex('cdb7 deb7')  # SP reads
            pc += 4
            cycles += 2
        if vec < 32:
            # TIFR3 & TIMSK3 & fitted compare mask is nonzero.
            audit = gpio['priorityFallback'][str(vec)]
            assert cycles+1 == audit['cyclesToFlagRead'] and pc == int(audit['flagReadSite'], 16)
            assert code[pc:pc+8] == bytes.fromhex('88b3 9091 7100 8923')
            assert code[pc+8:pc+10] == bytes.fromhex('8e70' if fitted == 3 else '8670')
            assert unpack_from('<H', code, pc+10)[0] & 0xfc07 == 0xf001  # BREQ falls through
            mutations.update((pc+8, pc+10))
            cycles += 6
            pc += 12
            stored = audit['cyclesFromFirstHandlerInstruction']
        else:
            stored = gpio['cyclesFromFirstHandlerInstruction']
        if vec != 21:
            pc = jump(pc, 0x940e)
            assert pc == terminal['leaf']
            cycles += 5
        lows = cut(pc, cycles, vec == 21)
        assert lows == stored
        results[vec] = max(lows.values())

    # Terminal branch only, from the SREG save. Count the BRCS at
    # its taken cost for comparison with the conservative archive row.
    call = terminal['cutCall']
    assert code[call-18:call-12] == bytes.fromhex('9fb7 f894 8091')
    assert code[call-10:call-2] == bytes.fromhex('8150 8630 80f0 1092')
    assert 0x200 <= unpack_from('<H', code, call-2)[0] < 0x2200
    assert jump(call, 0x940e) == terminal['leaf']
    mutations.add(call)
    end = max(cut(terminal['leaf'], 15, False).values())
    assert end == terminal['entryToAllLowCycles']
    return results, end, mutations


def main(path):
    assert sha256(path.read_bytes()).hexdigest() == ARCHIVE
    with ZipFile(path) as z:
        a = json.loads(z.read('a73-linked.json'))
        assert a['merge'] == '32aaa27be99367a2d2836580fc2b2e042d80c9e8'
        gate = a['p0SoftwareGate']
        assert gate['releaseProof'] is gate['physicalAcceptance'] is False
        assert set(PINS) == set(a['boards']) == set(gate['boardChecks'])
        for label, checks in [('shared', gate['sharedChecks']), *gate['boardChecks'].items()]:
            missing = {key for key, value in checks.items() if value is False}
            assert all(type(v) is bool for v in checks.values())
            assert missing == ({'reviewedHostInventory'} if label == 'shared' else OPEN)
            print('P0_STATUS', label, len(checks)-len(missing), 'positive, open', sorted(missing))
        for name, board in a['boards'].items():
            code = flash(z, name, board)
            result, end, sites = check(code, name, board)
            for site in sorted(sites):
                mutant = code.copy()
                mutant[site:site+2] = b'\0\0'
                try:
                    check(mutant, name, board)
                except AssertionError:
                    continue
                raise AssertionError(('accepted mutation', name, hex(site)))
            print('P0_CUT', name, result, 'terminal', end, 'rejected', len(sites), 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(Path(sys.argv[1]))
