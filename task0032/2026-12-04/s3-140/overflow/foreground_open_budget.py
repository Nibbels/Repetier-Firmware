"""Total foreground CPU cycles with at most k executed interrupt-admissible instructions."""
import argparse
from collections import defaultdict, deque
import hashlib
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

import networkx as nx


def bounds(edges, blocked, charge, limit):
    """Max-plus walk from any node to any node; masked-only cycles fail closed."""
    indegree = [0] * len(edges)
    for node, successors in enumerate(edges):
        if blocked[node]:
            for other in successors:
                if blocked[other]:
                    indegree[other] += 1
    ready = deque(i for i, state in enumerate(blocked) if state and not indegree[i])
    order = []
    while ready:
        node = ready.popleft()
        order.append(node)
        for other in edges[node]:
            if blocked[other]:
                indegree[other] -= 1
                if not indegree[other]:
                    ready.append(other)
    if len(order) != sum(blocked):
        raise ValueError("Unresolved masked-only cycle")
    order.reverse()
    opened = [i for i, state in enumerate(blocked) if not state]
    previous = [0] * len(edges)
    result = []
    for k in range(limit + 1):
        current = [0] * len(edges)
        if k:
            for node in opened:
                current[node] = charge[node] + max((previous[t] for t in edges[node]), default=0)
        for node in order:
            current[node] = charge[node] + max((current[t] for t in edges[node]), default=0)
        result.append(max(current))
        previous = current
    return result


def self_test():
    # Reopening costs an admissible instruction even on this tight loop.
    edges = [[1], [2], [3], [0]]
    closed = [False, True, False, True]
    assert bounds(edges, closed, [1, 4, 1, 4], 3) == [4, 9, 14, 19]
    edges[1].append(1)
    try:
        bounds(edges, closed, [1, 4, 1, 4], 3)
    except ValueError:
        return
    raise AssertionError("Masked self-loop was admitted")


def scan(source, archive, board, limit=15):
    directory = source / "tools/task0034"
    sys.path.insert(0, str(directory))
    fg = runpy.run_path(str(directory / "contextual-stack-diagnostic.py"))["fg"]
    masks = runpy.run_path(str(directory / "foreground-irq-masks.py"))
    irq = runpy.run_path(str(directory / "irq-mask-cfg.py"))
    with ZipFile(archive) as images:
        meta = json.loads(images.read("summary.json"))
        a73 = json.loads(images.read("a73-linked.json"))
        reference = a73["boards"][board]["foregroundMask"]
        elf = hashlib.sha256(images.read(board + "/build/Repetier.ino.elf")).hexdigest()
        assert a73["merge"] == meta["sha"] and elf == meta["targets"][board]["elf_sha256"]
        assert reference["maskedCalleesAllClosed"]
        assert reference["unresolvedContexts"] == reference["changedReturnIContexts"] == 0
        trace = {}
        frame = fg.inventory(images, board, True, trace)
        assert not frame["errors"]
        instructions, _, labels = fg.decode_linked(images.read(board + "/disassembly.txt").decode(), board)
        contexts = masks["discover"](instructions, trace, int(frame["main"], 16),
                                     irq["WRITES"], irq["NO_WRITE"])
        del trace
        terminal = masks["verify_terminal_reset"](board, instructions, labels,
            images.read(board + "/symbols.txt").decode(), fg.target, irq["cost"])
        assert terminal["requiredPrefix"] == reference["terminalHeaterOffProof"]["requiredPrefix"]
    assert len(contexts) == reference["contexts"]
    assert all(not context["unknown"] for context in contexts.values())
    rows = {(r["function"], r["entryI"]): r for r in reference["rows"]}
    starts = {}
    total = 0
    for key, context in contexts.items():
        graph, _ = masks["classify_graph"](context["graph"], context["calls"], context["entry"], terminal)
        context["graph"] = graph
        indices = {state: i for i, state in enumerate(graph, total)}
        context["indices"] = indices
        starts[key] = indices[context["entry"]]
        total += len(graph)
    assert total == reference["states"]
    edges = [[] for _ in range(total)]
    closed = bytearray(total)
    charge = [0] * total
    returns = defaultdict(set)
    resumes = defaultdict(set)
    while contexts:
        key, context = contexts.popitem()
        graph = context["graph"]
        indices = context["indices"]
        for state in graph:
            node = indices[state]
            op = instructions[state[0][0]][1]
            charge[node] = irq["cost"](op)
            closed[node] = masks["blocked"](state)
            if op == "ret" and state[1]:
                returns[key].add(node)
            child = context["calls"].get(state)
            if child and state[1]:
                assert child[1] == 1
                edges[node].append(starts[child])
                resumes[child].update(indices[target] for target in graph.successors(state))
            else:
                if child:
                    # A fully masked callee is included in its actual caller.
                    # A release during its execution is covered by its whole charge.
                    assert child[1] == 0
                    cycles = rows[labels[child[0]] + "+0x0", 0]["fullyMaskedAcyclicCalleeCycles"]
                    assert isinstance(cycles, int) and cycles > 0
                    charge[node] += cycles
                edges[node].extend(indices[target] for target in graph.successors(state))
    # Include every return into a caller of the same entry context; mismatched
    # stack choices overapproximate real paths and cannot lower the bound.
    for child, ends in returns.items():
        for end in ends:
            edges[end].extend(resumes[child])
    result = bounds(edges, closed, charge, limit)
    assert result[0] == reference["largestClosedLocalCycles"]
    return dict(candidateSha=meta["sha"], board=board, elfSha256=elf, states=total,
                edges=sum(map(len, edges)), blockedStates=sum(closed),
                maxForegroundClocksByOpenInstructionCount=result, releaseProof=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("archive", type=Path)
    parser.add_argument("board")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    self_test()
    result = scan(args.source, args.archive, args.board)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(result, flush=True)
