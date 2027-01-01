"""X44 #3000 / #1436. Bind the V1 TX ledger to both primary axes."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

import edge_floor
from joint import wait_xdrain as drain
from . import windows as w

pair = drain.pair
BOARD = drain.x.BOARD
CFG = '00d0e18bb2e4a2e1d07a43219397a3e399bb0115fb9cccd30fb8481be31e99ab'


def ledger(g, ins, irq, rise, address):
    """Check all contexts, including the first and last open boundaries."""
    openings = ['sbi'] + ['lds'] * 4 + ['add'] + ['adc'] * 3 + ['sts'] * 4 + ['cli']
    blocked = irq['admission_blocked_states'](g, ins)
    nodes = {u for u in g if u[0] == rise}
    assert len(nodes) == 3
    for u in nodes:
        assert not nx.descendants(g, u) & nodes
        for i, op in enumerate(openings):
            pc = u[0]
            assert u not in blocked and ins[pc][1] == op
            if op in ('lds', 'sts'):
                args = ins[pc][2].split(';')[0].strip().split(', ')
                assert int(args[op == 'lds'], 16) == address + (i - 1) % 4
            if op != 'cli':
                u, = g[u]
                assert u[0] == pc + ins[pc][0]
    assert sum(irq['cost'](op) for op in openings[:-1]) == w.SPAN
    return dict(contexts=len(nodes), rise=hex(rise), selections=len(openings))


def linked(root, arduino, native):
    # Reuse the qualified identities and decode ELF/HEX independently per build.
    tool = root / 'tools/task0034'
    stamp = b''.join(p.name.encode() + b'\0' + sha256(p.read_bytes()).digest()
                     for p in sorted(tool.glob('*.py')))
    assert sha256(stamp).hexdigest() == CFG and nx.__version__ == '3.4.2'
    files = drain.x.job.sense.sources(root)
    drain.x.anchors(files)
    drain.x.job.mesh.ordered(files, 'UsbSerial.cpp', 'static inline void armTransmit(',
                             'const uint8_t mask = UCSR0B;',
                             'if (!(mask & _BV(UDRIE0)) && tail != publishedHead)',
                             'UCSR0B = mask | _BV(UDRIE0);')
    drain.x.job.mesh.ordered(files, 'StepExecutor.cpp', 'Printer::startXStep(dir);',
                             'move->primaryAxis==X_AXIS) primaryAnchor=TCNT1;',
                             'Printer::startYStep(dir);',
                             'move->primaryAxis==Y_AXIS) primaryAnchor=TCNT1;')
    raw = pair.inventory.irq
    images = []
    for path, digest, member in zip((arduino, native), pair.DATE, pair.inventory.IMAGES, strict=True):
        with patch.object(raw, 'REV', pair.CURRENT):
            images.append(raw.image(path, (digest, *member)))
        with ZipFile(path) as archive:
            drain.live.vectors(root, archive)
    with patch.object(sys, 'path', [str(tool)] + sys.path):
        irq = runpy.run_path(str(tool / 'irq-mask-cfg.py'))
    results = []

    def inspect(graph, entry, ins):
        # The Timer1 graph includes paused, direct and rejected edges. Use
        # edge_floor's plain bound, independent of the E direction bitmap.
        plain, _, post = edge_floor.check(z, BOARD, irq, graph, entry, ins, triple=True)
        assert [1072 + x + y for x, y in zip(plain, post)] == list(w.GAP.values())
        sites = {u[0] for u in graph} | {4 * 17}
        for pc in sites:
            stop = pc + ins[pc][0]
            assert stop <= len(images[0]) and images[0][pc:stop] == images[1][pc:stop]
        assert len(graph) == 38254 and entry[0] == 0xe5ba
        results.append(dict(pcs=len(sites), X=ledger(graph, ins, irq, 0x2d65e, 0xa4e),
                            Y=ledger(graph, ins, irq, 0x2d79e, 0xa52)))
        return irq['timer1_exclusion'](graph, entry, ins)

    with ZipFile(arduino) as z, patch.dict(irq['inventory'].__globals__, timer1_exclusion=inspect):
        report = irq['inventory'](z, BOARD)
        assert all(not row['interruptOpenSites'] for v, row in report.items() if v != 17)
        assert report[17]['selfMask'] == json.loads(z.read('task0032/irq-cpu.json'))['boards'][BOARD]['17']['selfMask']
    graph, = results
    # Conditional on wait_xdrain's source rates and service hypotheses.
    assert w.FRAME == drain.FRAME == 640
    gates = [drain.gate(w.SPAN), drain.gate(w.SPAN, drain.LIGHT, 230)]
    assert all(r['excluded'] and sum(r['before']) == 13 for r in gates)
    assert all(drain.separation(gap, w.SPAN)['separated'] for gap in w.GAP.values())
    return dict(graph=graph, periods=w.GAP, serviceSlack=[r['margin'] for r in gates],
                source=pair.CURRENT, windows=w.check(), conditional=True, releaseProof=False)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 4:
        raise SystemExit('Use assertions. Supply c48c392c source, Arduino #3000 and native #1436.')
    print(json.dumps(linked(*(Path(arg).resolve() for arg in sys.argv[1:])), sort_keys=True))
