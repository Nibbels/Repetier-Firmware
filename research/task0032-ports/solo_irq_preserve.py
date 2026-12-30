"""X44 #2997 and #1433, independent IRQ stack and register preservation.

Run with both ZIPs in that order. Decode the application HEX directly.
No listing, symbols, compiler or emitted call graph as instruction input.
"""
from hashlib import sha256
import json
from pathlib import Path
from struct import unpack_from
import sys
from zipfile import ZipFile

BOARD = "RF2000-X44"
REV = "22defc3618ba3445c4eafe324529fe8e9aa73f17"
PINS = (
    ("47ad5c08122c866c3744d55097444b50421ae90fbbb17a026231f45fafe94aa6",
     "f23bc4cd807bdd71ec176ef26a41aae71dc4a449c4dba89d358bc26c28a57f7b",
     "20daeb0b74b0e431ee7d3003e095a37a9f29a55b68ad650d572967f8d2d4d16d"),
    ("623b472ddb69950ab0dc4dacf5f2fcca96f46da36d6cdf79649624a791e03429",
     "e92a1943f40416699358f819264af72de366fdced5800ddf429075b2f6119ea0",
     "1f3b835b15290be18ddb04e9163bf8bb9f54fb282b7752df3dd169fcee4a194b"))
VECTORS = {17: 0xe5ba, 21: 0xd8cc, 22: 0xde92, 23: 0xa69e,
           25: 0x29f64, 26: 0x29ef0, 32: 0xdb6a, 33: 0xdb6a}


def image(path, pins):
    assert sha256(path.read_bytes()).hexdigest() == pins[0]
    with ZipFile(path) as z:
        assert len(z.namelist()) == len(set(z.namelist())) and z.testzip() is None
        meta = json.loads(z.read("summary.json"))
        assert meta["sha"] == REV and not meta["failures"]
        elf, ihex = (z.read(BOARD+"/build/Repetier.ino."+ext) for ext in ("elf", "hex"))
    assert [sha256(x).hexdigest() for x in (elf, ihex)] == list(pins[1:])
    assert elf[:6] == b"\x7fELF\1\1" and unpack_from("<H", elf, 18)[0] == 83
    pos, = unpack_from("<I", elf, 28)
    stride, count = unpack_from("<HH", elf, 42)
    assert (stride, count) == (32, 3)
    segments = [unpack_from("<8I", elf, pos+i*stride) for i in range(count)]
    assert segments == [(1, 148, 0, 0, 247316, 247316, 5, 2),
                        (1, 247464, 0x800200, 247316, 680, 680, 6, 1),
                        (1, 248144, 0x8004a8, 0x8004a8, 0, 4914, 6, 1)]
    data, base = bytearray(), 0
    lines = ihex.splitlines()
    assert lines[-1] == b":00000001FF"
    for line in lines[:-1]:
        assert line[:1] == b":"
        record = bytes.fromhex(line[1:].decode())
        assert len(record) == record[0]+5 and sum(record) % 256 == 0
        addr = int.from_bytes(record[1:3], "big")
        if record[3] == 2:
            assert not addr and record[0] == 2
            base = int.from_bytes(record[4:6], "big") << 4
        else:
            assert record[3] == 0 and base+addr == len(data)
            data.extend(record[4:-1])
    assert len(data) == 247996 and elf[148:248144] == data
    return bytes(data[:247316])


def word(code, pc):
    assert 0 <= pc < len(code) and pc % 2 == 0
    return code[pc]+256*code[pc+1]


def width(x):
    return 4 if x & 0xfe0e in (0x940c, 0x940e) or x & 0xfe0f in (0x9000, 0x9200) else 2


def direct(code, pc):
    x = word(code, pc)
    assert x & 0xfe0e in (0x940c, 0x940e)
    return 2*(word(code, pc+2) | ((x & 1) << 16) | ((x & 0x1f0) << 13))


def signed(n, bits):
    return ((n+(1 << (bits-1))) % (1 << bits)) - (1 << (bits-1))


# Each symbol denotes the original byte on interrupt entry. An unknown
# value can never discharge a required restore. SREG excludes hardware I.
FLAGS, RAMP, MASKED, UNKNOWN = 32, 33, 34, 255
ORIGINAL = bytes(range(34))
LOCAL, POINTER = 35, 36
FRAME_STORES = {0xde62, 0xde64, 0xde80, 0xde82, 0x2aaf8, 0x2aafa, 0x2aafc, 0x2aafe}


def frame_store(x, registers, calls):
    # The symbolic pointer is SP at a known depth below interrupt entry,
    # possibly advanced by ADIW. Convert the displacement back to a
    # position among the saved bytes, excluding all return addresses.
    assert x & 0xd208 == 0x8208
    offset = (x & 7) | ((x >> 7) & 24) | ((x >> 8) & 32)
    y = registers[28]
    assert POINTER <= y < UNKNOWN and (y-POINTER) % 2 == 0 and registers[29] == y+1
    pos = 34 + (y-POINTER)//2 - offset - 3
    assert pos >= 34
    for _, height in calls:
        if pos < height:
            break
        assert pos >= height+3
        pos -= 3
    # A store to a local leaves its value unknown for any future POP.
    assert pos < len(registers) and registers[pos] == LOCAL



def audit(code, vector, *, edges=None):
    root = direct(code, 4*vector)
    assert root == VECTORS[vector]
    states, todo, sites, exits = {}, [], set(), set()
    peak = 0
    indirect = set()

    current = None

    def add(pc, calls, state):
        key = pc, calls
        if edges is not None:
            edges.setdefault(key, set())
            if current is not None:
                edges[current].add(key)
        prior = states.get(key)
        if prior is not None:
            if prior == state:
                return
            assert len(prior) == len(state)
            state = bytes(x if x == y else UNKNOWN for x, y in zip(prior, state))
            if prior == state:
                return
        states[key] = state
        todo.append(key)

    # Calls save height and PC separately. PUSH/POP cannot consume a
    # return address. RCALL .+0 reserves three ordinary scratch bytes.
    add(root, (), ORIGINAL)
    while todo:
        current = todo.pop()
        pc, calls = current
        state = bytearray(states[pc, calls])
        depth = 3*(1+len(calls))+len(state)-34
        peak = max(peak, depth)
        assert depth < 512 and len(states) < 100000
        sites.add(pc)
        x = word(code, pc)
        op, group = x & 0xfe0f, x & 0xfc00
        d, src = (x >> 4) & 31, (x & 15) | ((x >> 5) & 16)
        nxt = pc+width(x)
        if x == 0x9518:  # RETI
            assert not calls and state == ORIGINAL, (vector, hex(pc), list(state))
            exits.add(pc)
            continue
        if x == 0x9508:  # RET
            assert calls and len(state) == calls[-1][1]
            nxt, calls = calls[-1][0], calls[:-1]
        elif x & 0xfe0e in (0x940c, 0x940e) or x >> 12 in (12, 13):
            dest = direct(code, pc) if nxt-pc == 4 else nxt+2*signed(x & 4095, 12)
            if x == 0xd000:
                assert pc == 0x2aaf0
                state.extend([LOCAL]*3)
            elif x & 0xfe0e == 0x940e or x >> 12 == 13:
                assert all(a != nxt for a, _ in calls)
                calls += ((nxt, len(state)),)
            nxt = dest
        elif x & 0xf800 == 0xf000:
            add(nxt+2*signed((x >> 3) & 127, 7), calls, bytes(state))
        elif group == 0x1000 or x & 0xff00 in (0x9900, 0x9b00) or x & 0xfc08 == 0xfc00:
            add(nxt+width(word(code, nxt)), calls, bytes(state))
        elif op == 0x920f:
            if pc in (0x2aaf2, 0xded0, 0xded2):
                assert d == 1
                state.append(LOCAL)
            else:
                state.append(state[d])
        elif op == 0x900f:
            assert len(state) > (calls[-1][1] if calls else 34)
            saved = state.pop()
            state[d] = UNKNOWN if saved == LOCAL else saved
        elif x >> 12 == 11:  # IN or OUT
            io = (x & 15) | ((x >> 5) & 48)
            if x & 0x0800:
                assert io not in (0x3c, 0x3d, 0x3e)  # EIND, SPL, SPH
                if io == 0x3f:
                    state[FLAGS] = state[d]
                    assert vector == 17 or state[d] in (FLAGS, MASKED), (vector, hex(pc))
                if io == 0x3b:
                    assert state[d] == RAMP
                    state[RAMP] = state[d]
            elif io in (0x3d, 0x3e):
                assert pc in (0x2aaf4, 0x2aaf6, 0xded4, 0xded6)
                state[d] = POINTER+2*depth+(io-0x3d)
            else:
                state[d] = state[FLAGS] if io == 0x3f else state[RAMP] if io == 0x3b else UNKNOWN
        elif op in (0x9000, 0x9200):
            address = word(code, pc+2)
            if op == 0x9200:
                assert 32 <= address < 0x200+5594 and address not in range(0x5b, 0x60)
            else:
                state[d] = UNKNOWN
        elif x & 0xd000 == 0x8000:  # LDD or STD
            if x & 0x0200:
                indirect.add(pc)
                if pc in FRAME_STORES:
                    frame_store(x, state, calls)
            else:
                state[d] = UNKNOWN
        elif x & 0xfc00 == 0x9000 and x & 15 in (1, 2, 4, 5, 8, 9, 10, 12, 13, 14):
            assert not (x & 0x0200 and x & 15 in (4, 5))
            if not x & 0x0200:
                state[d] = UNKNOWN
            else:
                indirect.add(pc)
            if x & 15 not in (4, 12):
                pair = 26 if x & 15 in (13, 14) else 28 if x & 15 in (9, 10) else 30
                state[pair] = state[pair+1] = UNKNOWN
        elif group == 0x2c00:
            state[d] = state[src]
        elif x >> 8 == 1:
            a, b = 2*(d & 15), 2*(src & 15)
            state[a:a+2] = state[b:b+2]
        elif group == 0x9c00:
            state[0] = state[1] = state[FLAGS] = UNKNOWN
        elif x & 0xfe00 == 0x9600:
            a = 24+2*((x >> 4) & 3)
            if pc == 0xe052:
                assert x == 0x9601 and POINTER+2 <= state[a] < UNKNOWN and state[a+1] == state[a]+1
                state[a] -= 2
                state[a+1] -= 2
            else:
                state[a] = state[a+1] = UNKNOWN
            state[FLAGS] = UNKNOWN
        elif x >> 12 in (4, 5, 6, 7, 14):
            state[16+(d & 15)] = UNKNOWN
            if x >> 12 != 14:
                state[FLAGS] = UNKNOWN
        elif group in (0x0800, 0x0c00, 0x1800, 0x1c00, 0x2000, 0x2400, 0x2800) or op in (
                0x9400, 0x9401, 0x9402, 0x9403, 0x9405, 0x9406, 0x9407, 0x940a) or x & 0xfe08 == 0xf800:
            state[d] = state[FLAGS] = UNKNOWN
        elif group in (0x0400, 0x1400) or x >> 12 == 3 or x & 0xfe08 == 0xfa00:
            state[FLAGS] = UNKNOWN
        elif x in (0x9478, 0x94f8):
            assert vector == 17 or x == 0x94f8
            state[FLAGS] = UNKNOWN
        else:
            assert x == 0 or x >> 8 in (0x98, 0x9a), (vector, hex(pc), hex(x))
        # No SEI in side vectors. If flags have changed, I is still
        # clear. Every explicit restore there must have the same property.
        if vector != 17 and state[FLAGS] == UNKNOWN:
            state[FLAGS] = MASKED
        add(nxt, calls, bytes(state))
    assert exits and not any(pc+2 in sites for pc in sites if width(word(code, pc)) == 4)
    return peak, sites, len(states), exits, indirect


def controls(code):
    # Mutations are made after checking the archive pins. The walk
    # itself, rather than a digest comparison, must reject each one.
    trials = (
        (26, 0x29f2e, 0x901f, 0x902f),  # POP r2 in place of POP r1
        (26, 0x29f2c, 0x900f, 0),       # unbalanced data stack
        (26, 0x29f2a, 0xbe0f, 0),       # no SREG restore
        (26, 0x29f26, 0xbe0b, 0xbe1b),  # wrong RAMPZ restore
        (26, 0x29f16, 0x7d8f, 0x9478),  # illegal nested SEI
        (26, 0x29f1a, 0x00c1, 0x005d),  # STS to SPL
        (26, 0x29f30, 0x9518, 0x9508),  # RET in place of RETI
        (22, 0xde62, 0x8399, 0x839a),   # ADC local overrun
        (17, 0x2aafe, 0x837c, 0x837d),  # stepper local overrun
    )
    for v, pc, before, after in trials:
        assert word(code, pc) == before
        copy = bytearray(code)
        copy[pc:pc+2] = after.to_bytes(2, "little")
        try:
            audit(copy, v)
        except AssertionError:
            continue
        raise AssertionError(("missed mutation", v, hex(pc)))
    return len(trials)


def run(arduino, native, *, replay=None):
    a, n = [image(p, pins) for p, pins in zip((arduino, native), PINS, strict=True)]
    assert sum(x != y for x, y in zip(a, n, strict=True)) == 530
    for code in (a, n):
        assert all(word(code, 4*v) & 0xfe0e == 0x940c for v in range(57))
        assert {v: direct(code, 4*v) for v in range(57)
                if direct(code, 4*v) != 0x2001e} == {0: 0x5094, **VECTORS}
    reached, stores, peaks = set(), set(), {}
    for v in VECTORS:
        result = audit(a, v)
        assert result == audit(n, v)
        peak, sites, states, exits, indirect = result
        assert len(exits) == 1
        reached.update(sites)
        stores.update(indirect)
        peaks[v] = peak
        print("IRQ_PRESERVE", v, len(sites), states, peak, hex(next(iter(exits))))
    assert len(reached) == 8670 and len(stores) == 64 and FRAME_STORES <= stores
    for pc in reached | {4*v for v in VECTORS}:
        end = pc+width(word(a, pc))
        assert a[pc:end] == n[pc:end], hex(pc)
    assert peaks == {17: 103, 21: 19, 22: 41, 23: 12, 25: 12, 26: 11, 32: 22, 33: 22}
    count = controls(a)
    # Compare only after the two independent walks. Retain the reviewed
    # Timer1 self-mask and foreground assumptions for the SRAM result.
    with ZipFile(arduino) as z:
        report = json.loads(z.read("a73-linked.json"))
    assert report["merge"] == REV
    row = report["boards"][BOARD]
    if replay is not None:
        # The archived #2995 report predates conservativeStack. Preserve
        # all archived IRQ comparisons and require a bound strict replay.
        assert replay["merge"] == REV and replay["archiveSha256"] == PINS[0][0]
        assert replay["releaseProof"] is True and not replay["archiveFailures"]
        fresh = replay["boards"][BOARD]
        for field in ("crt", "interrupts", "foreground", "hashes"):
            assert row[field] == fresh[field]
        if "conservativeStack" in row:
            assert row["conservativeStack"] == fresh["conservativeStack"]
        row = fresh
    irq = row["interrupts"]
    assert irq["17"]["selfMask"] == {
        "statePairs": 38287, "writes": {"0xe618": [False, True], "0xe786": [False]}}
    assert all(peaks[int(v)] == r["stackBytesIncludingPc"] for v, r in irq.items())
    stack = row["conservativeStack"]
    total = peaks[17]+max(p for v, p in peaks.items() if v != 17)
    assert total == stack["interruptBytes"] == 144
    assert stack["foregroundBytes"] == 1734 and stack["staticBytes"] == 5594
    left = 8192-5594-stack["foregroundBytes"]-total
    assert left == stack["remainingBytes"] == 720
    print("IRQ_BOTH", len(reached), len(stores), len(FRAME_STORES), total,
          "Arduino_remaining", left, "controls", count, "releaseProof=False")


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
