"""Minimum X/Y rise spacing on a continued interior queued arm, AVR model.

Use the actual call/return graph of Timer1. A lower bound may leave out
entry, vector jump, inclusive TOP, waiting and nested ISR work. It may
never charge a branch taken on a path that falls through. No assumption
about the length of the *observed* fastest path enters the calculation.
"""

from heapq import heappop, heappush
from itertools import count

# Each list is in X, Y order. The interval replay asserts these exact
# numbers on every board before the profile calculation uses the minima.
PLAIN = (381, 386)
WITH_E = (469, 474)
POST = (27, 25)
EXTRA = min(x+y for x, y in zip(WITH_E, POST, strict=True))

# Costs of the ATmega2560 instruction model used in linked_motion.
ONE = set("adc add and andi asr bld bst cli com cp cpc cpi dec eor in inc ldi lsr "
          "mov movw neg nop or ori out ror sbc sbci sei sub subi swap".split())
TWO = set("adiw cbi ld ldd lds mul pop push rjmp sbi sbiw st std sts".split())


def clocks(ins, pc, dest):
    width, op, _ = ins[pc]
    fall = pc + width
    if op in ("cpse", "sbrc", "sbrs", "sbic", "sbis"):
        assert dest in (fall, fall + ins[fall][0])
        return 1 + (dest - fall)//2
    if op.startswith("br") and op != "break":
        return 1 if dest == fall else 2
    if op in ONE:
        return 1
    if op in TWO:
        return 2
    return {"jmp": 3, "lpm": 3, "rcall": 4, "call": 5, "ret": 5, "reti": 5}[op]


def distances(g, ins, starts, force, exclude=None):
    """Distances to instruction start. Keep call contexts and SREG states."""
    serial = count()
    todo = [(0, next(serial), state) for state in starts]
    seen = {}
    while todo:
        t, _, state = heappop(todo)
        pc = state[0]
        if state in seen or pc == exclude:
            continue
        seen[state] = t
        for to in g[state]:
            if pc in force and to[0] != force[pc]:
                continue
            if to not in seen:
                heappush(todo, (t + clocks(ins, pc, to[0]), next(serial), to))
    return seen


def code_identity(z, board):
    # The caller binds the ZIP, ELF and disassembly. Keep source preconditions
    # local to the spacing argument, in particular the queued anchor.
    base = board + "/build/sketch/"
    executor = z.read(base + "StepExecutor.cpp").decode()
    for expr in ("errors.advanceQueued(E_AXIS", "return delay+directAnchor;",
                 "move->primaryAxis==X_AXIS) primaryAnchor=TCNT1;",
                 "move->primaryAxis==Y_AXIS) primaryAnchor=TCNT1;"):
        assert expr in executor, expr
    assert "directAnchor=primaryAnchor?primaryAnchor:TCNT1;" in executor
    assert executor.count("return delay+directAnchor;") == 2
    queued = executor.split("const uint32_t delay=reuse ? stepIntervalTicks : armQueuedEnergy(*move);")[1]
    assert queued.split("return delay+directAnchor;", 1)[0].count("return") == 1
    assert "return delay+directAnchor;" in queued
    motion = z.read(base + "Motion.h").decode()
    for axis, bit in (("X", 4), ("Y", 5), ("Z", 6), ("E", 7)):
        assert f"inline bool is{axis}Move() {{\n        return (dir & {1 << bit});" in motion
    hal = z.read(base + "HAL.cpp").decode()
    for line in ("if (top < earliest) top = earliest;", "setTimer(uint16_t(delay), 32);",
                 "stepperWait = delay + 1U;", "CompareDeadline::remaining(delay, actual,"):
        assert line in hal, line
    deadline = z.read(base + "CompareDeadline.h").decode()
    assert "return nominalTop + 1UL;" in deadline
    assert "return nominalTop > programmedTop ? nominalTop - programmedTop : 0;" in deadline


def check(z, board, src, graph, root, ins, *, landmarks=None, triple=False):
    symbols = z.read(board + "/symbols.txt").decode().splitlines()

    def symbol(pattern):
        line, = [s for s in symbols if pattern in s]
        addr, size, *_ = line.split()
        return int(addr, 16), int(size, 16)

    begin, size = symbol("long StepExecutor::performMove<(unsigned char)1>")
    error, width = symbol(" StepExecutor::stepErrors")
    assert width == 32
    code_identity(z, board)
    assert root[0] == symbol(" __vector_17")[0]
    code = {p: (op, r.split(";")[0].strip()) for p, (_, op, r) in ins.items()
            if begin <= p < begin + size}

    def unique(op, arg):
        loc, = [p for p in code if code[p] == (op, arg)]
        return loc

    # dir is byte 3 of the live queue entry. Its Z and E bits stay fixed
    # across this adjacent, masked load and both tests. No branch from
    # elsewhere may enter the two tests with a different value in r18.
    ztest = unique("sbrs", "r18, 6")
    assert code[ztest-2] == ("ldd", "r18, Y+3")
    assert code[ztest-4][0] == "cli" and code[ztest+2][0] == "rjmp"
    etest = src["target"](ins[ztest+2][2])
    assert code[etest] == ("sbrs", "r18, 7")
    assert code[etest+2][0] == "rjmp"
    # Other incoming edges come from the Z-only retry test. Exclude
    # them only after establishing reachability with Z clear.
    planar = distances(graph, ins, [root], {ztest: ztest+2})
    for pc, prev in ((ztest, ztest-2), (ztest+2, ztest), (etest, ztest+2)):
        pp = {u[0] for v in graph if v[0] == pc for u in graph.pred[v] if u in planar}
        assert pp == {prev}, (hex(pc), hex(prev), list(map(hex, pp)))

    # An E chord has this exact phase store even in a non-booking slot.
    # Prove reachability with and without it instead of pricing the
    # shortest depositing path by hand.
    stores = [p for p, (op, a) in code.items()
              if op == "sts" and int(a.split(",")[0], 0) == error-0x800000+28]
    store, = stores
    for i in range(4):
        op, a = code[store+4*i]
        assert op == "sts" and int(a.split(",")[0], 0) == error-0x800000+28+i
    limits = {ztest: ztest+2, etest: etest+4}
    rises = [unique("sbi", f"0x11, {bit}") for bit in (0, 6)]
    for pc, to in limits.items():
        assert to in {v[0] for u in graph if u[0] == pc for v in graph[u]}
    for missing in (ztest-2, etest, store):
        assert not any(n[0] in rises for n in distances(graph, ins, [root], limits, missing))

    def prefix(force, skip=None):
        d = distances(graph, ins, [root], force, skip)
        return [min(t for v, t in d.items() if v[0] == rise) + 2 for rise in rises]

    # Without the direction premise there really is a shorter path that
    # omits the E phase. No E-specific credit on a travel move.
    ordinary, depositing = prefix({}), prefix(limits)
    assert prefix({}, store) == ordinary
    assert all(x < y for x, y in zip(ordinary, depositing, strict=True))
    post = []
    for pc in rises:
        nodes = [u for u in graph if u[0] == pc]
        assert nodes and all(u[-1] for u in nodes)
        d = distances(graph, ins, nodes, {})
        # Include every reachable low-byte read, even the fallback.
        after = min(t for v, t in d.items() if ins[v[0]][1] == "lds"
                    and ins[v[0]][2].split(";")[0].strip().endswith(", 0x0084"))
        post.append(after - 2)  # previous SBI completion to LDS start
    # Every linked prefix of the three-opening Solo program executes
    # the extra two NOPs. Preserve the older conservative 496 for callers.
    delta = 2 if triple else 0
    assert tuple(ordinary) == tuple(n + delta for n in PLAIN)
    assert tuple(depositing) == tuple(n + delta for n in WITH_E)
    assert tuple(post) == POST
    assert EXTRA == 496
    if landmarks is not None:
        landmarks.update(direction=limits, rise=rises[0])
    return ordinary, depositing, post
