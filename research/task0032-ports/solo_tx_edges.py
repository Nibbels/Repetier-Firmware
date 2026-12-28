"""Reprice Timer1 returns without changing the image or the base graph.

Use from solo_tx_phase. Keep every previously allowed old and fresh Timer1
class. The two linked implications apply only between verified instructions
of one uninterrupted, fully closed part of the old Timer1.
"""
import networkx as nx

from solo_early import FAST, ACTIVE, IDLE


def verify(ins, body, target):
    """Check all program points carrying either implication."""
    from pwm_sample_state import operands

    def op(pc, name, *args):
        assert ins[pc][1] == name, hex(pc)
        if args:
            assert operands(ins[pc][2]) == args, hex(pc)

    # After the first two LDI sequences a direct jump reaches MOVW.
    # After the third, only POPs outside r22..25 and a return intervene.
    for start, delay, dest in ((0xe8a4,1000,0xe8e4), (0xe8dc,2000,None), (0x28908,1000,0x28a46)):
        for i, b in enumerate(delay.to_bytes(4, "little")):
            op(start+2*i, "ldi", f"r{22+i}", f"0x{b:02x}")
        if dest:
            op(start+8, "rjmp")
            assert target(ins[start+8][2]) == dest
    for pc in range(0x28a46, 0x28a64, 2):
        op(pc, "pop")
        assert ins[pc][2] not in ("r22","r23","r24","r25")
    op(0x28a64, "ret")
    op(0xe9a4, "rjmp")
    assert target(ins[0xe9a4][2]) == 0xe8e4
    op(0xe8e4, "movw", "r12", "r22")
    op(0xe8e6, "movw", "r14", "r24")
    op(0xe8e8, "ldi", "r20", "0xb8")
    op(0xe8ea, "cp", "r12", "r20")
    op(0xe8ec, "ldi", "r20", "0x0b")
    op(0xe8ee, "cpc", "r13", "r20")
    op(0xe8f0, "cpc", "r14", "r1")
    op(0xe8f2, "cpc", "r15", "r1")
    op(0xe8f4, "brcs")
    assert 2000 < 0x0bb8 == 3000 and target(ins[0xe8f4][2]) == 0xe8f8

    # Successful startTimer sets OCIE0A. This bit is software-owned.
    # No intervening indirect store, I/O write, nested vector or second
    # TIMSK0 store can disarm A before the second armTimer test.
    for pc in (0x2d45a,0x2d4fa):
        op(pc, "call")
        assert target(ins[pc][2]) == 0x2edac
    op(0x2ee70, "ori", "r19", "0x02")
    op(0x2ee72, "sts", "0x006e", "r19")
    op(0x2ee76, "ret")
    op(0x2d4f4, "lds", "r22", "0x006e")
    op(0x2d4f8, "sbrs", "r22", "1")
    assert ins[0x2d4fa][0] == 4
    safe = set("adc add breq brge brne cpc cpi cpse ldi lds ori ret rjmp sbc sbci sbiw sbrs sts sub subi".split())
    for pc in body:
        _, opcode, arg = ins[pc]
        assert opcode in safe
        if opcode == "sts" and pc != 0x2ee72:
            assert int(operands(arg)[0], 0) >= 0x200


def implications(g, ins, irq, reverse):
    """Identify paths from each trigger to the corresponding test.

    Any path leaving these subgraphs is charged in full as before. A
    test reached without an applicable trigger keeps both branches.
    """
    active = set()
    forced = {}
    for test, child, count in ((0xe8f4,0xe8f8,80), (0x2d4f8,0x2d4fe,68)):
        if test == 0xe8f4:
            seeds = {u for u in reverse if u[0] in (0xe8a4,0xe8dc) or
                     (u[0] == 0x28908 and u[1][-1:] == (0xe9a4,))}
        else:
            seeds = {u for u in reverse if u[0] == 0x2ee70 and u[1][-1:] == (0x2d45e,)}
        cone = set()
        for u in reverse:
            if u[0] == test or any(v in cone for v in g[u]):
                cone.add(u)
        part = set()
        todo = list(seeds & cone)
        while todo:
            u = todo.pop()
            if u in part:
                continue
            assert not u[-1]
            part.add(u)
            if u[0] == test:
                assert child in {v[0] for v in g[u]}
                continue
            todo.extend(v for v in g[u] if v in cone)
        assert len(part) == count and not part.intersection(forced)
        if test == 0xe8f4:
            # Check every instruction connecting the constants to BRCS.
            addresses = (set(range(0xe8a4,0xe8ae,2)) | set(range(0xe8dc,0xe8f6,2))
                         | set(range(0x28908,0x28912,2)) | set(range(0x28a46,0x28a66,2)) | {0xe9a4})
            assert {u[0] for u in part} == addresses
            for u in part:
                if u[0] == 0x28a64:
                    assert {v[0] for v in g[u]} == {0xe9a4}
        else:
            for pc, nxt in ((0x2ee70,0x2ee72), (0x2ee72,0x2ee76), (0x2ee76,0x2d45e)):
                assert {v[0] for u in part if u[0]==pc for v in g[u]} == {nxt}
            assert {u[0] for v in part if v[0]==test for u in g.pred[v]} == {0x2d4f4}
            verify(ins, {u[0] for u in part}, irq["target"])
        active.update(seeds & part)
        forced.update({u: (test,child) for u in part})
    assert len(active) == 7
    return active, forced


def prefixes(g, ins, irq, base, gate, *, refine=None, origins=None):
    """Bound each possible TX return across every compatible call context."""
    from pwm_sample_state import edge_cycles

    blocked = irq["admission_blocked_states"](g, ins)
    reverse = list(reversed(list(nx.topological_sort(g.subgraph(blocked)))))
    entries, forced = implications(g, ins, irq, reverse)
    choices = {} if refine is None else refine(g, ins, irq, reverse, entries, forced)
    # The pendingAdvanceGate check has verified the full enabled, sticky-A
    # test and sole entrance via SEI/NOP. Only A can win its following CLI.
    exclusive = int(gate["exclusiveRecheckInstructions"][-1], 16)
    assert exclusive == 0xe7ba and ins[exclusive][1] == "cli"
    sites = [u for u in g if u[-1] and u[0] != exclusive
             and any(ins[v[0]][1] != "sei" for v in g.pred[u])]
    assert len(sites) == 21312
    if origins is not None:
        assert refine is not None and origins and origins <= set(sites)
        sites = origins
    costs = {u: [(v, edge_cycles(ins,irq["cost"],irq["target"],u,v))
                 for v in g[u] if choices.get(u[0], v[0]) == v[0]] for u in g}
    assert {ins[u[0]][1] for u in g if not costs[u]} == {"reti"}
    last = dict.fromkeys(g, 0)
    rows = {u[0]: [] for u in sites}
    for k in range(7):
        fresh = max([FAST[k]] + [FAST[j]+path[k-j] for j in range(k+1) for path in (ACTIVE,IDLE)])
        now = {u:last[u] for u in g if u not in blocked}
        marked = {}

        def step(u):
            return max((cycles+now[v] for v,cycles in costs[u]), default=5+fresh)

        # A marked value is used only if a trigger has actually run.
        # It returns to the ordinary bound as soon as the path leaves.
        for u in reverse:
            if u in forced:
                test, child = forced[u]
                marked[u] = max(c+(marked[v] if forced.get(v)==forced[u] else now[v])
                                for v,c in costs[u] if u[0] != test or v[0] == child)
            now[u] = marked[u] if u in entries else step(u)
        last = {u: now[u] if u in blocked else step(u) for u in g}
        for r in rows.values():
            r.append(0)
        for u in sites:
            rows[u[0]][k] = max(rows[u[0]][k], last[u])
    if origins is None:
        assert len(rows) == 4038
    for p,r in rows.items():
        assert r == sorted(r) and all(t <= b for t,b in zip(r,base[p],strict=True))
    if refine is None:
        assert rows[0xe7a8][:3] == [1073,1416,1422]
        assert rows[0x2d32c][:3] == [1127,1138,1139]
    return {p:tuple(r) for p,r in rows.items()}
