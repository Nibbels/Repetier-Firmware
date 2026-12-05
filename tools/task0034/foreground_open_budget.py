"""Cumulative foreground charge from the already closed SREG-state graph.

This is conditional on valid ABI/object ownership and on a nonterminal
epoch. It bounds own CPU time, not an ISR arrival count or release proof.
The terminal suffix is classified by the caller's existing A73 analysis.
"""
from collections import defaultdict, deque

# Diagnostic instruction-count domain, not a firmware admission setting.
OPEN_INSTRUCTION_LIMIT = 63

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
    from functools import lru_cache
    import random
    edges = [[1], [2], [3], [0]]
    closed = [False, True, False, True]
    assert bounds(edges, closed, [1, 4, 1, 4], 3) == [4, 9, 14, 19]
    edges[1].append(1)
    try:
        bounds(edges, closed, [1, 4, 1, 4], 3)
    except ValueError:
        pass
    else:
        raise AssertionError("Masked self-loop was admitted")

    # Independent recursive path enumeration for small graphs. The blocked
    # subgraph is acyclic; open cycles consume an explicit instruction.
    rng = random.Random(321410)
    for _ in range(400):
        n = rng.randrange(1, 8)
        mask = [bool(rng.randrange(2)) for i in range(n)]
        cost = [rng.randrange(1, 10) for i in range(n)]
        graph = [[j for j in range(n) if rng.randrange(4) == 0
                  and (not (mask[i] and mask[j]) or i < j)]
                 for i in range(n)]
        @lru_cache(None)
        def walk(i, k):
            if not mask[i]:
                if not k:
                    return 0
                k -= 1
            return cost[i] + max([0] + [walk(j, k) for j in graph[i]])
        assert bounds(graph, mask, cost, 5) == [
            max(walk(i, k) for i in range(n)) for k in range(6)]

def cumulative(ins, contexts, cost, closed, limit=OPEN_INSTRUCTION_LIMIT):
    """Reuse the exact classified graphs and proven fully masked callees."""
    indices, starts = {}, {}
    total = 0
    for key, context in contexts.items():
        graph = context["graph"]
        assert not context["unknown"]
        assert all(i == key[1] for i in context["returns"])
        indices[key] = {state: i for i, state in enumerate(graph, total)}
        starts[key] = indices[key][context["entry"]]
        total += len(graph)
    edges = [[] for _ in range(total)]
    blocked = bytearray(total)
    charge = [0] * total
    returns, resumes = defaultdict(set), defaultdict(set)
    for key, context in contexts.items():
        graph, index = context["graph"], indices[key]
        for state in graph:
            node = index[state]
            op = ins[state[0][0]][1]
            charge[node] = cost(op)
            blocked[node] = not state[1] or state[2]
            if op == "ret" and state[1]:
                returns[key].add(node)
            child = context["calls"].get(state)
            if child and state[1]:
                assert child[1] == 1
                edges[node].append(starts[child])
                resumes[child].update(index[target] for target in graph.successors(state))
            else:
                if child:
                    assert child[1] == 0 and closed[child] > 0
                    charge[node] += closed[child]
                edges[node].extend(index[target] for target in graph.successors(state))
    # Returning to any caller of this same context is a conservative
    # relaxation, not an assertion that mismatched stacks can occur.
    for child, ends in returns.items():
        for end in ends:
            edges[end].extend(resumes[child])
    result = bounds(edges, blocked, charge, limit)
    return dict(states=total, edges=sum(map(len, edges)), blockedStates=sum(blocked),
                maxForegroundClocksByOpenInstructionCount=result, releaseProof=False)

def cumulative_vector(ins, graph, blocked, cost, limit=OPEN_INSTRUCTION_LIMIT):
    """Own-cycle charge on one actual interprocedural vector interval.

    Start and end at arbitrary reached states. Return-stack/SREG contexts
    remain in the graph; no new control-flow edges are introduced.
    Entry hardware cycles are charged separately by the caller.
    """
    assert blocked <= set(graph)
    index = {state: i for i, state in enumerate(graph)}
    edges = [[index[t] for t in graph.successors(s)] for s in index]
    closed = [s in blocked for s in index]
    charge = [cost(ins[s[0]][1]) for s in index]
    values = bounds(edges, closed, charge, limit)
    assert all(a <= b for a, b in zip(values, values[1:]))
    return dict(states=len(index), blockedStates=sum(closed),
                maxOwnClocksByOpenInstructionCount=values,
                excludesVectorEntry=True, releaseProof=False)
