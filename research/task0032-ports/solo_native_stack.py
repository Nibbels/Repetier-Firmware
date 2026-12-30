"""X44 #2997 and #1433, foreground from main through all statically reachable calls.

Use Python 3.11+, path to the reviewed firmware checkout, then both ZIPs.
Do not run with -O. The two main walks use raw HEX and objdump separately.
"""
from collections import defaultdict
from functools import cache
from hashlib import sha256
import importlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import solo_coreless as flash
from solo_irq_preserve import BOARD, PINS, direct, image, signed, width, word

MAIN, RESET, ROW, TAIL, PARSE = 0x359cc, 0x70ca, 0x305c0, 0x3064a, 0x2f002
LOCKS = {0x15700: 'UIDisplay::executeAction(', 0x1d542: 'PrintPause::dispatchPendingMotion(',
         0x24802: 'dispatchScanWork(', 0x32a56: 'servicePrintFeatures('}


def graph(code):
    # Check jump opcodes, vector/constructor addresses, table bases, and the
    # actual helper (no stack change, EIJMP through the table) in the image.
    flash.resolved(code)
    assert code[0x5094:0x50a4] == bytes.fromhex("11241fbecfefd1e2debfcdbf00e00cbf")
    tables = {a-4: [2*word(code, p) for p in range(a, b, 2)] for a, b in flash.TABLES}
    data = {p for a, b in flash.TABLES for p in range(a, b, 2)}
    todo, edges, reverse, calls = [MAIN], {}, defaultdict(set), {}
    while todo:
        pc = todo.pop()
        if pc in edges:
            continue
        assert pc not in data and (pc in flash.STUBS or 0x5094 <= pc < len(code))
        x = word(code, pc)
        nxt = pc + width(x)
        if pc in tables:
            dest = set(tables[pc])
        elif x == 0x9519:
            # EICALL through zero Z, EIND=0. Charge three bytes below.
            assert pc == RESET and code[pc-4:pc+4] == bytes.fromhex("f0e0e0e01995ffcf")
            dest = set()
        elif x == 0x9508:
            dest = set()
        elif x & 0xfe0e in (0x940c, 0x940e) or x >> 12 in (12, 13):
            t = direct(code, pc) if nxt-pc == 4 else nxt+2*signed(x & 4095, 12)
            assert t
            if x == 0xd000:  # RCALL .+0, local reservation
                dest = {nxt}
            elif x & 0xfe0e == 0x940e or x >> 12 == 13:
                calls[pc] = t
                reverse[t].add(pc)
                todo.append(t)
                dest = {nxt}
            else:
                dest = {t}
        elif x & 0xf800 == 0xf000:
            dest = {nxt, nxt+2*signed((x >> 3) & 127, 7)}
        elif x & 0xfc00 == 0x1000 or x & 0xff00 in (0x9900, 0x9b00) or x & 0xfc08 == 0xfc00:
            dest = {nxt, nxt+width(word(code, nxt))}
        else:
            assert x not in (0x9509, 0x9409, 0x9419, 0x9518, 0x9598)
            if x & 0xf800 == 0xb800:  # Direct writes to EIND/SP
                io = (x & 15) | ((x >> 5) & 48)
                assert io not in (0x3c, 0x3d, 0x3e) or x in (0xbfde, 0xbfcd)
            if x & 0xfe0f == 0x9200:
                assert word(code, pc+2) >= 32 and word(code, pc+2) not in (0x5c, 0x5d, 0x5e)
            dest = {nxt}
        for target in dest:
            reverse[target].add(pc)
        edges[pc] = dest
        todo.extend(dest)
    assert reverse[RESET] == {RESET-2} and reverse[RESET-2] == {RESET-4}
    assert set(tables) <= edges.keys() and edges[TAIL] == {PARSE}
    assert not {p+2 for p in edges if width(word(code, p)) == 4} & (edges.keys() | data)
    assert {p for p in edges if word(code, p) == 0xbfde} == {
        p-4 for p in edges if word(code, p) == 0xbfcd}
    for pc in edges:
        if word(code, pc) == 0xbfcd:
            # IN SREG, CLI, OUT SPH, OUT SREG, OUT SPL. No jumps into
            # the middle of the protected compiler writeback sequence.
            assert code[pc-8:pc+2] == bytes.fromhex("0fb6f894debf0fbecdbf")
            assert all(reverse[p] == {p-2} for p in range(pc-6, pc+2, 2))
    return tables, edges, reverse, calls


def compare_listing(code, decoded, trace):
    tables, edges, reverse, calls = graph(code)
    assert tables == decoded
    union, entries = defaultdict(set), {}
    for t in trace.values():
        for state, targets in t['edges'].items():
            union[state[0]].update(s[0] for s in targets)
        for state, root in t['calls'].items():
            assert entries.setdefault(state[0], root) == root
    assert edges == union and calls == entries
    return tables, edges, reverse, calls


def normalized(code, tables, edges, reverse, calls):
    stubs = {p: direct(code, p) for p in flash.STUBS if p in edges}
    assert all(reverse[p] <= tables.keys() and edges[p] == {t} for p, t in stubs.items())
    # Retain ordered entries even if targets coincide.
    ordered = {p: tuple(stubs.get(t, t) for t in row) for p, row in tables.items()}
    plain = {p: (set(ordered[p]) if p in ordered else dest)
             for p, dest in edges.items() if p not in stubs}
    assert not set(stubs).intersection(calls.values())
    return ordered, plain, calls


def changes_y(x):
    """Data instructions that overwrite YL, YH, or post/pre-modify Y."""
    d = (x >> 4) & 31
    if x >> 8 == 1:  # MOVW
        return d & 15 == 14
    if x >> 12 in (4, 5, 6, 7, 14):  # SBCI/SUBI/ORI/ANDI/LDI
        return d & 15 in (12, 13)
    if x & 0xfe00 == 0x9600:
        return x & 48 == 32
    if x & 0xfc0f in (0x9009, 0x900a):
        return True
    if d not in (28, 29):
        return False
    return (x & 0xfc00 in (0x0800, 0x0c00, 0x1800, 0x1c00, 0x2000, 0x2400, 0x2800, 0x2c00)
            or x & 0xfe0f in (0x9400, 0x9401, 0x9402, 0x9403, 0x9405, 0x9406, 0x9407, 0x940a)
            or x & 0xfe08 == 0xf800 or x & 0xd200 == 0x8000 or x & 0xfe00 == 0x9000
            or x & 0xf800 == 0xb000)


def raw_frames(code, tables, edges, reverse, calls):
    """Track local depths and affine Y in a second walk using only HEX words."""
    peaks, sites = {}, {}
    for root in {MAIN, *calls.values()}:
        seen, todo = set(), [(root, 3, None)]
        peak = 3
        while todo:
            state = todo.pop()
            if state in seen:
                continue
            seen.add(state)
            pc, depth, y = state
            assert len(seen) < 200000 and 3 <= depth <= 2048
            x = word(code, pc)
            peak = max(peak, depth)
            if pc in calls or (root == ROW and pc == TAIL):
                t = calls.get(pc, PARSE)
                site = root, pc, t
                if pc == TAIL:
                    assert depth == 3
                    sites[site] = 0  # transfer the existing return PC
                    continue
                sites[site] = max(sites.get(site, 0), depth)
            elif x == 0x9508:
                assert depth == 3
            elif x == 0x9519:
                peak = max(peak, depth+3)
            elif x == 0xd000:
                depth += 3
            elif x & 0xfe0f == 0x920f:
                depth += 1
            elif x & 0xfe0f == 0x900f:
                depth -= 1
                if changes_y(x):
                    y = None
            elif x == 0xb7de and word(code, pc-2) == 0xb7cd and reverse[pc] == {pc-2}:
                y = depth
            elif x == 0xbfcd:
                assert y is not None, (hex(pc), hex(root))
                depth = y
            elif x & 0xfe30 == 0x9620 and y is not None:
                n = (x & 15) | ((x >> 2) & 48)
                y += n if x & 0x0100 else -n
            elif x & 0xf0f0 == 0x50c0 and y is not None:
                # The SUBI pair is inseparable. Charge its net change
                # at the second instruction and require the unique entry.
                hi = word(code, pc+2)
                if (hi != 0x09d1 and hi & 0xf0f0 != 0x40d0) or reverse[pc+2] != {pc}:
                    y = None
            elif (x == 0x09d1 or x & 0xf0f0 == 0x40d0) and y is not None:
                lo = word(code, pc-2)
                if reverse[pc] == {pc-2} and lo & 0xf0f0 == 0x50c0:
                    low = (lo & 15) | ((lo >> 4) & 240)
                    high = 0 if x == 0x09d1 else (x & 15) | ((x >> 4) & 240)
                    y += signed(low+256*high, 16)
                else:
                    y = None
            elif changes_y(x):
                y = None
            todo.extend((t, depth, y) for t in edges[pc])
        peaks[root] = peak
    return peaks, sites


def check_costs(frames, peaks, sites):
    assert peaks == {int(f["address"], 16): f["localPeakBytes"] for f in frames["frames"]}
    assert sites == {(int(e["caller"], 16), int(s["pc"], 16), int(e["callee"], 16)): s["callerBytes"]
                     for e in frames["calls"] for s in e["sites"]}


def full_cost(peaks, sites):
    by_root = defaultdict(list)
    for (root, pc, callee), cost in sites.items():
        by_root[root].append((pc, callee, cost))
    active, reached = set(), set()

    @cache
    def longest(root, held, depth):
        key = root, held, depth
        assert key not in active
        active.add(key)
        reached.add(root)
        best = peaks[root], ((root, None, peaks[root]),)
        for pc, callee, cost in by_root[root]:
            if callee in held or (callee == PARSE and depth == 2):
                continue
            locks = held | {callee} if callee in LOCKS else held
            value, suffix = longest(callee, locks, depth + (callee == PARSE))
            if cost+value > best[0]:
                best = cost+value, ((root, pc, cost),)+suffix
        active.remove(key)
        return best

    peak, path = longest(MAIN, frozenset(), 0)
    assert reached == peaks.keys() and peak == sum(c for _, _, c in path)
    return peak, longest.cache_info().currsize, path


def models(checkout, *, integrated=False):
    sources = {
        "foreground-stack-depth": "840378a10c663cc01cf0c6dce1fba058b4cd0586ffebe140dbb2c22362fa29ef",
        "linked_stack": "24910c2e2ea0775067f0cc2a3cbe36cf3c84d3e836ee3dc1e0d9ca2cfc1854e1",
        "linked_structure": "089d2749a625a7f81f7764039d9b4f7e3456bd8e46670e0314b7b4c89cfd32e9",
        "switch-table-guards": "f8ce4601436cb72a9cc9bc1f4fdb8ac4b3a13d6a52006683c179e4f3d4e16c1b",
        "startup-stack": "0b760a1fcb483e0ac7f9da560f5cefd10363336a1f34b81be3f76915d5ed6090",
        "weak_serial_guard": "aa0e07625ea9a1fcc2dbfd43bae6a0af41132b84986c557258963941307c4a62",
        "system_register_sites": "a3c7a7696f2ca962a366f0849fa96efbf4b48f193bd21486aa1002e316ec502e"}
    if integrated:
        # c48c392c adds the four reviewed date identities, preserving all
        # previous pairs and the complete verifier below the identity table.
        sources["linked_structure"] = "b63177dfc19aa73ccf1d0b1082bb18438e4182950eb70196a690281ccde9128b"
    path = checkout/"tools/task0034"
    for name, digest in sources.items():
        assert sha256((path/(name+".py")).read_bytes()).hexdigest() == digest
    sys.path.insert(0, str(path))
    modules = {name: importlib.import_module(name) for name in sources}
    assert all(Path(m.__file__).resolve() == path/(name+".py") for name, m in modules.items())
    return tuple(modules[n] for n in ("foreground-stack-depth", "linked_stack",
                                      "switch-table-guards", "startup-stack"))


def run_one(path, code, row, tools, ctor):
    fg, stack, switches, startup = tools
    with ZipFile(path) as z:
        prefix = BOARD+"/"
        dump = z.read(prefix+"disassembly.txt").decode()
        symbols = z.read(prefix+"symbols.txt").decode()
        elf = z.read(prefix+"build/Repetier.ino.elf")
        assert stack.allocated(elf, symbols) == 5594 and startup.elf_text(elf) == code
        crt = startup.verify(BOARD, code, dump, symbols, fg)
        assert crt == dict(row["crt"], constructorEntry=hex(ctor)) and crt["preMainStackBytes"] == 5
        ins, tables, labels = fg.decode_linked(dump, BOARD, flash=code)
        guarded = switches.prove_tables(ins, tables, labels, fg.target)
        assert len(guarded['tables']) == 13 and len(guarded['unprovedCrtHelperCalls']) == 1
        assert labels[MAIN] == "main" and set(LOCKS.values()) == stack.GUARDS.keys()
        assert all(labels[k].startswith(v) for k, v in LOCKS.items())
        trace = {}
        # canonical=True selects the ZIP prefix only. The ELF admission
        # and release gate are separate from these lower-level checks.
        raw = fg.inventory(z, BOARD, canonical=True, trace=trace)
        assert not raw['errors'] and not raw['weakGuardDiagnostics'] and not raw['provenUnreachableWeakCalls']
        g = compare_listing(code, tables, trace)
        assert stack.check_guards(BOARD, ins, labels, symbols, trace, row, fg.target) == 6
        frames = fg.inventory(z, BOARD, canonical=True, split_lcd_row_tail=True)
    costs = raw_frames(code, *g)
    check_costs(frames, *costs)
    peak, count, path_max = full_cost(*costs)
    assert (peak, count) == (1734, 8743) == stack.foreground(frames)
    assert len(path_max) == 51 and len(g[1]) == 89940
    assert tuple(map(len, costs)) == (647, 5415)
    normal = normalized(code, *g)
    assert tuple(map(len, normal)) == (13, 89867, 4678)
    assert sum(map(len, normal[1].values())) == 96338
    print("FG", path.name, "ctor", hex(ctor), "preMain", crt["preMainStackBytes"],
          "frames", len(costs[0]), "sites", len(costs[1]), "contexts", count, "max", peak)
    return normal, costs, path_max


def controls(code, baseline):
    # Mutations after ZIP verification. Compare only the raw model here.
    edits = [(RESET, b"\x09\x95"), (RESET-2, b"\xe1\xe0"), (0x50a0, b"\x01\xe0"),
             (0x5180, code[0x5182:0x5184]+code[0x5180:0x5182]), (0x284, b"\0\0"),
             (MAIN, b"\0\0"), (0x364c2, code[0x34a96:0x34a9a])]
    for pc, patch in edits:
        changed = bytearray(code)
        changed[pc:pc+len(patch)] = patch
        assert changed != code
        try:
            g = graph(changed)
            assert normalized(changed, *g) == baseline[0]
            assert raw_frames(changed, *g) == baseline[1]
        except AssertionError:
            continue
        raise AssertionError(("mutation accepted", hex(pc)))
    return len(edits)


def run(checkout, arduino, native, *, integrated=False):
    tools = models(checkout, integrated=integrated)
    a, n = [image(p, pins) for p, pins in zip((arduino, native), PINS, strict=True)]
    assert flash.compare(a, n) == [421, 1, 108]
    with ZipFile(arduino) as z:
        row = json.loads(z.read("a73-linked.json"))["boards"][BOARD]
    first = run_one(arduino, a, row, tools, 0x39e)
    second = run_one(native, n, row, tools, 0x282)
    assert first == second
    print("FG_BOTH", "normalPC", 89867, "localEdges", 96338, "callPC", 4678,
          "ICALL", 0, "EICALL", hex(RESET), "controls", controls(n, second),
          "releaseProof=False")
    print("MAX_CHAIN", " ".join(f"{r:x}/{(pc or 0):x}+{d}" for r, pc, d in first[2]))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
