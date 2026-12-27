"""Timer0 COMPB price by the next overflow phase at nested TX on Solo #2995.

Run with assertions after solo_timer_carry and solo_m400_timing. Inputs are
the clean firmware tree, the observer checkout and the official Arduino ZIP.
No claim for an arbitrary PWM seed, clock, motion or RX arrival pattern.
"""
from functools import cache, partial
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

import solo_m400_timing as m
import solo_pair as pair
import solo_timer_carry as carry
import solo_tx_phase as phase
import solo_tx_queue as queue
from solo_early import ORDERS

PERIOD, GRID = phase.PERIOD, carry.GRID
FULL = phase.FULL
A, TX, END = phase.LATCHED


def startup(z, ins, target):
    """Tie the normal initial PWM state to the linked image and the CRT."""
    symbol = z.read(m.BOARD + "/symbols.txt").decode()
    assert "008004fb 00000001 b __vector_22::pwm_count_heater" in symbol
    assert "008004a8 B __bss_start" in symbol and "008017d5 B __bss_end" in symbol
    assert "static uint8_t pwm_count_heater = 0;" in z.read(
        m.BOARD + "/build/sketch/HAL.cpp").decode()

    def op(pc):
        return ins[pc][1], ins[pc][2].split(";")[0].strip().lower()

    assert op(0)[0] == "jmp" and target(ins[0][2]) == 0x5094
    assert op(0x5094) == ("eor", "r1, r1")
    pc = 0x5096
    while pc < 0x50be:
        name, args = op(pc)
        assert name in {"out", "ldi", "cli", "in", "sts", "andi", "wdr"}
        assert args.split(",")[0] != "r1"
        pc += ins[pc][0]
    assert pc == 0x50be and all(ins[p][0] == 2 for p in range(pc, 0x50ce, 2))
    assert [op(p) for p in (0x50be,0x50c0,0x50c2,0x50c6,0x50c8,0x50ca)] == [
        ("ldi","r18, 0x17"), ("ldi","r26, 0xa8"), ("ldi","r27, 0x04"),
        ("st","x+, r1"), ("cpi","r26, 0xd5"), ("cpc","r27, r18")]
    for pc, name, dst in ((0x50c4,"rjmp",0x50c8), (0x50cc,"brne",0x50c6)):
        assert op(pc)[0] == name and target(ins[pc][2]) == dst
    assert 0x4a8 <= 0x4fb < 0x17d5
    assert {p for p in ins if op(p)[0] == "sts" and
            op(p)[1].startswith(("0x04fb,", "0x0048,"))} == {0xdf88}
    assert {p for p in ins if op(p)[0] == "out" and
            op(p)[1].startswith("0x28,")} == {0x359ec, 0xdeec}
    assert [op(p) for p in (0x359e8,0x359ea,0x359ec)] == [
        ("out","0x26, r1"), ("ldi","r24, 0x40"), ("out","0x28, r24")]
    carry.anchors(ins)
    carry.signatures(z.read(m.BOARD+"/build/Repetier.ino.elf")[148:])


def pwm(g, root, ins, target, q):
    """Trace both counter increments in order on every completed B path."""
    from pwm_sample_state import operands
    sites = q["eventCostDiagnostic"]["eventSites"]
    assert (int(sites["heaterFrame"],16), int(sites["keyScan"],16)) == (0xdf3a,0xe14a)
    steps = {
        0xdee8: ("in","r24","0x28"), 0xdeea: ("subi","r24","0xc0"),
        0xdeec: ("out","0x28","r24"), 0xdf1e: ("lds","r24","0x04fb"),
        0xdf22: ("cpse","r24","r1"), 0xdf82: ("lds","r24","0x04fb"),
        0xdf86: ("subi","r24","0xfe"), 0xdf88: ("sts","0x04fb","r24"),
        0xe142: ("lds","r24","0x04fb"), 0xe146: ("sbrs","r24","2")}
    for pc, expected in steps.items():
        assert (ins[pc][1], *operands(ins[pc][2])) == expected
    assert ins[0xdf24][1]=="rjmp" and target(ins[0xdf24][2])==0xdf5e
    assert ins[0xe148][1]=="rjmp" and target(ins[0xe148][2])==0xe23a
    seq = tuple(steps)
    progress = {}
    finished = 0
    for u in nx.topological_sort(g):
        pc = u[0]
        before, = {progress[v] for v in g.pred[u]} if u != root else {0}
        if pc in steps:
            assert pc == seq[before]
            if pc not in (0xdee8,0xdf1e,0xdf82,0xe142):
                assert {v[0] for v in g.pred[u]} == {seq[before-1]}
            if pc == 0xdf22:
                assert dict(u[4])[1] == 0
        if pc == 0xe14a:
            assert {v[0] for v in g.pred[u]} == {0xe146}
        progress[u] = before + int(pc in steps)
        if not g[u]:
            assert ins[pc][1] == "reti" and progress[u] == len(seq)
            finished += 1
    assert finished
    # The frame call cannot be reached without the zero arm of CPSE.
    mask = nx.subgraph_view(g, filter_node=lambda u: u[0] != 0xdf26)
    assert all(v[0] != 0xdf3a for v in nx.descendants(mask, root))
    assert {v[0] for u in g if u[0]==0xdf26 for v in g.pred[u]} == {0xdf22}
    print("TX_GRID_B", len(g), finished, flush=True)


def profile(root, observer, archive):
    assert subprocess.check_output(["git","rev-parse","HEAD"], cwd=observer,
                                   text=True).strip() == m.joint_timer.replay.INSTRUMENTS
    assert not subprocess.check_output(["git","status","--porcelain","--","tools"],cwd=observer)
    base = pair.adc_phase.prices
    visits = []

    def inspect(analyze, z, board, g, start, ins, cost, target, q, windows):
        assert board == m.BOARD
        startup(z, ins, target)
        pwm(g, start, ins, target, q)
        visits.append(len(g))
        return base(analyze, z, board, g, start, ins, cost, target, q, windows)

    with ZipFile(archive) as z, patch.object(pair.adc_phase, "prices", inspect), \
            patch.object(m.solo_nested_tx, "POINTS", m.POINTS):
        q = json.loads(z.read("task0032/irq-cpu.json"))["boards"][m.BOARD]
        extra = pair.classes(z, root/"tools", observer/"tools", q, shift=m.SHIFT, overflow=m.OVERFLOW)
        assert visits == [q["22"]["states"]] == [17013]
    return extra


def prices(extra, seed=0, *, frames=True, sync=1, adc=True, fan=False):
    """Allow all tick, compensation, edge and ADC phases, including misses."""
    choices = [set() for _ in range(4)]
    for n in range(1,129):
        old = (seed+2*(n-1)) % 256
        frame_key = int(old == 0) | 8*bool((old+2) & 4)
        if frames or not frame_key & 1:
            choices[n % 4].add(frame_key)
    assert choices == ([{0}, {0,1} if frames else {0}, {8}, {8}] if not seed
                       else [{8}, {8}, {0}, {0,1}])
    excluded = pair.KEYS | pair.RETRY | pair.LOW_MUX
    if not fan:
        excluded |= pair.FAN
    if not adc:
        excluded |= 4
    return tuple(max(t for (mask, count), t in extra.items()
                     if not mask & excluded and count <= sync and mask & 9 in opts)
                 for opts in choices)


def geometry():
    """First effective B is at OCR0B=64. An unknown prior epoch is harmless."""
    assert (PERIOD, GRID, END) == (16384,4096,2531)
    assert 64-GRID < 1-END and END-1 < GRID+64
    parts = [0]*4
    for p in range(1,PERIOD+1):
        b = 1 + ((p+63) % GRID)
        k, rem = divmod(b-p-64, GRID)
        assert not rem
        if max(p,b) <= END:
            assert k == 0 and b == p+64
        parts[k%4] |= 1 << (p-1)
    # Independent sweep forward from each preceding overflow. The next
    # compare occurs one timer tick after equality at counts 0,64,128,192.
    check = [0]*4
    for n in range(5):
        edge = 64 + n*GRID
        for elapsed in range(max(0,edge-GRID),min(edge,PERIOD)):
            check[n%4] |= 1 << (PERIOD-1-elapsed)
    assert parts == check and sum(parts)==FULL
    assert [v.bit_count() for v in parts]==[GRID]*4
    return tuple(parts)


@cache
def allowed(times, b):
    """Two independent checks at each possible first overflow clock."""
    waiting = [FULL] + [0]*7
    bad = 0
    for n in range(4):
        later = [0]*8
        for used in range(8):
            active = waiting[used]
            if not active:
                continue
            t = TX + times[used.bit_count()+n] + 86*n
            t += A*bool(used&1) + b*bool(used&2) + 87*bool(used&4)
            if t+33 >= (n+2)*640 or t+86 >= END:
                bad |= active
                continue
            if t+86 >= (n+1)*640:
                later[used] = active
            for event in (1,2,4):
                if not used & event:
                    waiting[used|event] |= active if event == 1 else active & phase.visible(event,t)
        waiting = later
    for active in waiting:
        bad |= active

    charge = dict(A=A,B=b,O=87,R=86)
    other = 0
    for order in ORDERS:
        limits = dict(B=PERIOD, O=PERIOD)
        paid = TX
        reads = 0
        for event, slot in zip(order,times,strict=True):
            tick = paid+slot
            if event == "R":
                reads += 1
                if tick+33 >= (reads+1)*640 or tick+86 >= END:
                    other |= phase.mask(limits["B"],limits["O"])
                    break
                if tick+86 < reads*640:
                    break
            elif event != "A":
                limits[event] = tick
            paid += charge[event]
        else:
            other |= phase.mask(limits["B"],limits["O"])
    assert bad == other
    if b == 793:
        assert FULL ^ bad == phase.dynamic(times,phase.LATCHED,phase=True)[0]
    return FULL ^ bad


def evaluate(rows, other, extra, kind):
    parts = geometry()
    counts = {
        "general": (91,122,122,165,191,91,93),
        "ready": (85,105,105,120,140,85,87),
        "primary": (76,96,96,121,136,76,78),
    }[kind]
    cases = []

    def coverage(row, cost):
        return sum(region & allowed(row,b) for region,b in zip(parts,cost,strict=True))

    def test(name, cost, expected):
        assert cost == expected
        result = {pc:coverage(t,cost) for pc,t in rows.items()}
        assert all(coverage(t,cost)==FULL for t in set(other.values()))
        complete = {pc for pc,v in result.items() if v == FULL}
        missed = {pc for pc,v in result.items() if not v}
        assert missed == (set(queue.SIX) if kind=="general" else set())
        cases.append(len(complete))
        total = sum(v.bit_count() for v in result.values())
        digest = sha256()
        for pc, bits in sorted(result.items()):
            digest.update(pc.to_bytes(4,"little"))
            digest.update(bits.to_bytes(PERIOD//8,"little"))
        print("TX_GRID",kind,name,cost,len(other),len(complete),len(rows)-len(complete)-len(missed),
              len(missed),total,digest.hexdigest(),"releaseProof=False", flush=True)
        return result

    old = test("previous",(793,)*4,(793,)*4)
    strict = test("no_frame",prices(extra,frames=False),(724,724,793,793))
    full = test("normal",prices(extra),(724,835,793,793))
    no_sync = test("no_sync",prices(extra,sync=0),(584,695,653,653))
    no_adc = test("no_publication",prices(extra,adc=False),(356,467,425,425))
    stress = test("seed204",prices(extra,204),(793,793,724,835))
    fan = test("any_X24",prices(extra,fan=True),(760,871,829,829))
    assert tuple(cases) == counts
    for p in rows:
        assert (stress[p] == FULL) == (old[p] == FULL)
        assert fan[p] & full[p] == fan[p]
        assert old[p] & strict[p] == old[p]
        assert full[p] & strict[p] == full[p]
        assert no_adc[p] & no_sync[p] & full[p] == full[p]
    gain = {pc for pc in rows if full[pc]==FULL and old[pc]!=FULL}
    assert gain == {pc for pc in rows if strict[pc]==FULL and old[pc]!=FULL}
    if kind == "general":
        assert sum(v.bit_count() for v in full.values()) == 5112936
        assert sum((strict[k] & ~old[k]).bit_count() for k in rows) == 23639
        assert sum((old[k] & ~full[k]).bit_count() for k in rows) == 1482
        # A, B and O can all compete when the next O flag is one tick away.
        pc = 0x29454
        assert pc in gain and not (old[pc]&1) and not (stress[pc]&1)
        assert rows[pc] == (78,79,80,82,94,96,98)
        assert TX + A + 87 + 793 + rows[pc][3] + 33 == 1315
        assert TX + A + 87 + 724 + rows[pc][3] + 33 == 1246
        assert TX + A + 835 + rows[pc][2] + 33 == 1268
    print("TX_GRID_GAIN", kind, sorted(map(hex,gain)), flush=True)


def run(root, observer, archive):
    cases = []
    def check(g, start, ins, irq, gate, prior, passed):
        for kind, choices in (("general",{}), ("ready",queue.READY), ("primary",queue.PRIMARY)):
            current = queue.edges.prefixes(g,ins,irq,prior,gate,refine=partial(queue.extend,choices))
            possible = queue.reachable(g,start,ins,choices) if choices else set(prior)
            rows = {pc:current[pc] for pc in possible-passed}
            other = {pc:current[pc] for pc in possible & passed}
            assert (len(rows),len(other)) == ((197,2464) if choices else (347,3691))
            cases.append((rows,other,kind))

    phase.run(root, archive, follow=check)
    extra = profile(root, observer, archive)
    for rows, other, kind in cases:
        evaluate(rows,other,extra,kind)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(x).resolve() for x in sys.argv[1:]))
