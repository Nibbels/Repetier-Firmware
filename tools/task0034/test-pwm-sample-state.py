#!/usr/bin/env python3
"""Independent concrete-set oracle for conditional PWM bit facts and costs."""
import itertools
import json
from pathlib import Path
import runpy

import pwm_sample_state as sample


def rejects(function, *args):
    try:
        function(*args)
    except (AssertionError, KeyError, ValueError):
        return
    raise AssertionError("invalid premise or transition was accepted")


def main():
    # Enumerate sets of actual bit patterns, independently of the abstract
    # AND/OR and constraint implementation. All 3^4 partial facts occur.
    bits = (1, 8, 32, 64)
    patterns = {sum(bit for bit, enabled in zip(bits, choices) if enabled)
                for choices in itertools.product((False, True), repeat=4)}

    def concrete(value):
        if value is None:
            return set()
        known, ones = value >> 8, value & 255
        assert not known & ~0x69 and not ones & ~known
        return {p for p in patterns if p & known == ones}

    fact_checks = 0
    for choices in itertools.product((None, False, True), repeat=4):
        known = sum(bit for bit, value in zip(bits, choices) if value is not None)
        ones = sum(bit for bit, value in zip(bits, choices) if value is True)
        value = (known << 8) | ones
        source = concrete(value)
        assert source
        for immediate in range(256):
            assert concrete(sample.masked_and(value, immediate)) == {p & immediate for p in source}
            assert concrete(sample.masked_or(value, immediate)) == {(p | immediate) & 0x69 for p in source}
            fact_checks += 2
        for bit in bits:
            for required in (False, True):
                assert concrete(sample.constrain(value, bit, required)) == {
                    p for p in source if bool(p & bit) == required}
                fact_checks += 1
    assert fact_checks == 42120

    irq = runpy.run_path(str(Path(__file__).with_name("irq-mask-cfg.py")))
    cost, target = irq["cost"], irq["target"]
    cases = [
        ({0: (2, "brne", "0x08"), 2: (2, "nop", "")}, 2, 1),
        ({0: (2, "brne", "0x08"), 2: (2, "nop", "")}, 8, 2),
        # A DiGraph merges coincident taken/fallthrough edges. Charging
        # only fallthrough here would understate the possible execution.
        ({0: (2, "brne", "0x02"), 2: (2, "nop", "")}, 2, 2),
    ]
    for op in ("sbrc", "sbrs", "sbic", "sbis", "cpse"):
        for width in (2, 4):
            for skip in (False, True):
                instructions = {0: (2, op, "r24, 0"), 2: (width, "nop", "")}
                cases.append((instructions, 2 + width if skip else 2,
                              1 + width // 2 if skip else 1))
    for instructions, successor, expected in cases:
        assert sample.edge_cycles(instructions, cost, target, (0,), (successor,)) == expected
    assert len(cases) == 23
    rejects(sample.edge_cycles, cases[0][0], cost, target, (0,), (6,))

    # The proof prerequisite comes from the independent unrestricted graph.
    # A shorter already-refined graph must never certify its own premise.
    base = dict(constantTracking=True, timer3WrapTracking=False,
                pwmOwnedMemoryDiagnostic=False, interruptOpenSites=0,
                unresolvedMaskedCycles=0, acyclicMaskedBodyCycles=1799)
    assert sample.timer3_prerequisite(base)["unrestrictedBodyCycles"] == 1799
    invalid = [
        ("constantTracking", False), ("timer3WrapTracking", True),
        ("pwmOwnedMemoryDiagnostic", True), ("interruptOpenSites", 1),
        ("unresolvedMaskedCycles", 1),
    ]
    invalid += [("acyclicMaskedBodyCycles", value)
                for value in (None, 0, -1, 65536, 65537, True, 1799.0)]
    for key, value in invalid:
        rejects(sample.timer3_prerequisite, {**base, key: value})
    print(json.dumps(dict(partialBitFactChecks=fact_checks,
                          branchAndSkipCases=len(cases),
                          rejectedPrerequisiteMutations=len(invalid),
                          result="PASS", releaseProof=False)))


if __name__ == "__main__":
    main()
