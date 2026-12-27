"""RF2000-X44 #2994. Trace and refine the short_one foreground ceiling.

Usage: python3 solo_short.py CHECKOUT CI2994_ZIP
Use the checkout containing tools/task0034 and tools/task0032. Keep this
script next to timing.py, mask_windows.py and joint_prefix.py.

Only for the nonterminal short_one domain in mask_windows: the full
transaction at either cut must respect STOP + SHORT, and each masked
heaterClockSnapshot may invoke the synchronization body at most once.
The separate print projection additionally excludes two marked sites
(braking completion and scan setup). No claim that these premises hold
at every RX arrival. An interrupt count, backlog and Timer1 class must
be supplied separately, exactly as for joint_prefix.check.
"""
from collections import deque
from hashlib import file_digest, sha256
from pathlib import Path
from typing import NamedTuple
from unittest.mock import patch
from zipfile import ZipFile
import json
import runpy
import sys

import networkx as nx

import joint_prefix
import mask_windows
import timing

BOARD = "RF2000-X44"
ARCHIVE = "3a01fe8f4560426aa9a56beeff89abdc22825b9eb1973383709078cd1ee131d4"
COMMIT = "92c853c816a87ebafe1fb12def40e025cdf3eb31"
ELF = "044c2e375ece1121225419035417cc9b36446039a4d24a0957730eb78afa04e0"
ORIGINAL = [392,393,394,399,401,403,404,409,411,647,648]
NO_REVOKE = [373,374,375,377,381,383,385,387,389,647,648]
REFINED = [325,327,330,332,334,336,343,345,346,615,616]
PRINT = [325,326,327,329,333,335,337,339,341,615,616]


class Layout(NamedTuple):
    states: int
    fault: int
    drain: int
    motion: int
    scan: int
    snapshot: int


ORIGINAL_LAYOUT = Layout(105885, 0x2ca50, 0x2c6d0, 0x2c67e, 0x1ba56, 0x1db7c)


def reprice(ins, contexts, cost, snapshot, prices, target):
    """Price complete masked callees child-first, preserving EEPROM stalls.

    In a snapshot count the actual calls, not just reads of TOV3. Every
    other data branch remains unconstrained. Only follow connected paths.
    """
    from pwm_sample_state import edge_cycles

    sync, = set(contexts[snapshot]["calls"].values())
    assert len(contexts[snapshot]["calls"]) == 3 and not contexts[sync]["calls"]
    exact = {}
    for key, old in prices.items():
        if old == 1:  # Existing placeholder for an excluded masked callee.
            exact[key] = old
            continue
        ctx = contexts[key]
        g = ctx["graph"]
        table = {}
        for u in reversed(list(nx.topological_sort(g))):
            pc = u[0][0]
            child = ctx["calls"].get(u)
            extra = exact[child] if child else 0
            consumes = int(child == sync)
            assert not consumes or key == snapshot
            for k in (0, 1):
                if k < consumes:
                    continue
                if not g[u]:
                    table[u,k] = cost(ins[pc][1]) + extra
                    continue
                tails = [edge_cycles(ins, cost, target, u[0], v[0]) + table[v,k-consumes]
                         for v in g[u] if (v,k-consumes) in table]
                if tails:
                    table[u,k] = extra + max(tails)
        exact[key] = table[ctx["entry"],1]
        assert 0 < exact[key] <= old
        if key == snapshot:
            assert table[ctx["entry"],0] == 47
    assert (prices[sync], exact[sync], prices[snapshot], exact[snapshot]) == (164,137,229,187)
    print("MASKED_CALLEES", "sync", 164, 137, "snapshot", 229, 187, flush=True)
    return exact


def order(edges, blocked):
    """Only edges between masked states need topological ordering."""
    incoming = [0]*len(edges)
    for i, children in enumerate(edges):
        if blocked[i]:
            for j in children:
                if blocked[j]:
                    incoming[j] += 1
    pending = deque(i for i, flag in enumerate(blocked) if flag and not incoming[i])
    reverse = []
    while pending:
        i = pending.popleft()
        reverse.append(i)
        for j in edges[i]:
            if blocked[j]:
                incoming[j] -= 1
                if not incoming[j]:
                    pending.append(j)
    assert len(reverse) == sum(blocked)
    return [i for i, flag in enumerate(blocked) if not flag], reverse[::-1]


def measure(edges, blocked, charge, active, ins, cost, prices, exact, target, limit, layout):
    """Keep the original return relaxation, contexts, in-flight and I delays."""
    from pwm_sample_state import edge_cycles

    stop = {layout.fault: "Printer::revokeHeaterOutputsLocked(", layout.drain: "ExtrusionOutput::drain("}
    extra = {layout.motion: "StepExecutor::queuedMotionMoving(", layout.scan: "PrintLine::runScanMove("}
    nodes = [(s[0][0], v["calls"].get(s)) for v in active.values() for s in v["graph"]]
    assert len(nodes) == len(edges) == layout.states and limit == 10
    opened, masked = order(edges, blocked)
    old, new = [], []
    found = set()
    for i, (pc, child) in enumerate(nodes):
        _, opcode, arg = ins[pc]
        nominal = cost(opcode)
        assert charge[i] == nominal + prices.get(child, 0)
        if pc in stop | extra:
            assert blocked[i] and opcode == "call" and (stop | extra)[pc] in arg
            assert child in prices and child[0] == target(arg)
            if pc in stop:
                assert stop[pc] in mask_windows.STOP and prices[child] == 1
            found.add(pc)
        body = exact.get(child, 0)
        alternatives = []
        for j in edges[i]:
            step = edge_cycles(ins, cost, target, (pc,), (nodes[j][0],))
            assert 0 < step <= nominal
            alternatives.append((j, step + body))
        old.append([(j, charge[i]) for j in edges[i]] or [(None,charge[i])])
        new.append(alternatives or [(None, nominal + body)])
    assert found == set(stop) | set(extra)

    def evaluate(graph, cuts, expected, starts, required):
        # A forbidden CALL cannot connect a prefix with its continuation.
        # Keep *both* fragments as legal arbitrary cuts, an overapproximation.
        removed = {i for i,(pc, _) in enumerate(nodes) if pc in cuts}
        history, curve = [], []
        for k in range(limit+1):
            values = [0]*len(nodes)
            for work, tails in ((opened if k else (), history[-1] if k else None),
                                (masked, values)):
                for i in work:
                    if i not in removed:
                        values[i] = max(w + (tails[j] if j is not None else 0) for j,w in graph[i])
            history.append(values)
            curve.append(max(values))
        assert curve == expected, curve
        # Recover an actual maximizing graph walk at k=3. This need not be
        # a feasible machine-data state or an actual combination of IRQs.
        k = 3
        winners = {nodes[i][0] for i,v in enumerate(history[k]) if v == curve[k]}
        assert winners == starts, winners
        i = history[k].index(curve[k])
        walk = []
        while i is not None and history[k][i]:
            pc, child = nodes[i]
            n = k - int(not blocked[i])
            assert n >= 0
            j, w = next((j,w) for j,w in graph[i]
                        if w + (history[n][j] if j is not None else 0) == history[k][i])
            walk.append((pc, w, bool(blocked[i]), child))
            i, k = j, n
        assert sum(w for _,w,_,_ in walk) == curve[3]
        assert required <= {p for p,_,_,_ in walk}
        assert sum(not b for _,_,b,_ in walk) <= 3
        print("SHORT_CURVE", curve, "k3", hex(walk[0][0]), hex(walk[-1][0]),
              "masked", sum(w for _,w,b,_ in walk if b),
              "open", [(hex(p),w) for p,w,b,_ in walk if not b],
              "calls", [(hex(p),w) for p,w,_,child in walk if child], flush=True)

    fault, snapshot = layout.fault, layout.snapshot
    evaluate(old, {}, ORIGINAL, {fault - 36}, {fault, fault + 4, fault + 8})
    evaluate(old, {fault}, NO_REVOKE, {snapshot - 92}, {snapshot})
    evaluate(new, stop, REFINED, {layout.motion - 18}, {layout.motion})
    evaluate(new, stop | extra, PRINT, {snapshot - 92}, {snapshot})


def foreground(z, root, layout=ORIGINAL_LAYOUT):
    tools = root / "tools"
    path = tools / "task0034"
    sys.path[:0] = [str(path), str(tools/"task0032")]
    import advance_service as advance

    irq, ctx, mask = [runpy.run_path(str(path/name)) for name in
                      ("irq-mask-cfg.py","contextual-stack-diagnostic.py","foreground-irq-masks.py")]
    priced(z, BOARD, irq, ctx, mask, advance, windows={}, layout=layout)


def priced(z, board, irq, ctx, mask, advance, *, windows, layout):
    """Observe the original foreground analysis in a shared timing pass."""
    assert board == BOARD
    original = mask_windows.foreground
    reports = []

    def observe(ins, labels, contexts, cost, closed, snapshot, cumulative):
        def collect(ops, active, charged, prices, limit):
            assert ops is ins and charged is cost
            if len(reports) != 3:
                result = cumulative(ops, active, charged, prices, limit)
            else:
                precise = reprice(ins, contexts, cost, snapshot, prices, irq["target"])
                bounds = cumulative.__globals__["bounds"]

                def check(edges, blocked, charge, n):
                    base = bounds(edges, blocked, charge, n)
                    assert base == ORIGINAL
                    measure(edges, blocked, charge, active, ins, cost, prices, precise, irq["target"], n, layout)
                    return base

                with patch.dict(cumulative.__globals__, bounds=check):
                    result = cumulative(ops, active, charged, prices, limit)
            reports.append(result["maxForegroundClocksByOpenInstructionCount"])
            return result
        return original(ins, labels, contexts, cost, closed, snapshot, collect)

    with patch.object(mask_windows, "foreground", observe):
        result = timing.price(z, board, irq, ctx, mask, advance, windows=windows)
    assert len(reports) == 4 and reports[3] is windows["short_one"] and reports[3] == ORIGINAL
    return result


def prefixes():
    # Conditional inputs from intergate.entry and joint_prefix.check.
    active = [172,173,174,349,432,434,436]
    idle = [172,173,174,237,239,859,861]
    both = [max(a,b) for a,b in zip(active,idle,strict=True)]
    rates = dict(A=262,B=588,O=87,R=86)
    for curve, cap, first, end in ((ORIGINAL,588,1279,2535),(NO_REVOKE,610,1257,2516),
                                   (REFINED,655,1212,2470),(PRINT,658,1209,2468)):
        g = curve[1:8]
        def check(b):
            costs = dict(rates,B=b)
            envelope = joint_prefix.envelope(g,both,costs,late=1)
            oracle = joint_prefix.independent(g,(active,idle),costs,late=1)
            if envelope is not None:
                assert oracle is not None
                assert len(oracle) <= len(envelope)
                assert all(x<=y for x,(y,_) in zip(oracle,envelope))
            return envelope, oracle
        assert check(cap)[0][0][0] == 1279
        assert check(cap+1) == (None,None)
        row, oracle = check(588)
        assert row[0][0] == first and row[-1][1] == end < 4*640
        print("SHORT_PREFIX", "capB", cap, "reads/returns", row, "fixedSplitReads", oracle,
              "releaseProof=False", flush=True)


def main(root, archive):
    with archive.open("rb") as f:
        assert file_digest(f,"sha256").hexdigest() == ARCHIVE
    with ZipFile(archive) as z:
        summary = json.loads(z.read("summary.json"))
        assert not summary["failures"] and summary["sha"] == COMMIT
        assert sha256(z.read(BOARD+"/build/Repetier.ino.elf")).hexdigest() == ELF
        foreground(z, root)
    prefixes()


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*map(lambda x:Path(x).resolve(),sys.argv[1:]))
