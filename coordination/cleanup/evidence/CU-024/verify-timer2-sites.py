#!/usr/bin/env python3
"""Read-only explicit Timer2 MMIO inventory of qualified Main #2253.

Enumerate raw AVR words, not just symbolic register names. Cross-check the
actual ELF and disassembly, identify operands/program data, and retain all
remaining possible sites. This does not resolve indirect MMIO aliases or
qualify any changed startup sequence.
"""
import collections
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zipfile

SHA = 'b199119c46a7ec06bc40cbaf84f8a002373b5b29'
ZIP_SHA256 = '454057cddb46a035aa9c70cb0aeb5665eb418a8b387e0e2522802f1a810f0bf6'
BOARDS = ('RF1000', 'RF2000', 'RF2000v2', 'RF2000-X44')
REGS = {0x37: 'TIFR2', 0x70: 'TIMSK2', 0xb0: 'TCCR2A', 0xb1: 'TCCR2B',
        0xb2: 'TCNT2', 0xb3: 'OCR2A', 0xb4: 'OCR2B', 0xb6: 'ASSR',
        0x43: 'GTCCR', 0x61: 'CLKPR', 0x64: 'PRR0', 0x65: 'PRR1'}
EXPECTED = [('sts', 'TIMSK2', 0), ('sts', 'TCCR2B', 0),
            ('sts', 'TCCR2A', 0), ('sts', 'TCNT2', 0), ('out', 'TIFR2', 7),
            ('sts', 'TCCR2A', 1), ('sts', 'TCCR2B', 4)]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def elf_text(data):
    h = struct.unpack_from('<16sHHIIIIIHHHHHH', data)
    assert h[0][:6] == b'\x7fELF\x01\x01' and h[2] == 83 and h[11] == 40
    sections = [struct.unpack_from('<10I', data, h[6]+i*h[11]) for i in range(h[12])]
    names = sections[h[13]]
    strings = data[names[4]:names[4]+names[5]]
    section, = [s for s in sections if strings[s[0]:].split(b'\0', 1)[0] == b'.text']
    assert section[3] == 0
    return data[section[4]:section[4]+section[5]]


def direct_access(flash, pc):
    w = int.from_bytes(flash[pc:pc+2], 'little')
    if w & 0xfe0f in (0x9000, 0x9200) and pc+4 <= len(flash):
        return ('sts' if w & 0x200 else 'lds', int.from_bytes(flash[pc+2:pc+4], 'little'))
    if w & 0xf000 == 0xb000:
        return ('out' if w & 0x800 else 'in', 0x20+((w >> 5) & 0x30)+(w & 15))
    if w & 0xfc00 == 0x9800:
        return (('cbi', 'sbic', 'sbi', 'sbis')[(w >> 8) & 3], 0x20+((w >> 3) & 31))
    return None


def inventory(z, board, stats, wire):
    elf = z.read(board+'/build/Repetier.ino.elf')
    assert digest(elf) == stats['elf_sha256'] == wire['elfSha256']
    flash = elf_text(elf)
    sym = {}
    for line in z.read(board+'/symbols.txt').decode().splitlines():
        m = re.fullmatch(r'([0-9a-f]+) (?:([0-9a-f]+) )?[a-zA-Z] (.+)', line)
        if m:
            sym[m[3]] = (int(m[1], 16), int(m[2] or '0', 16))
    assert all(sym['__vector_'+str(n)][0] == sym['__bad_interrupt'][0] for n in (13, 14, 15))
    data_lo, data_hi = sym['__trampolines_end'][0], sym['__ctors_end'][0]
    main, main_size = sym['main']
    uart, = [int(x['site'], 16) for x in wire['writers'] if x['kind'] == 'coldInitialization']
    assert data_hi < main < uart < main+main_size <= len(flash)
    ins = {}
    for line in z.read(board+'/disassembly.txt').decode().splitlines():
        m = re.fullmatch(r'\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)', line)
        if m:
            pc = int(m[1], 16)
            raw = bytes.fromhex(m[2])
            # Skip display records for non-.text sections and debug data.
            if pc < len(flash):
                assert pc not in ins
                assert flash[pc:pc+len(raw)] == raw, (board, hex(pc))
                ins[pc] = (raw, m[3], m[4].split(';')[0].strip())
    classes = collections.Counter()
    sites = []
    for pc in range(0, len(flash)-1, 2):
        access = direct_access(flash, pc)
        if not access or access[1] not in REGS:
            continue
        op, address = access
        if data_lo <= pc < data_hi:
            classes['progmem_ctor'] += 1
        elif pc in ins and ins[pc][1] == op:
            assert main <= pc < uart
            classes['actual'] += 1
            sites.append((pc, op, address))
        else:
            raw, owner_op, _ = ins[pc-2]
            assert len(raw) == 4 and owner_op in ('call', 'jmp', 'lds', 'sts')
            classes['second_word'] += 1
    # The qualified cold-prefix proof authenticates entry and complete
    # ordered register writes. Independently evaluate the actual straight
    # line from its CLI to UART disable, checking each observed value.
    cli, = [p for p in range(main, sites[0][0], 2) if p in ins and ins[p][1] == 'cli']
    registers = {'r1': 0}
    actual, addresses = [], []
    pc = cli+2
    while pc <= uart:
        raw, op, args = ins[pc]
        if op == 'ldi':
            reg, value = args.split(', ')
            registers[reg] = int(value, 0)
        else:
            assert op in ('out', 'sts'), (board, hex(pc), op)
            address, reg = args.split(', ')
            address = int(address, 0)+(0x20 if op == 'out' else 0)
            assert direct_access(flash, pc) == (op, address)
            if address in REGS:
                actual.append((op, REGS[address], registers[reg]))
                addresses.append(pc)
        pc += len(raw)
    assert addresses == [p for p, _, _ in sites]
    assert actual == EXPECTED, (board, actual)
    return {'elfSha256': digest(elf), 'textBytes': len(flash), 'classes': dict(classes),
            'timer2Sites': [{'pc': hex(p), 'op': op, 'reg': reg, 'value': value}
                            for p, (op, reg, value) in zip(addresses, actual)],
            'timer2Vectors': [hex(sym['__vector_'+str(n)][0]) for n in (13, 14, 15)],
            'scope': 'explicit access inventory, valid linked instruction boundaries; no indirect alias or hardware proof'}


def main():
    path = Path(sys.argv[1])
    assert digest(path.read_bytes()) == ZIP_SHA256
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        summary = json.loads(z.read('summary.json'))
        wire = json.loads(z.read('task0032/uart-wire-bound.json'))
        assert summary['sha'] == wire['testedMerge'] == SHA and not summary['failures']
        reports = {b: inventory(z, b, summary['targets'][b], wire['boards'][b]) for b in BOARDS}
    print(json.dumps({'testedMerge': SHA, 'archiveSha256': ZIP_SHA256,
                      'boards': reports, 'releaseProof': False}, indent=2))


if __name__ == '__main__':
    main()
