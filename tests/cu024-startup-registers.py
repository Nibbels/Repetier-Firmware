#!/usr/bin/env python3
"""CU-024: source-sequence model of a test-private stopped Timer2 candidate.

No firmware edit. Not a silicon emulator, linked-image or electrical proof.
The established task0039-startup.py replay remains independent and unchanged.
"""
from pathlib import Path
import hashlib
import re

ROOT = Path(__file__).resolve().parents[1]
FW = ROOT / "Repetier"


def statements(source):
    body = source.split("void initializeAvrPeripherals() {", 1)[1].split("\n}", 1)[0]
    body = re.sub(r"//[^\n]*|/\*[\s\S]*?\*/", "", body)
    bits = {"ADEN": 7, "ADIF": 4, "ADPS2": 2, "ADPS1": 1, "ADPS0": 0, "TOIE0": 0}
    for i in range(6):
        bits.update({f"TOV{i}": 0, f"OCF{i}A": 1, f"OCF{i}B": 2,
                     f"OCF{i}C": 3, f"ICF{i}": 5, f"WGM{i}0": 0})
        bits.update({f"CS{i}{j}": j for j in range(3)})
    ops = []
    for statement in body.split(";"):
        statement = statement.strip()
        if not statement:
            continue
        if statement == "cli()":
            ops.append(("CLI", 0))
            continue
        match = re.fullmatch(r"([A-Z][A-Z0-9]*)\s*=\s*(.+)", statement)
        assert match, statement
        reg, expression = match.groups()
        value = 0
        for term in expression.split("|"):
            term = term.strip()
            if term.isdecimal():
                value |= int(term)
            else:
                match = re.fullmatch(r"_BV\((\w+)\)", term)
                assert match and match[1] in bits, term
                value |= 1 << bits[match[1]]
        ops.append((reg, value))
    return ops


# Independent register domain. These are the modeled implemented flag bits,
# not the reserved bits of a synthetic byte. Timer2 assumes reset-domain
# synchronous operation (ASSR.AS2=0, no pending async update, normal power).
REGS = {"ADCSRA", "UCSR0B", "OCR0B"}
W1C = {"ADCSRA": 0x10}
for i in range(6):
    REGS.update(f"{name}{i}" for name in ("TIMSK", "TIFR", "TCNT"))
    REGS.update(f"TCCR{i}{letter}" for letter in ("AB" if i in (0, 2) else "ABC"))
    W1C[f"TIFR{i}"] = 0x07 if i in (0, 2) else 0x2F
T2 = {"TIMSK2", "TIFR2", "TCNT2", "TCCR2A", "TCCR2B"}
START = [("TCCR2A", 1), ("TCCR2B", 4)]


def execute(ops, seed, inherited_irq):
    state = {}
    for n, reg in enumerate(sorted(REGS)):
        width = 16 if re.fullmatch(r"TCNT[1345]", reg) else 8
        state[reg] = (seed * (1 if n % 2 else 257) + n * 17) & ((1 << width) - 1) if seed else 0
        if reg.startswith("TIFR"):
            state[reg] &= W1C[reg]
    irq = inherited_irq
    writes = []
    assert ops[0] == ("CLI", 0)
    for reg, value in ops:
        if reg == "CLI":
            irq = False
            continue
        assert not irq and reg in REGS, (reg, irq)
        writes.append((reg, value))
        if reg.startswith("TIFR"):
            assert value == W1C[reg], (reg, value)
            state[reg] &= ~value
        elif reg == "ADCSRA":
            state[reg] = (value & ~W1C[reg]) | (state[reg] & W1C[reg] & ~value)
        else:
            state[reg] = value
    assert not irq
    for i in range(1, 6):
        assert state[f"TIMSK{i}"] == state[f"TCNT{i}"] == state[f"TIFR{i}"] == 0
        assert state[f"TCCR{i}A"] & (0xF0 if i == 2 else 0xFC) == 0  # every OC disconnected
    assert (state["TIMSK0"], state["TCCR0A"], state["TCCR0B"],
            state["TCNT0"], state["OCR0B"], state["TIFR0"]) == (1, 0, 3, 0, 64, 0)
    assert state["ADCSRA"] == 0x87 and state["UCSR0B"] == 0
    assert [w for w in writes if w[0] in T2][:5] == [
        ("TIMSK2", 0), ("TCCR2B", 0), ("TCCR2A", 0), ("TCNT2", 0), ("TIFR2", 7)]
    return state, writes


def timer2_after_ticks(state, ticks, compare_a, compare_b):
    # Idealized phase-correct, TOP=255, initial phase upward at zero.
    # Counts are timer ticks, not measured wall-clock or linked CPU cycles.
    assert state["TIMSK2"] == 0 and state["TCCR2A"] & 0xF0 == 0
    if state["TCCR2B"] == 0:
        return state["TCNT2"], 0, False, False
    assert (state["TCCR2A"], state["TCCR2B"]) == (1, 4)
    flags = 0
    phase = 0
    for tick in range(1, ticks + 1):
        phase = tick % 510
        counter = min(phase, 510 - phase)
        if counter == 0:
            flags |= 1
        if counter == compare_a:
            flags |= 2
        if counter == compare_b:
            flags |= 4
    # Masked flags and disconnected compare outputs have no IRQ/pin effect.
    return min(phase, 510 - phase), flags, bool(flags & state["TIMSK2"]), False


def main():
    source = (FW / "FirmwareMain.cpp").read_bytes()
    ops = statements(source.decode())
    legacy = all(w in ops for w in START)
    if legacy:
        assert all(ops.count(w) == 1 for w in START)
        stopped = [w for w in ops if w not in START]
    else:
        assert all(w not in ops for w in START), "partial retirement"
        stopped = ops
    # Candidate is test-private. No firmware file is written.
    cases = 0
    tick_cases = 0
    for seed in range(256):
        for irq in (False, True):
            old, old_writes = execute(ops, seed, irq)
            new, new_writes = execute(stopped, seed, irq)
            assert {k: v for k, v in old.items() if k not in T2} == {k: v for k, v in new.items() if k not in T2}
            assert [w for w in old_writes if w not in START] == new_writes
            assert all(new[k] == 0 for k in T2)
            cases += 1
            for ticks in (0, 1, 255, 510, 1021):
                before = timer2_after_ticks(old, ticks, seed, 255 - seed)
                after = timer2_after_ticks(new, ticks, seed, 255 - seed)
                assert before[2:] == after[2:] == (False, False)
                assert after[:2] == (0, 0)
                if legacy and ticks >= 510:
                    assert before[1] & 1  # distinguish actual changed state, not blanket equivalence
                tick_cases += 1
    print(f"CU-024: {cases} paired startup register cases and {tick_cases} paired ideal Timer2 tick cases PASS; legacy={legacy}")
    print("FirmwareMain SHA256", hashlib.sha256(source).hexdigest())
    print("Only Timer2 clock/mode starts are removed in the scratch sequence; counter/flags may differ, no IRQ/OC admitted.")
    print("No linked timing, asynchronous clock, arbitrary inherited MMIO, physical heater or reset qualification.")


if __name__ == "__main__":
    main()
