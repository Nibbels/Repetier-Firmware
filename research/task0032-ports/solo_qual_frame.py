"""X44 #2997/#1433: validate foreground frame-register and zero-register contracts.

Python 3.11+ with assertions, both original ZIPs, in order.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_native_stack as fg
from solo_irq_preserve import PINS, image, word, signed


# Internal arithmetic callees, not public AVR-ABI interfaces.
LOOSE_Y = {0x3c3d6, 0x3c45a}
PRODUCT = 0x3bc44
SQRT = 0x3c0a6
BACK = 0x3c0e0
COUNTERS = (0x3c2a8, 0x3c4ec)
ARG_BYTES = {0x66da: 2, 0x13b0e: 2, 0x21fcc: 2, 0x317c8: 4, 0x34d80: 2}


def exceptional(code, edges, reverse):
    # DEC r1 immediately before BRNE. On the fallthrough r1 must be 0.
    for pc in COUNTERS:
        assert reverse[pc] == {pc-2} and word(code, pc-2) == 0x941a, 'counter'
        assert word(code, pc) & 0xfc07 == 0xf401, 'counter'
    # sqrt has a 24-bit sliding mask in r26:r1:r0. After its entry at
    # EOR r0,r0 with r1 zero, LDI r26,0x60 initializes it to 0x600000.
    # No path in the first loop changes any of these three bytes except
    # the uninterrupted LSR/ROR/ROR. The EORs leave carry unchanged.
    assert code[SQRT:BACK+2] == bytes.fromhex(
        '0024a0e640ea900180585695979528f4805c660f771f881f20f026173707'
        '480730f4621b730b840b202931294a2ba69517940794202531254a2758f7'), 'shift'
    span = set(range(SQRT, BACK+2, 2))
    for p in span-{SQRT}:
        assert reverse[p] and reverse[p] <= span
    assert edges[BACK] == {0x3c0b8, BACK+2}
    mask = 0x600000
    for i in range(1, 25):
        carry, mask = mask & 1, mask >> 1
        if carry:
            break
    assert carry and i == 22 and mask == 1


def written(x):
    """Registers among r1, r28, r29 possibly changed by an instruction.

    Return a bit mask 1/2/4. Call effects and SP are handled separately.
    """
    def reg(d):
        return 1 if d == 1 else 2 if d == 28 else 4 if d == 29 else 0
    d = (x >> 4) & 31
    op, group = x & 0xfe0f, x & 0xfc00
    if group == 0x9c00 or x >> 8 in (2, 3):  # MUL family
        return 1
    if x >> 8 == 1:  # MOVW
        lo = 2*(d & 15)
        return reg(lo) | reg(lo+1)
    if x >> 12 in (4, 5, 6, 7, 14):
        return reg(16+(d & 15))
    if x & 0xfe00 == 0x9600:
        return 6 if x & 48 == 32 else 0
    if group in (0x0800, 0x0c00, 0x1800, 0x1c00, 0x2000, 0x2400, 0x2800, 0x2c00):
        return reg(d)
    if x & 0xd000 == 0x8000:  # LDD or STD
        return 0 if x & 0x0200 else reg(d)
    if group == 0x9000:  # load/store, stack access, LPM
        assert x & 15 in (0, 1, 2, 4, 5, 6, 7, 9, 10, 12, 13, 14, 15)
        assert not (x & 0x0200 and x & 15 in (4, 5, 6, 7))
        if x & 15 in (9, 10):  # Y+ or -Y
            assert d not in (28, 29)
            return 6 | (0 if x & 0x0200 else reg(d))
        return 0 if x & 0x0200 else reg(d)
    if op in (0x9400, 0x9401, 0x9402, 0x9403, 0x9405, 0x9406, 0x9407, 0x940a):
        return reg(d)
    if x & 0xfe08 == 0xf800 or x & 0xf800 == 0xb000:  # BLD, IN
        return reg(d)
    assert (group in (0x0400, 0x1000, 0x1400, 0x9800) or x >> 12 in (3, 12, 13) or
            x & 0xf800 in (0xb800, 0xf000) or x & 0xfe08 == 0xfa00 or
            x & 0xfc08 == 0xfc00 or x & 0xfe0e in (0x940c, 0x940e) or
            x & 0xff0f == 0x9408 or x in (0, 0x9508, 0x9519, 0x95a8)), hex(x)
    return 0


def immediate(x):
    return (x & 15) | ((x >> 4) & 240)


def arguments(code, graph, offsets):
    """For every caller, bind each access above the saved PC to a PUSH."""
    _, edges, reverse, calls = graph
    assert {root: len(row) for root, row in offsets.items()} == ARG_BYTES
    sites, pushes = set(), set()
    for root, row in offsets.items():
        assert row == set(range(1, len(row)+1))
        for pc in reverse[root]:
            assert calls[pc] == root
            sites.add(pc)
            p, left = pc, len(row)
            while left:
                assert len(reverse[p]) == 1, 'arguments'
                q, = reverse[p]
                assert pc-64 <= q < p and q not in calls and p in edges[q], 'arguments'
                x = word(code, q)
                assert x not in (0xd000, 0xbfcd) and x & 0xfe0f != 0x900f, 'arguments'
                if x & 0xfe0f == 0x920f:
                    pushes.add(q)
                    left -= 1
                p = q
    assert (len(sites), len(pushes)) == (11, 28)


def audit(code, graph, *, subset=None, inspect=None):
    _, edges, reverse, calls = graph
    exceptional(code, edges, reverse)
    # Every callee is checked separately, including those reached by
    # recursion. These contracts therefore compose by induction over
    # finite returning call trees, regardless of the order of analysis.
    roots = {fg.MAIN, *calls.values()}
    assert LOOSE_Y | {PRODUCT} <= roots
    peaks, sites = {}, {}
    observations = {k: set() for k in ('ret', 'low', 'high', 'sp', 'sbc', 'mul', 'loose',
                                     'local', 'other', 'local_r', 'other_r', 'args',
                                     'calls', 'clear', 'save', 'entries')}
    offsets = {}
    states = 0
    for root in sorted(roots if subset is None else subset):
        # stack order follows PUSH. The three return bytes are excluded.
        # A PUSH r1 and RCALL .+0 reserve ordinary locals. Y saves are
        # usable only when the corresponding original byte is still live.
        work = [(root, b'', None, 6 | int(root != PRODUCT))]
        seen = set()
        peak = 3
        while work:
            state = work.pop()
            if state in seen:
                continue
            seen.add(state)
            pc, stack, y, known = state
            depth = 3 + len(stack)
            assert len(seen) < 200000 and depth <= 2048
            peak = max(peak, depth)
            x = word(code, pc)
            if pc == SQRT:
                assert known & 1 and root == 0x3c090
            if pc in calls or pc == fg.TAIL and root == fg.ROW:
                callee = calls.get(pc, fg.PARSE)
                site = root, pc, callee
                if not known & 1:
                    observations['mul'].add(pc)
                    assert callee == PRODUCT, 'entry'
                if pc == fg.TAIL:
                    assert not stack and known == 7
                    sites[site] = 0
                    continue
                observations['calls'].add(pc)
                sites[site] = max(sites.get(site, 0), depth)
                if callee in LOOSE_Y:
                    observations['loose'].add(pc)
                    y, known = None, 0
                known |= 1
            elif x == 0x9508:
                observations['ret'].add(pc)
                observations['entries'].add(root)
                assert not stack and known & 1, 'zero'
                assert root in LOOSE_Y or known == 7, 'restore'
            elif x == 0x9519:
                assert pc == fg.RESET and known & 1
                peak = max(peak, depth+3)
            elif x == 0xd000:
                stack += bytes(3)
            elif x & 0xfe0f == 0x920f:  # PUSH
                if x == 0x921f:
                    assert known & 1
                byte = 0 if x == 0x921f else 8
                if x in (0x93cf, 0x93df):
                    part = 2 if x == 0x93cf else 4
                    if known & part:
                        observations['save'].add(pc)
                        byte = part
                stack += bytes([byte])
            elif x & 0xfe0f == 0x900f:  # POP
                assert stack
                part = written(x)
                known &= ~part
                if part in (2, 4):
                    y = None
                    if stack[-1] == part:
                        observations['low' if part == 2 else 'high'].add(pc)
                        known |= part
                stack = stack[:-1]
            elif x == 0xbfcd:
                # The raw graph has verified the unique five-word
                # writeback including OUT SPH and the protected OUT SPL.
                assert y is not None and 3 <= y <= 2048, 'frame'
                observations['sp'].add(pc)
                stack = stack[:y-3].ljust(y-3, b'\0')
            else:
                change = written(x)
                if x & 0xd008 == 0x8008:  # LD(D)/ST(D) Y+q
                    ext = '' if x & 0x0200 else '_r'
                    if y is None:
                        observations['other'+ext].add(pc)
                    else:
                        q = (x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)
                        # AVR PUSH stores before decrementing SP.
                        index = y-q-3
                        if ext and index < -3:
                            offsets.setdefault(root, set()).add(-index-3)
                            observations['args'].add(pc)
                        else:
                            assert 0 <= index < len(stack) and stack[index] == 0, 'store'
                            observations['local'+ext].add(pc)
                if x & 0xfc0f in (0x9009, 0x900a):
                    assert y is None
                if x & 0xfe0f == 0x9200:
                    assert 32 <= word(code, pc+2) < 0x200+5594
                if x == 0xb7de and word(code, pc-2) == 0xb7cd and reverse[pc] == {pc-2}:
                    y = depth
                elif change & 6 and y is not None:
                    if x & 0xfe30 == 0x9620:
                        n = (x & 15) | ((x >> 2) & 48)
                        y += n if x & 0x100 else -n
                    elif x & 0xf0f0 == 0x50c0:
                        hi = word(code, pc+2)
                        if (hi != 0x09d1 and hi & 0xf0f0 != 0x40d0) or reverse[pc+2] != {pc}:
                            y = None
                    elif ((x == 0x09d1 or x & 0xf0f0 == 0x40d0) and
                          reverse[pc] == {pc-2} and word(code, pc-2) & 0xf0f0 == 0x50c0):
                        if x == 0x09d1:
                            assert known & 1, 'subtraction'
                            observations['sbc'].add(pc)
                        hi = 0 if x == 0x09d1 else immediate(x)
                        y += signed(immediate(word(code, pc-2))+256*hi, 16)
                    else:
                        y = None
                known &= ~change
                if x == 0x2411:  # EOR r1,r1
                    observations['clear'].add(pc)
                    known |= 1
            for t in edges[pc]:
                clear = t == pc+2 and (pc in COUNTERS or pc == BACK)
                work.append((t, stack, y, known | int(clear)))
        states += len(seen)
        peaks[root] = peak
    if subset is None:
        arguments(code, graph, offsets)
        assert not (observations['args'] & observations['local_r'])
        assert not (observations['other_r'] & (observations['args'] | observations['local_r']))
        assert roots-observations['entries'] == {fg.MAIN}
        assert observations['local'].isdisjoint(observations['other'])
        assert observations['mul'] == {0x3c378}
        assert observations['loose'] == {0x3c38e, 0x3c3a8, 0x3c41e, 0x3c42a, 0x3c44c}
        assert observations['calls'] == calls.keys()
    if inspect is not None:
        assert subset is None
        inspect({k:frozenset(v) for k,v in observations.items()})
    return (peaks, sites), {k: len(v) for k, v in observations.items()}, states


def controls(code):
    # Mutations after image binding, on the function containing the edit.
    # No comparison against the archived instruction bytes or cost tables.
    cases = (
        (0x66da,  0x6798,  0x8d68, 'store'),       # read return address
        (0x5804,  0x583e,  0x86f9, 'store'),       # Y+9 overwrites saved YH
        (0x6870,  0x6872,  0x2e16, 'subtraction'), # MOV r1,r22
        (0x6870,  0x6876,  0x0000, 'frame'),       # no high SP read
        (PRODUCT, 0x3bc5c, 0x0000, 'zero'),        # no CLR after MUL
        (0x3c090, 0x3c0d6, 0x9427, 'shift'),       # ROR r2 instead of r1
        (0x3c278, 0x3c2a8, 0xf369, 'counter'),     # BREQ instead of BRNE
        (0x3c338, 0x3c37a, 0xe1eb, 'entry'),       # other target with dirty r1
        (0x3c338, 0x3c3d0, 0x910f, 'restore'),     # POP r16 instead of YL
        (0x3c442, 0x3c450, 0x910f, 'restore'))     # POP r16 instead of YH
    for root, pc, x, why in cases:
        assert word(code, pc) != x
        changed = bytearray(code)
        changed[pc:pc+2] = x.to_bytes(2, 'little')
        graph = fg.graph(changed)
        try:
            audit(changed, graph, subset=[root])
        except AssertionError as error:
            assert error.args == (why, ), (hex(pc), error.args)
        else:
            raise AssertionError(('accepted mutation', hex(pc)))
    # Remove one of the two argument pushes. Verify the argument proof
    # itself fails even before applying the ordinary balanced-RET check.
    changed = bytearray(code)
    changed[0x20340:0x20342] = b'\0\0'
    graph = fg.graph(changed)
    try:
        arguments(changed, graph, {r: set(range(1, n+1)) for r, n in ARG_BYTES.items()})
    except AssertionError as error:
        assert error.args == ('arguments', )
    else:
        raise AssertionError('missing argument accepted')
    return len(cases)+1


def run(arduino, native):
    codes = [image(p, pin) for p, pin in zip((arduino, native), PINS, strict=True)]
    assert fg.flash.compare(*codes) == [421, 1, 108]
    results = []
    for path, code in zip((arduino, native), codes, strict=True):
        graph = fg.graph(code)
        assert len(graph[1]) == 89940
        result = audit(code, graph)
        costs, obs, count = result
        assert costs == fg.raw_frames(code, *graph) and tuple(map(len, costs)) == (647, 5415)
        assert fg.full_cost(*costs)[:2] == (1734, 8743)
        assert obs == dict(ret=712, low=401, high=344, sp=204, sbc=23, mul=1, loose=5,
                           local=3211, other=253, local_r=3548, other_r=281, args=14,
                           calls=4678, clear=179, save=652, entries=646)
        assert count == 105346
        print('FRAME', path.name, count, obs, flush=True)
        results.append(result)
    assert results[0] == results[1]
    tested = controls(codes[1])
    print('FRAME_BOTH', 1734, 'controls', tested, 'releaseProof=False')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
