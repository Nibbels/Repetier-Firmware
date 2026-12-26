"""Foreground execution between RX admission opportunities, in CPU clocks."""

# Exclusions apply to the entire masked transaction touching either cut,
# including its already-executed part. Normal per-channel duty stays in.
STOP = ("Printer::revokeHeaterOutputsLocked(", "HAL::revokeAllHeaters(", "ExtrusionOutput::drain(")
SHORT = (
    "HAL::setHeaterDuty(",
    "Commands::serviceStrainGauge(",
    "EepromZones::AvrDevice::service(",
    "PrintLine::runGuardedMoveTo(",
    "Commands::waitForMotion(",
)
LIMIT = 10


def foreground(ins, labels, contexts, cost, closed, snapshot, cumulative):
    """Reuse the closed foreground calling contexts and their original SREG states."""
    import networkx as nx

    (synchronize,) = set(contexts[snapshot]["calls"].values())
    assert labels[synchronize[0]].startswith("(anonymous namespace)::synchronizeHeaterSamples(")
    assert len(contexts[snapshot]["calls"]) == 3
    assert {k for k, v in contexts.items() if synchronize in v["calls"].values()} == {snapshot}
    assert all(not k[1] for k in closed)
    # A fully masked call is charged as part of its caller. A fragment
    # starting inside it can include that whole call, but must not cross
    # back to an arbitrary unrelated context. The caller itself is masked.
    active = {k: v for k, v in contexts.items() if k not in closed}
    assert all(not c[1] for k in closed for c in contexts[k]["calls"].values())
    assert all((c in closed) == (not s[1]) for v in active.values() for s, c in v["calls"].items())

    def label(k):
        return labels.get(k[0], "")

    def limited(omit, wraps):
        seen = set()

        def excluded(k):
            hits = [tag for tag in omit if label(k).startswith(tag)]
            seen.update(hits)
            return bool(hits)

        # Reprice complete closed functions in the old child-first order.
        # Avoid simply subtracting a cost from a possibly different path.
        prices = {}
        for k in closed:
            v = contexts[k]
            g = v["graph"]
            d = {}
            for s in nx.topological_sort(g):
                c = v["calls"].get(s)
                t = prices[c] if c and c != synchronize else 0
                d[s] = max((d[p] for p in g.pred[s]), default=0) + cost(ins[s[0][0]][1]) + t
            bound = max(d.values())
            if k == snapshot:
                assert bound + 3 * prices[synchronize] >= closed[k]
                bound += wraps * prices[synchronize]
            prices[k] = 1 if excluded(k) else min(closed[k], bound)
        # For omitted enabled contexts retain the complete original graph
        # and call/return edges. Charge no masked callee of an omitted
        # context. Their invocation is outside the stated domain.
        reachable = {}
        for k, v in active.items():
            if excluded(k):
                calls = {s: c for s, c in v["calls"].items() if c not in closed}
                v = dict(v, calls=calls)
            reachable[k] = v
        assert seen == set(omit), seen
        return cumulative(ins, reachable, cost, prices, limit=LIMIT)[
            "maxForegroundClocksByOpenInstructionCount"
        ]

    return dict(
        regular=limited(STOP, 0),
        one=limited(STOP, 1),
        short=limited(STOP + SHORT, 0),
        short_one=limited(STOP + SHORT, 1),
    )
