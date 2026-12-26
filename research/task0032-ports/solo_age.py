"""RF2000-X44 #2992. Exact Z-clock block, conditional idle RX chain and
two signed, linked corrections at each expensive age. Arduino ZIP only.
The background event order and costs are premises, not measurements.
"""
import copy
from functools import cache
from hashlib import file_digest
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import zipfile

from cold_boot import linked as avr
from rx_chain import consecutive, READ, BYTE, ENTRY
from startup_serial import candidate_image
from timer3_pending import ARCHIVE, edges
from timer3_z_age import correction, NAME, LIMIT as M


def longest(code, start, stop, select):
    """Acyclic regions only. Enumerate both outcomes unless pinned by a premise."""
    @cache
    def step(pc):
        if pc == stop:
            return 0
        size, op, args, _ = code[pc]
        extra = 0
        if op == 'ret':
            return 5
        if op == 'call':
            target = int(args[0], 0)
            assert target in (0x38dfa, 0x1bdb6, 0x3244e, 0x1fdfa)
            extra = step(target)
        if op in ('sei', 'nop', 'com', 'neg', 'dec', 'mul', 'bst', 'bld'):
            assert size == 2
            choices = [(pc + size, 1 + int(op == 'mul'))]
        else:
            choices = edges(code, pc)
        return extra + max(t + step(dst) for dst, t in choices
                           if dst == select.get(pc, dst))
    return step(start)


def clock(image):
    assert image.addr(NAME) == 0x208 and image.sizes[NAME] == 5
    start, stop = 0x29120, 0x29134
    skip, add = {0x2912e: 0x29130}, {0x2912e: 0x291a6}
    sat = add | {0x291c0: 0x291c2}
    inc = add | {0x291c0: 0x291c4}
    regular = inc | {0x291da: 0x291e4}
    cap = inc | {0x291da: 0x291dc}
    costs = [longest(image.code, start, stop, path)
             for path in (skip, sat, regular, cap, {})]
    assert costs == [10, 25, 49, 52, 52]
    # The pinned 32-bit add and ADIW+ADC compare signed against 0x1000000.
    # No signed wrap. Check interval endpoints, adjacency and cardinality.
    total = strict = 0
    for p in range(1, 65537):
        last = M - p
        assert -(1 << 31) < -65535 + p <= last + p == M
        assert last + 1 + p == M + 1 <= M + p < (1 << 31)
        lengths = (M + 65536, 1, last + 65536, M - 1 - last)
        assert lengths[-1] == p - 1 and sum(lengths) == 2 * (M + 65536)
        total += sum(lengths)
        strict += lengths[-1]
    assert strict == 65535 * 65536 // 2

    class Fragment(dict):
        def __getitem__(self, pc):
            if pc == stop:
                raise StopIteration
            return super().__getitem__(pc)

    original = image.code
    image.code = Fragment(original)
    checks = 0
    try:
        for p in (1, 2, 255, 256, 3001, 65535, 65536):
            for a in sorted({-65535, -p, -1, 0, 1, 0xefffff, M-p-1, M-p, M-p+1, M-1, M}):
                if a < -65535:
                    continue
                for flag in (0, 1):
                    cpu = avr.CPU(image)
                    cpu.put(0x88, p-1, 2)
                    cpu.symput(NAME, a, 4)
                    cpu.symput(NAME, flag, 1, 4)
                    try:
                        cpu.run(start, limit=64)
                    except StopIteration:
                        assert cpu.pc == stop and cpu.popreturn() == 0x3fffe
                    else:
                        raise AssertionError("missed accounting block")
                    case = 0 if flag else 1 if a == M else 2 if a+p <= M else 3
                    assert cpu.cy == costs[case] and cpu.symget(NAME, 1, 4) == 0
                    assert cpu.symget(NAME, 4, signed=True) == (a if flag else min(M, a+p))
                    checks += 1
    finally:
        image.code = original
    print("Z_CLOCK_CYCLES", costs[:4], "PARTITION", total, "STRICT", strict, "AVR_CHECKS", checks)


# Normal, inactive Timer1 with zero remaining, active Z driver and no
# new OCF1A before the temporary TOP or during the correction.
IDLE = {
    0x29104: 0x2910a, 0x29112: 0x29120, 0x2913a: 0x2913c,
    0x29218: 0x29282, 0x29298: 0x2929a, 0x292c2: 0x292c4,
    0x29382: 0x293ac, 0x293b0: 0x293b4, 0x293b4: 0x293b8,
    0x293be: 0x293c0, 0x296e8: 0x2970c, 0x1bddc: 0x1bde0,
    0x1be48: 0x1be4c, 0x1bf42: 0x1bf44, 0x1bf72: 0x1bf7a,
}
SLOTS = (0x292a6, 0x29710, 0x29712, 0x2971c, 0x2971e, 0x29720, 0x29722, 0x29724)


def chains(code):
    assert ENTRY == 10 and BYTE == 640
    assert 8 + longest(code, 0x33fcc, 0x33fec, {}) == READ == 33
    assert code[0x33fe8][1:3] == ('lds', ('r18', '0x00C6'))
    enabled = IDLE | {0x292ac: 0x292b0, 0x292b0: 0x292b2}
    modes = [IDLE | {0x292ac: 0x292ae}, enabled, enabled | {0x1be08: 0x1be0a}]
    gates = [[ENTRY + longest(code, 0x290bc, pc, mode) for pc in SLOTS] for mode in modes]
    assert gates == [[170, 231, 232, 623, 624, 625, 626, 627],
                     [170, 233, 234, 625, 626, 627, 628, 629],
                     [170, 233, 234, 321, 322, 323, 324, 325]]
    # Healthy COMPA, nonzero interval. No pending E and no cooldown,
    # or positive cooldown (any debt), through the RETI at 0x28518.
    healthy = {0x283fe: 0x2841a, 0x2842e: 0x28432, 0x28436: 0x2843a,
               0x2843e: 0x28442, 0x28448: 0x2844a}
    prices = [ENTRY + 5 + longest(code, 0x283ce, 0x28518, healthy | mode)
              for mode in ({0x28460: 0x28462, 0x28524: 0x28526}, {0x28460: 0x28464})]
    assert prices == [147, 161]
    print("Z_GATES", gates, "E_IDLE_OR_COOLDOWN", prices)
    # First two gates taken by B and O, then one optional A after n reads.
    for mode, n, a, expected in ((0, 5, 0, 560), (1, 1, 147, 558), (1, 1, 161, 558),
                                 (1, 1, 262, 458), (1, 2, 262, 558), (2, 1, 262, 558)):
        g = gates[mode]

        def check(b, occupied=False):
            work = [367 + 87 + b + g[2+i+int(i >= n)] + a*(i >= n) for i in range(5)]
            if occupied:
                # The second completion, within B at these boundary values.
                rest = 367 + g[0] + b - BYTE
                assert 0 < rest < b
                work = [rest + 87 + g[2+i+int(i >= n)] - g[0] + a*(i >= n)
                        for i in range(5)]
            return consecutive(work, 86, occupied=occupied)

        limit = max(b for b in range(640) if check(b))
        assert limit == expected and check(limit + 1, True) is None
        tail = check(limit)
        assert [(t-BYTE, end-BYTE) for t, end in tail] == check(limit, True)
        print("Z_CHAIN", mode, "A_AFTER", n, "A", a, "B_MAX", limit, "READ_RETI", tail)


def pulses(image):
    seen = set()

    class Trace(avr.CPU):
        def irqchange(self, old):
            super().irqchange(old)
            if not old and self.flag(7):
                self.gates[self.pc] = self.cy

        def run(self, *args):
            age = self.symget(NAME, 4, signed=True)
            dt = 0 if age == M else 24 if age + 3001 <= M else 27
            if age in (M-3002, M-1):
                for target in (0, 2):
                    # Independent register fixtures. TCNT1 at Z includes the
                    # prescribed delay; no competing ISR runs in this model.
                    m = copy.copy(self)
                    m.mem, m.r, m.edges, m.calls, m.gates = self.mem[:], self.r[:], [], [], {}
                    m.delay = 367 + 560 + 87 + 86
                    m.symput("Printer::zMotion", target, 4, 12)
                    avr.CPU.run(m, *args)
                    t = dt + (478 if target == 0 else 471)
                    assert m.edges == [('Z', 1, t), ('Z', 0, t+84)]
                    assert m.symget(NAME, 4, signed=True) == -(t+26+m.delay)
                    assert m.gates[0x2970e]+2 == 203+dt and m.gates[0x2971a]+1 == t+111
                    print("Z_RESTEP", age, "SIGN", target-1, "RISE", t, "POST_SLOT", t+111)
                    seen.add((dt, target))
            self.gates = {}
            result = super().run(*args)
            assert self.gates[0x292a4]+1 == 141+dt and self.gates[0x2970e]+2 == 203+dt
            return result

    correction(SimpleNamespace(CPU=Trace), image)
    assert seen == {(dt, target) for dt in (24, 27) for target in (0, 2)}


def main(path):
    with path.open('rb') as f:
        assert file_digest(f, 'sha256').hexdigest() == ARCHIVE
    with zipfile.ZipFile(path) as z:
        q = json.loads(z.read('task0032/irq-cpu.json'))['boards']['RF2000-X44']
        assert {i: q[str(i)]['ownCpuBodyCycles'] for i in (21, 22, 23, 25)} == {
            21: 252, 22: 1557, 23: 77, 25: 76}
    image = candidate_image(path)
    clock(image)
    chains(image.code)
    pulses(image)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 2:
        raise SystemExit("python3 solo_age.py ci-2992.zip (assertions required)")
    main(Path(sys.argv[1]))
