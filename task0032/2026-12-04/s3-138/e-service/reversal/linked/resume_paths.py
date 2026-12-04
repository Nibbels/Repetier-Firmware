"""Linked paths until interrupt admission re-opens or Timer1 returns."""
import networkx as nx


def path_limits(graph, instructions, blocked, cost, gate):
    # The existing exact-image inventory proves that these four masks are
    # acyclic. A new masked loop must be reviewed before using this bound.
    def charge(state):
        return cost(instructions[state[0]][1])

    through_open = {}
    through_return = {}

    def endpoints(state):
        successors = list(graph.successors(state))
        if not successors:
            assert instructions[state[0]][1] == 'reti'
            return None, charge(state)
        opening = [0 for nxt in successors if nxt not in blocked]
        opening.extend(through_open[nxt] for nxt in successors if nxt in through_open)
        returns = [through_return[nxt] for nxt in successors if nxt in through_return]
        assert opening or returns
        return (charge(state) + max(opening) if opening else None,
                charge(state) + max(returns) if returns else None)

    for state in reversed(list(nx.topological_sort(graph.subgraph(blocked)))):
        opened, returned = endpoints(state)
        if opened is not None:
            through_open[state] = opened
        if returned is not None:
            through_return[state] = returned

    def limits(states):
        # Include the full initial instruction, even if flag visibility occurs
        # in its last cycle or interrupts would already be selectable.
        costs = [endpoints(state) for state in states]
        return dict(states=len(costs),
                    toOpen=max(a for a, b in costs if a is not None),
                    toReti=max(b for a, b in costs if b is not None))

    gate_start = int(gate['gateEntry'], 16)
    gate_cli = int(gate['gateInstructions'][-1], 16)
    gate_states = [s for s in graph if s[0] == gate_start]
    assert gate_states
    after_gate = set(gate_states)
    for state in gate_states:
        after_gate.update(nx.descendants(graph, state))
    # A saved SREG restore may or may not incur a one-instruction delay.
    # Only exclude an I=1 state when all incoming instructions are SEI.
    resumable = {s for s in graph if s[-1] and
                 any(instructions[p[0]][1] != 'sei' for p in graph.predecessors(s))}
    assert resumable <= after_gate
    non_e = {s for s in resumable if s[0] != gate_cli}
    assert resumable - non_e
    return dict(maskedStates=len(blocked), afterGate=limits(after_gate),
                afterE=limits(resumable), afterLower=limits(non_e))
