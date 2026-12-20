"""Independent #2943 instruction checks from the canonical ELF and application HEX.

Check from handler entry through PORT clears, duty zero and TIMSK3 off.
Assume zero r1 on the foreground ABI path, configured pads, normal
ATmega2560 semantics, valid stack and no aliases.
For priority fallback the enabled expiry is already visible at the read.
No claim about earlier admission, later writes, terminal-path dominance,
electrical response, host approval or the software release decision.
"""
from hashlib import sha256
import json
import re
from pathlib import Path
from struct import pack, unpack_from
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


def elf_symbols(elf):
    """Read ELF32 names, addresses, sizes, type/binding and section owners."""
    shoff, = unpack_from('<I', elf, 32)
    stride, count = unpack_from('<HH', elf, 46)
    assert stride == 40
    sections = [unpack_from('<10I', elf, shoff+stride*i) for i in range(count)]
    table, = [s for s in sections if s[1] == 2]  # SHT_SYMTAB
    assert table[9] == 16 and table[5] % 16 == 0
    strings = sections[table[6]]
    assert strings[1] == 3  # SHT_STRTAB
    names = elf[strings[4]:strings[4]+strings[5]]
    for at in range(table[4], table[4]+table[5], 16):
        ix, value, size, info, _, section = unpack_from('<IIIBBH', elf, at)
        symbol = names[ix:names.index(b'\0', ix)].decode()
        yield symbol, value, size, info, sections[section] if section < count else None


def cut_symbols(elf, fitted):
    """Bind the leaf and its volatile owners from the actual ELF32 symbol table."""
    expected = {'heaterLeaseFailed': 1, 'heaterGrantProgress': 1, 'requestedDuty': fitted+2}
    symbols = {}
    for symbol, value, size, info, owner in elf_symbols(elf):
        match = re.fullmatch(r'_ZN12_GLOBAL__N_1(\d+)([a-zA-Z]+)E(v?)(?:\.lto_priv\.\d+)?', symbol)
        if not match:
            continue
        length, key, args = match.groups()
        if key not in expected and key != 'failHeaterLease':
            continue
        assert int(length) == len(key) and key not in symbols and size > 0
        assert owner is not None
        assert owner[3] <= value < value+size <= owner[3]+owner[5]
        if key in expected:
            assert not args and info & 15 == 1 and owner[2] & 3 == 3
            value -= 0x800000
            assert size == expected[key] and 0x200 <= value <= 0x2200-size
        else:
            assert args == 'v' and info & 15 == 2 and owner[2] & 6 == 6
        symbols[key] = (value, size)
    assert symbols.keys() == set(expected) | {'failHeaterLease'}
    assert len({symbols[k][0]+i for k,n in expected.items() for i in range(n)}) == sum(expected.values())
    return symbols


def check(code, name, board, symbols):
    pins = PINS[name]
    fitted = len(pins)
    gpio = board['leaseGpio']
    terminal = board['foregroundMask']['terminalHeaterOffProof']
    mutations, results, masked = set(), {}, {}
    leaf, leaf_size = symbols['failHeaterLease']
    assert terminal['leaf'] == leaf
    duties = symbols['requestedDuty'][0]

    def jump(pc, op):
        first, low = unpack_from('<HH', code, pc)
        assert first in (op, op+1)   # 17-bit word address, JMP or CALL
        return 2 * ((first & 1)*65536 + low)

    def cut(pc, elapsed, inline):
        # The ISR prologue clears r1. The terminal C++ caller follows the ABI.
        origin = pc
        assert code[pc:pc+4] == bytes.fromhex('81e0 8093')
        assert code[pc+6:pc+8] == bytes.fromhex('1092')
        assert unpack_from('<H', code, pc+4)[0] == symbols['heaterLeaseFailed'][0]
        assert unpack_from('<H', code, pc+8)[0] == symbols['heaterGrantProgress'][0]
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
        # COMPA stores directly. The shared leaf loads the duty address
        # into Z, then stores r1 at offsets 0..fitted-1. Fans follow.
        if inline:
            for channel in range(fitted):
                assert code[pc:pc+4] == pack('<HH', 0x9210, duties+channel)
                pc += 4
        else:
            def ldi(reg, value):
                return 0xe000 | ((value & 0xf0)<<4) | ((reg-16)<<4) | (value & 15)
            assert code[pc:pc+4] == pack('<HH', ldi(30, duties), ldi(31, duties>>8))
            pc += 4
            elapsed += 2
            for channel in range(fitted):
                assert unpack_from('<H', code, pc)[0] == 0x8210+channel
                pc += 2
        elapsed += 2*fitted
        assert code[pc:pc+4] == bytes.fromhex('1092 7100')  # STS TIMSK3,r1
        pc += 4
        if not inline:
            assert origin == leaf and pc+2 == leaf+leaf_size
            assert code[pc:pc+2] == bytes.fromhex('0895')
            mutations.add(pc)
        mutations.update(range(origin, pc, 2))
        return lows, elapsed+2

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
        lows, masked[vec] = cut(pc, cycles, vec == 21)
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
    ports, masked['terminal'] = cut(leaf, 15, False)
    end = max(ports.values())
    assert end == terminal['entryToAllLowCycles']
    return results, end, masked, mutations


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
            symbols = cut_symbols(z.read(name + '/build/Repetier.ino.elf'), len(PINS[name]))
            result, end, masked, sites = check(code, name, board, symbols)
            for site in sorted(sites):
                mutant = code.copy()
                mutant[site:site+2] = b'\0\0'
                try:
                    check(mutant, name, board, symbols)
                except AssertionError:
                    continue
                raise AssertionError(('accepted mutation', name, hex(site)))
            # Wrong but in-range SRAM addresses passed the old range test.
            # Exchange the valid one-byte owners at each instruction sequence.
            origins = (symbols['failHeaterLease'][0],
                       int(board['leaseGpio']['priorityFallback']['21']['flagReadSite'], 16)+12)
            for origin in origins:
                mutant = code.copy()
                mutant[origin+4:origin+6], mutant[origin+8:origin+10] = (
                    code[origin+8:origin+10], code[origin+4:origin+6])
                try:
                    check(mutant, name, board, symbols)
                except AssertionError:
                    continue
                raise AssertionError(('accepted owner swap', name, hex(origin)))
            print('P0_MASK', name, masked, 'rejected swaps', len(origins))
            print('P0_CUT', name, result, 'terminal', end, 'rejected', len(sites), 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(Path(sys.argv[1]))
