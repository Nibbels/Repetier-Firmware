"""Inventory explicit MMIO accesses actually reached by the AVR CFG walkers.

Use data-space addresses for extended registers and +0x20 for direct I/O.
Exclude table bytes by construction: callers pass reached instructions,
not the full linear disassembly. Indirect MMIO requires separate ownership
review (valid stack/ABI/object premise).
"""
REGISTERS = {
    0x35:"TIFR0",0x38:"TIFR3",0x3a:"TIFR5",0x43:"GTCCR",
    0x44:"TCCR0A",0x45:"TCCR0B",0x46:"TCNT0",0x47:"OCR0A",0x48:"OCR0B",
    0x64:"PRR0",0x65:"PRR1",0x90:"TCCR3A",0x91:"TCCR3B",0x92:"TCCR3C",
    0x94:"TCNT3L",0x95:"TCNT3H",0x96:"ICR3L",0x97:"ICR3H",
    0x98:"OCR3AL",0x99:"OCR3AH",0x9a:"OCR3BL",0x9b:"OCR3BH",0x9c:"OCR3CL",0x9d:"OCR3CH",
    0x120:"TCCR5A",0x121:"TCCR5B",0x122:"TCCR5C",
    0x124:"TCNT5L",0x125:"TCNT5H",0x126:"ICR5L",0x127:"ICR5H",
    0x128:"OCR5AL",0x129:"OCR5AH",0x12a:"OCR5BL",0x12b:"OCR5BH",0x12c:"OCR5CL",0x12d:"OCR5CH",
}


def register_site(pc, opcode, operands):
    fields = operands.split(';')[0].strip().split(', ')
    if opcode in ('sei', 'cli', 'reti') or (opcode in ('bset', 'bclr') and fields == ['7']):
        return (hex(pc), 'SREG.I', opcode)
    if opcode not in ('lds', 'sts', 'in', 'out', 'sbi', 'cbi', 'sbis', 'sbic'):
        return None
    address = int(fields[1 if opcode in ('in', 'lds') else 0], 0)
    if opcode not in ('lds', 'sts'):
        address += 0x20
    if address == 0x5f:
        return (hex(pc), 'SREG', opcode)
    if 0x6e <= address <= 0x73:
        return (hex(pc), f'TIMSK{address - 0x6e}', opcode)
    if address in REGISTERS:
        return (hex(pc), REGISTERS[address], opcode)
    return None
