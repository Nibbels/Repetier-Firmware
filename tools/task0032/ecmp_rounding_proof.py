"""Identity and finite abstraction checks for the reviewed ECMP arithmetic proof.

The full-input register/induction argument is in Task0032-ecmp-rounding.md.
These gates bind that argument to the exact linked instructions; finite
helper executions remain in ecmp_float_linked.py. Geometry ownership and
E arrival/service/lag are independent obligations. No firmware is modified.
"""
from fractions import Fraction
from functools import lru_cache
import hashlib
import re

BLOCKS = {
    "uint64_conversion": ("__floatundisf", "__fp_negdi"),
    "int32_conversions": ("__floatunsisf", "__fp_cmp"),
    "division": ("__divsf3", "__fixsfsi"),
    "multiplication": ("__mulsf3", "__ctype_isfalse"),
    "rounding": ("__fp_round", "__fp_split3"),
    "operand_split": ("__fp_split3", "eeprom_read_byte"),
    # Unlike the multi-entry assembler blocks above, lround is one
    # reviewed 102-byte function. The next linked function need not be sin.
    "lround": ("lround", 0x66),
}
REVIEWED_SHA256 = {
    "uint64_conversion": "a46540e02d3242c2bcd0625be91d2a5181420546f835226821d6455da0108dd0",
    "int32_conversions": "cae6d8f35d99e2f677e1cd21f8ec0ac94bb8ef42feb9ef8547806dd72bf13245",
    "division": "a582bde4b5860ba82afb4ce0d8b667b8fd9845496aed5b08a2059d193b783648",
    "multiplication": "cacaf8c66ccdcf0f329334e36a1045d2fe74f778d527011dd95b53a582c2ca99",
    "rounding": "ac8d12b3bdb7357fa454a7ffcd2e30612ef09e80ad694842eb6b69df4bcff55a",
    "operand_split": "1754d653fca5d043d16f4e42c239b732b3c43cbb4336e9d1d0db4ac6ab3565ba",
    "lround": "84e40a31f262bd570c5112752eedf3b8804ba9ecfab9806008e894f0f8f9e789",
}
REVIEWED_ENTRIES = {
    "__floatsisf": ("__floatunsisf", 0x04),
    "__divsf3x": ("__divsf3", 0x28),
    "__mulsf3x": ("__mulsf3", 0x26),
    "__fp_splitA": ("__fp_split3", 0x10),
    "__fp_zero": ("__fp_split3", 0x44),
    "__fp_szero": ("__fp_split3", 0x46),
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def decision(guard, sticky, parity):
    return guard > 128 or (guard == 128 and (sticky or parity))


@lru_cache(maxsize=1)
def exhaustive_rounding_abstractions():
    # Byte normalization leaves at most seven further left shifts.  Every
    # possible lower 24-bit integer tail is equivalent to its top t bits and
    # whether its remaining 24-t bits are zero.  The 24-t field is >=17 bits,
    # so both the zero and nonzero representatives always exist.
    cases = 0
    for t in range(8):
        for guard in range(256):
            for high in range(1 << t):
                for nonzero_low in (0, 1):
                    lower = (high << (24 - t)) + nonzero_low
                    compressed = 255 if lower else 0
                    exact_guard = ((guard << t) & 255) | high
                    compressed_guard = ((guard << t) & 255) | (compressed >> (8 - t))
                    compressed_sticky = bool((compressed << t) & 128)
                    for parity in (0, 1):
                        assert decision(exact_guard, bool(nonzero_low), parity) == decision(
                            compressed_guard, compressed_sticky, parity)
                        cases += 1
    # The bit generator stores complement quotient bits after a one-bit
    # sentinel.  These are all possible bit strings, not selected examples.
    for byte in range(256):
        accumulator = 1
        for bit_index in range(7, -1, -1):
            carry = 1 - ((byte >> bit_index) & 1)
            extended = 2 * accumulator + carry
            assert (extended > 255) == (bit_index == 0)
            accumulator = extended & 255
        assert (accumulator ^ 255) == byte
    return {"completeUint64GuardStickyEquivalenceClasses": cases,
            "completeDivisionByteEncodings": 256}


def reviewed_block(img, disassembly, name, first, after):
    begin = img.symbols[first]
    if isinstance(after, int):
        # A standalone reviewed helper must retain its exact symbol size
        # as well as every instruction and normalized destination below.
        assert img.sizes[first] == after, (img.board, name, "reviewed helper size changed")
        end = begin + after
    else:
        end = img.symbols[after]
    raw_instructions = {}
    for line in disassembly.splitlines():
        match = re.match(r"^\s*([0-9a-f]+):\s+((?:[0-9a-f]{2}\s+)+)", line)
        if match:
            pc = int(match[1], 16)
            if begin <= pc < end:
                raw_instructions[pc] = bytes.fromhex(match[2])
    records = []
    pc = begin
    while pc < end:
        size, op, args, _ = img.code[pc]
        raw = raw_instructions[pc]
        assert len(raw) == size
        assert bytes(img.flash[pc:pc + size]) == raw, (img.board, name, pc)
        normalized_args = list(args)
        if op in ("call", "jmp"):
            target = int(args[0], 0)
            assert target in img.labels, (img.board, name, target)
            assert img.symbols[img.labels[target]] == target, (img.board, name, 'target label differs from symbol')
            normalized_args[0] = "@" + img.labels[target]
        records.append(f"{pc-begin:03x} {size} {op} {','.join(normalized_args)}")
        pc += size
    assert pc == end
    canonical = ("\n".join(records) + "\n").encode()
    assert sha256(canonical) == REVIEWED_SHA256[name], (img.board, name, "reviewed helper changed")
    return {"start": hex(begin), "bytes": end - begin,
            "instructions": len(records),
            "normalizedSha256": sha256(canonical),
            "rawSha256": sha256(bytes(img.flash[begin:end]))}, canonical



def review_ecmp_rounding(img, disassembly):
    bound = Fraction((1 << 24) + 1) ** 2 / (40 * ((1 << 24) - 1))
    gap = Fraction(838861, 2) - bound
    assert gap > 0
    # Symbol-normalized absolute destinations must retain their reviewed
    # internal entry positions, not merely their textual names.
    for name, (base, offset) in REVIEWED_ENTRIES.items():
        assert img.symbols[name] == img.symbols[base] + offset, (img.board, name, 'entry moved')
    blocks = {name: reviewed_block(img, disassembly, name, first, after)[0]
              for name, (first, after) in BLOCKS.items()}
    return dict(helperBlocks=blocks,reviewedEntryOffsets=REVIEWED_ENTRIES,
        finiteAbstractions=exhaustive_rounding_abstractions(),
        maxExactDenominator=20 * 65535 * ((1 << 32) - 1),
        maxExactNumerator=65535 * ((1 << 32) - 1),
        upperQ23=str(bound), distanceBelowHalfInteger=str(gap),
        maximumAutomaticFadePublication=419430,
        proofDocument='coordination/tasks/Task0032-ecmp-rounding.md',
        releaseProof=False,
        scope='Reviewed full-input positive-normal helper proof; automatic-fade bound depends on separately reviewed valid geometry/owner premises, not arbitrary ratio inputs or E service/lag')
