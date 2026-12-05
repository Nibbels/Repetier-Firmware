"""Cumulative foreground charge from the already closed SREG-state graph.

This is conditional on valid ABI/object ownership and on a nonterminal
epoch. It bounds own CPU time, not an ISR arrival count or release proof.
The terminal suffix is classified by the caller's existing A73 analysis.
"""
from collections import defaultdict, deque

# Diagnostic instruction-count domain, not a firmware admission setting.
OPEN_INSTRUCTION_LIMIT = 63

def path_bounds(edges, blocked, charge, limit, *, root=None, return_only=False):
    """At most k admissible instructions, with optional fixed path ends.

    Start anywhere or at root. In return_only mode the path must reach
    and execute a graph sink; the caller checks that all sinks are RETI.
    An unreachable endpoint is None, never a zero-cost complete vector.
    Masked-only cycles still fail closed.
    """
    assert root is None or 0 <= root < len(edges)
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
    unavailable = -1 if return_only else 0
    previous = [unavailable] * len(edges)
    result, from_root = [], []

    def step(node, after):
        # A sink has no further required work. In the arbitrary-end
        # recurrence a zero successor is also a legal early stop.
        tail = max((after[t] for t in edges[node]), default=0)
        return charge[node] + tail if tail >= 0 else -1

    for k in range(limit + 1):
        current = [unavailable] * len(edges)
        if k:
            for node in opened:
                current[node] = step(node, previous)
        for node in order:
            current[node] = step(node, current)
        maximum = max(current)
        result.append(maximum if maximum >= 0 else None)
        if root is not None:
            value = current[root]
            from_root.append(value if value >= 0 else None)
        previous = current
    return result, from_root


def bounds(edges, blocked, charge, limit):
    """Max-plus walk from any node to any node."""
    return path_bounds(edges, blocked, charge, limit)[0]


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
        expected = [max(walk(i, k) for i in range(n)) for k in range(6)]
        assert bounds(graph, mask, cost, 5) == expected
        assert path_bounds(graph, mask, cost, 5, root=0) == (
            expected, [walk(0, k) for k in range(6)])

        # Independent recursive oracle with a mandatory terminal sink.
        # In particular, a path blocked by the credit limit is not a
        # zero-length successful return.
        @lru_cache(None)
        def returning(i, k):
            if not mask[i]:
                if not k:
                    return None
                k -= 1
            if not graph[i]:
                return cost[i]
            values = [returning(j, k) for j in graph[i]]
            valid = [v for v in values if v is not None]
            return cost[i]+max(valid) if valid else None
        suffix = [max((v for i in range(n) if (v := returning(i, k)) is not None),
                      default=None) for k in range(6)]
        assert path_bounds(graph, mask, cost, 5, root=0, return_only=True) == (
            suffix, [returning(0, k) for k in range(6)])

    # A complete invocation must cross an open instruction, unlike
    # either endpoint fragment. Two-credit and unreachable controls.
    edges, mask, cost = [[1], [2], []], [True, False, True], [4, 2, 7]
    assert path_bounds(edges, mask, cost, 2, root=0) == ([7, 13, 13], [4, 13, 13])
    assert path_bounds(edges, mask, cost, 2, root=0, return_only=True) == (
        [7, 13, 13], [None, 13, 13])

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

def cumulative_vector(ins, graph, blocked, cost, *, root, limit=OPEN_INSTRUCTION_LIMIT):
    """Own-cycle charge on actual interprocedural vector intervals.

    Arbitrary fragment, entry prefix, return suffix and complete vector.
    Return-stack/SREG contexts remain in the graph, with no new edges.
    Entry hardware cycles are charged separately by the caller.
    """
    assert blocked <= set(graph) and root in graph
    assert all(ins[s[0]][1] == "reti" for s in graph if graph.out_degree(s) == 0)
    index = {state: i for i, state in enumerate(graph)}
    edges = [[index[t] for t in graph.successors(s)] for s in index]
    closed = [s in blocked for s in index]
    charge = [cost(ins[s[0]][1]) for s in index]
    values, prefix = path_bounds(edges, closed, charge, limit, root=index[root])
    suffix, complete = path_bounds(edges, closed, charge, limit,
                                   root=index[root], return_only=True)
    for curve in (values, prefix, suffix, complete):
        assert all(a is None or (b is not None and a <= b)
                   for a, b in zip(curve, curve[1:]))
        assert all(a is None or a <= b for a, b in zip(curve, values))
    assert all(c is None or (p is not None and r is not None and c <= min(p, r))
               for c, p, r in zip(complete, prefix, suffix))
    return dict(states=len(index), blockedStates=sum(closed),
                maxOwnClocksByOpenInstructionCount=values,
                endpointPathClocks=dict(entryPrefix=prefix, returnSuffix=suffix,
                                        completeInvocation=complete),
                excludesVectorEntry=True, releaseProof=False)


def complete_path_subgraph(graph, root, forbidden):
    """Keep only states on allowed walks from the real entry to real RETI.

    A landmark exclusion removes every context of that instruction.
    Dead ends introduced by removal are NOT successful returns. Preserve
    all cycles and all surviving edges, with no pruning of data branches.
    """
    assert root in graph and set(forbidden) <= set(graph)
    terminals = {state for state in graph if graph.out_degree(state) == 0}
    allowed = graph.subgraph(set(graph)-set(forbidden))

    def closure(seeds, neighbors):
        seen = set(seeds)
        todo = list(seen)
        while todo:
            for other in neighbors(todo.pop()):
                if other not in seen:
                    seen.add(other)
                    todo.append(other)
        return seen

    if root not in allowed:
        raise ValueError("Excluded vector entry")
    reachable = closure([root], allowed.successors)
    returnable = closure(terminals & reachable, allowed.predecessors)
    result = allowed.subgraph(reachable & returnable)
    if root not in result:
        raise ValueError("No complete allowed vector path")
    assert all(state in terminals for state in result if result.out_degree(state) == 0)
    return result


def complete_path_self_test():
    """Independent reachability oracle, including loops and cut-created sinks."""
    import networkx as nx
    import random
    rng = random.Random(321540)
    for _ in range(300):
        n = rng.randrange(2, 9)
        graph = nx.DiGraph()
        graph.add_nodes_from(range(n))
        graph.add_edges_from((a,b) for a in range(n-1) for b in range(n)
                             if rng.randrange(4)==0)
        forbidden = {a for a in graph if rng.randrange(4)==0}
        allowed = set(graph)-forbidden
        ends = {a for a in allowed if graph.out_degree(a)==0}
        # Boolean transitive closure is independent of the two graph walks.
        reach = {(a,b): (a==b or graph.has_edge(a,b)) for a in allowed for b in allowed}
        for c in sorted(allowed):
            for a in allowed:
                for b in allowed:
                    reach[a,b] |= reach[a,c] and reach[c,b]
        expected = {a for a in allowed if 0 in allowed and reach[0,a]
                    and any(reach[a,b] for b in ends)}
        try:
            got = complete_path_subgraph(graph,0,forbidden)
        except ValueError:
            assert not expected
        else:
            assert expected == set(got)
            assert set(got.edges)=={(a,b) for a,b in graph.edges if a in expected and b in expected}
    # Removing a forbidden instruction must not retain its costly prefix
    # or detached suffix as arbitrary fragments of a completing vector.
    g = nx.DiGraph([(0,1),(1,2),(2,3),(3,4),(0,5),(5,4)])
    assert set(complete_path_subgraph(g,0,{2})) == {0,4,5}


def settled_queue_cumulative(ins, graph, blocked, cost, *, root, landmarks, unrestricted):
    """Separate diagnostic curves for the already reviewed X/XY work classes.

    These curves have an explicit whole-invocation landmark-exclusion
    premise. They are NOT valid for arbitrary motion, a changed owner,
    terminal interruption, cold activation or any transition.
    Source epoch admission remains the consumer's obligation.
    """
    complete_path_self_test()
    base = {"queueExecutor","queueEnergyPlan","correctionDeadline","advanceLead","correctionService"}
    result = {}
    for axis, allowed in (("X",base),("XY",base | {"queueNominalY"})):
        assert allowed <= set(landmarks)
        forbidden_pcs = {int(pc,16) for tag,pcs in landmarks.items() if tag not in allowed for pc in pcs}
        forbidden = {state for state in graph if state[0] in forbidden_pcs}
        assert {state[0] for state in forbidden} == forbidden_pcs
        restricted = complete_path_subgraph(graph,root,forbidden)
        curves = cumulative_vector(ins,restricted,blocked & set(restricted),cost,root=root)
        def check(new,old):
            assert len(new)==len(old)
            assert all(a is None or (b is not None and a<=b) for a,b in zip(new,old))
        check(curves["maxOwnClocksByOpenInstructionCount"],
              unrestricted["maxOwnClocksByOpenInstructionCount"])
        for key, values in curves["endpointPathClocks"].items():
            check(values,unrestricted["endpointPathClocks"][key])
        curves["allowedLinkedTags"] = sorted(allowed)
        curves["requiresCompleteInvocationsWithOnlyAllowedTags"] = True
        result[axis] = curves
    return result
