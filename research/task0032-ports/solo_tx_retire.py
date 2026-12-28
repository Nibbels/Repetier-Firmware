"""X44 #2995, nested TX in the running queue. As for solo_tx_foreground."""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

import solo_tx_foreground as foreground

axes = foreground.axes
adc, queue, slots = axes.adc, axes.queue, axes.slots


def refine(g, start, ins, irq, rows, offsets, general, gate):
    from pwm_sample_state import edge_cycles

    view = nx.subgraph_view(g, filter_edge=lambda u, v: adc.MOVING.get(u[0], v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view, start) | {start}))
    sites = {u for u in h if u[-1] and u[0] != 0xe7ba and
             any(ins[v[0]][1] != "sei" for v in h.pred[u])}
    assert {u[0] for u in sites} == set(rows)
    assert {u[1] for u in sites if u[0] == 0x28454} == {
        (0xe8d0, 0x31468), (0xe8d0, 0x2d0ae, 0x2ca52),
        (0xe8d0, 0x2d194, 0x2ca52), (0xe8d0, 0x2d23a, 0x2ca52)}
    # Older, valid bounds from the axis proof are kept where tighter.
    def limits(retire):
        return queue.edges.prefixes(g, ins, irq, general, gate,
                                    refine=partial(queue.extend, adc.MOVING, retire=retire),
                                    origins=sites)
    base = limits(False)
    tuned = limits(True)
    assert sum(tuned[p] != base[p] for p in rows) == 7
    assert base[0x28454] == (854, 860, 866, 1031, 1114, 1541, 1547)
    assert tuned[0x28454] == (740, 746, 752, 917, 1000, 1427, 1433)
    assert tuned[0x2ca4e] == (5, 464, 470, 476, 641, 724, 1151)
    result = {p: tuple(map(min, zip(times, tuned[p], strict=True)))
              for p, times in rows.items() if tuned[p] != times}
    yield "retire", result, (1772, 685, 426, 2982, 2017)

    # Transfer the previously checked retry implication only to
    # histories that actually ran one of the two retry entries.
    retry = {u for u in h if u[0] in slots.z.RETRY}
    again = slots.z.through_retry(h, retry)
    test, = (u for u in again if u[0] == slots.z.TEST)
    other, = (v for v in again[test] if v[0] == 0x30fc0)
    again.remove_edge(test, other)
    blocked = irq["admission_blocked_states"](g, ins)
    reverse = list(reversed(list(nx.topological_sort(g.subgraph(blocked)))))
    entries, forced = queue.edges.implications(g, ins, irq, reverse)
    queue.extend(adc.MOVING, g, ins, irq, reverse, entries, forced, retire=True)
    costs = {(u, v): edge_cycles(ins, irq["cost"], irq["target"], u, v) for u, v in h.edges}
    h.remove_nodes_from(retry)
    curves = [slots.price(t, 0x2d216, costs, blocked, reverse, entries, forced)
              for t in (again, h)]
    assert curves == [(571, 577, 583, 748, 831, 1258, 1264),
                      (839, 850, 851, 853, 855, 1150, 1156)]
    split = tuple(map(max, zip(*curves, strict=True)))
    # This variant alone assumes the e7a8 movement conditions also for
    # TX at its immediately preceding NOP.
    u, = (s for s in sites if s[0] == 0xe7a6)
    v, = h[u]
    assert v[0] == slots.FIRST and v not in blocked and costs[u, v] == 1
    assert axes.op(ins, u[0]) == ("nop", "")
    prior = (1,) + tuple(x+1 for x in rows[slots.FIRST][:-1])
    yield "retry_and_nop", result | {0x2d216: split, 0xe7a6: prior}, (1398, 675, 318, 2613, 1643)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit(__doc__)
    foreground.run(*(Path(x).resolve() for x in sys.argv[1:]), refine=refine)
