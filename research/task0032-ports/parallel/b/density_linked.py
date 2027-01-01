"""X44 #3000 / #1436. Lower Timer1 work through a productive slot, plus mixed G1."""
from hashlib import sha256
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

from . import images, planned
from .density import MIXED


def credit(g, start, ins, irq):
    """Same two costs per closed run as joint.step_capacity_clip, all axes free."""
    blocked = irq['admission_blocked_states'](g, ins)
    end, = (u for u in g if not g[u])
    first, = (u for u in g if u[0] == 0xe7a4)
    assert end[0] == 0xe6a2 and ins[end[0]][1] == 'reti'
    assert first not in blocked and ins[first[0]][1] == 'nop'
    cut = {u for u in g if u[0] == 0x2d94a}
    assert cut and not cut & nx.descendants(nx.restricted_view(g, [first], []), start)
    assert ins[0x2d94a][1] == 'ldd'
    # Even on the unfiltered graph, at most one productive slot per invocation.
    seen, todo = set(), [v for u in cut for v in g[u]]
    while todo:
        u = todo.pop()
        if u not in seen:
            seen.add(u)
            todo.extend(g[u])
    assert not cut & seen

    def cycles(u, v, _=None):
        width, name, arg = ins[u[0]]
        after = u[0] + width
        if name.startswith('br'):
            assert v[0] in (after, irq['target'](arg))
            return 1 if after == v[0] else 2
        if name in irq['SKIP']:
            assert v[0] in (after, after + ins[after][0])
            return 1 + (v[0]-after)//2
        return irq['cost'](name)

    prefix = nx.shortest_path_length(g, start, first, weight=cycles)
    assert prefix == 118
    gap = 216
    # Active E axis, Advance, no inhibits/faults/overtravel, no brake.
    # No filter on X/Y/Z, slot end, ECMP, counter phase or sender activity.
    gates = {0x2dc8e:0x2dc92, 0x2dc96:0x2dc9a, 0x2dc9e:0x2dca0, 0x2d332:0x2d336,
             0x2d33a:0x2d33e, 0x2d342:0x2d346, 0x2d34a:0x2d34e, 0x3151e:0x31520,
             0x3152a:0x3152c, 0x31544:0x31546, 0x2dc10:0x2dc14, 0x312b8:0x312ba,
             0x312be:0x312c2, 0x312ce:0x312d2, 0x312d6:0x312da, 0x312de:0x312e2,
             0x2d9b6:0x2d9ba, 0x2d98a:0x2d98e}
    assert gates.items() <= {(u[0], v[0]) for u, v in g.edges}
    h = nx.DiGraph()
    for u, v in g.edges:
        if gates.get(u[0], v[0]) != v[0]:
            continue
        h.add_edge((u, False), (v, False), cost=cycles(u, v))
        if u in blocked or v in blocked:
            h.add_edge((u, u in blocked), (v, v in blocked), cost=0 if v in blocked else gap)
    h.add_edge((end, False), 'done', cost=5)
    h.add_edge((end, True), 'done', cost=gap-prefix)
    head = nx.single_source_dijkstra_path_length(h, (first, False), weight='cost')
    tail = nx.single_source_dijkstra_path_length(h.reverse(copy=False), 'done', weight='cost')
    best = prefix + min(head[u] + tail[u] for u in head.keys() & tail.keys()
                        if u != 'done' and u[0] in cut)
    assert best == 801
    return best


def measure(root, archive):
    tools = root / 'tools/task0034'
    names = ('irq-mask-cfg', 'timer1_exclusion', 'avr_constant', 'system_register_sites',
             'pwm_event_cost')
    stamp = b''.join(sha256((tools / (s+'.py')).read_bytes()).digest() for s in names)
    assert sha256(stamp).hexdigest() == '6b1bc44db2a325c285866c459998265fb72236a9e162e0af550b9cea68b08add'
    sys.path.insert(0, str(tools))
    irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
    results = []

    def observe(g, start, ins):
        result = irq['timer1_exclusion'](g, start, ins)
        results.append(credit(g, start, ins, irq))
        return result

    with ZipFile(archive) as z, patch.dict(irq['inventory'].__globals__, timer1_exclusion=observe):
        vectors = irq['inventory'](z, 'RF2000-X44')
    assert results == [801]
    assert vectors[17]['acyclicAdmissionMaskedBodyCycles'] == 1378
    assert vectors[21]['ownCpuBodyCycles'] + 10 == 262
    return results[0]


def profile(root, img):
    c = planned.start(planned.seed(img, root), (10, 10, .2), 0, 0, 70)
    moves = [('X', 10.5, 1/16), ('Y', 10.5, 1/8), ('', 0, -1/8), ('X', 10.75, -1/8),
             ('', 0, 1/8), ('X', 11.25, 3/16), ('Y', 11, 1/4)]
    entries = [planned.command(c, i, *line) for i, line in enumerate(moves, 15)]
    rows = []
    for a in entries:
        e = c.get(a + 16, 4)
        rows.append((c.get(a + 60, 4), e if c.get(a + 3) & 8 else -e,
                     c.get(a + 52, 2), c.get(a + 58, 2)))
    assert tuple(rows) == MIXED
    assert [c.get(a+48, 4) for a in entries] == [228570, 228570, 1680000, 228570,
                                                1680000, 228570, 228570]
    assert [(c.get(a+54, 2), c.get(a+56, 2)) for a in entries] == (
        [(0, 0)] * 5 + [(0, 987), (987, 0)])
    return rows


if __name__ == '__main__':
    if len(sys.argv) != 4 or not __debug__:
        raise SystemExit('Use -m parallel.b.density_linked SOURCE 3000.zip 1436.zip with assertions')
    root = Path(sys.argv[1]).resolve()
    for n, path in zip((3000, 1436), sys.argv[2:], strict=True):
        image = images.load(path, n)
        print(n, profile(root, image), flush=True)
        print(n, 'slot floor', measure(root, path), 'releaseProof=False', flush=True)
