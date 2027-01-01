"""Fresh E activation inside a productive, non-final queued slot on X44."""
from contextlib import redirect_stdout
from functools import partial
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

if __name__ == '__main__' and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from parallel.d import first_e

TOOLS = {
    'irq-mask-cfg': 'dfa3482acfc1f0b71446a759515f7cddaf0795065699e7f69aa8967aa0c49f56',
    'timer1_exclusion': 'd6cd9f4257bbe8b70e9a74eb76cf8d92278fb2c472e0a52b42c28b22c0dda292',
    'avr_constant': 'f62563528d0f320eb9148850551315219a27b4dabc66c68e532361f0f66f7b19',
    'system_register_sites': 'a3c7a7696f2ca962a366f0849fa96efbf4b48f193bd21486aa1002e316ec502e',
    'pwm_event_cost': 'f5a6e5e51744ba65cca7f7e2b6a6a9c9dea60696409881022751cd03c6966302',
    'pwm_sample_state': '0a5ffa827245b2f93fead184223799948a24439846b5c130b8127e7e181b1375',
}
SAMPLE, ARM, TX = 0x2ee12, 0x2ee72, 0xe802
CALLERS = {(0xe8d0, 0x2d45e): 'base', (0xe8d0, 0x2d4fe): 'extra',
           (0xe8d0, 0x2d9aa, 0x31318): 'lead'}
# Axes still active, positive remaining count, no brake request, positive
# next period and still positive count when armQueuedEnergy re-reads it.
INNER = {0x2d98a: 0x2d98e, 0x2d99e: 0x2d9a2, 0x2d9b6: 0x2d9ba,
         0x2d9d0: 0x2d9d2, 0x2ccb2: 0x2ccd8}


def graph(g, ins, blocked, irq):
    from pwm_sample_state import edge_cycles
    assert len(g) == 38254
    price = partial(edge_cycles, ins, irq['cost'], irq['target'])

    def low(u, v, _):
        # A branch with coincident targets also admits the untaken cost.
        n, op, arg = ins[u[0]]
        if op.startswith('br') and op != 'break' and irq['target'](arg) == u[0]+n:
            return 1
        return price(u, v)

    def inst(pc):
        return ins[pc][1], ins[pc][2].split(';')[0].strip().lower()

    assert [inst(p) for p in (SAMPLE, 0x2ee14, 0x2ee18, 0x2ee2c, 0x2ee6a, ARM, TX)] == [
        ('in', 'r18, 0x26'), ('in', 'r24, 0x27'), ('cpi', 'r24, 0x02'),
        ('ldi', 'r24, 0x02'), ('out', '0x27, r24'), ('sts', '0x006e, r19'), ('cli', '')]
    assert [ins[p][1] for p in INNER] == ['brne', 'brlt', 'cpse', 'breq', 'brlt']
    assert [irq['target'](ins[p][2]) for p in (0x2d45a, 0x2d4fa, 0x2d9a6, 0x31314)] == [
        0x2edac, 0x2edac, 0x312a8, 0x2ee78]
    origins = {u for u in g if u[0] == SAMPLE and u[1] in CALLERS}
    assert len(origins) == 5 and origins <= blocked
    view = nx.subgraph_view(g, filter_edge=lambda u, v: INNER.get(u[0], v[0]) == v[0])
    reachable = set().union(*(nx.descendants(view, u) for u in origins))
    target, = (u for u in reachable-blocked if u[0] == TX)
    h = nx.DiGraph(view.subgraph((reachable | origins) & (nx.ancestors(view, target) | {target})))
    assert origins <= h.nodes and {u[0] for u in h} >= set(INNER)
    arming = {u for u in h if u[0] == ARM}
    assert {u[1] for u in arming} == set(CALLERS) and arming <= blocked
    # Every TCNT0 start probe goes through the enabling store. A later
    # invocation is not ruled out here: always apply the lemma to the last.
    cut = nx.restricted_view(h, arming, [])
    assert not origins & nx.ancestors(cut, target)
    rev = nx.single_source_dijkstra_path_length(h.reverse(copy=False), target,
                                               weight=lambda v, u, d: low(u, v, d))
    result = {name: sorted(rev[u] for u in origins if u[1] == stack)
              for stack, name in CALLERS.items()}
    assert result == dict(base=[352], extra=[363], lead=[235]*3)
    # e8f4, e8f6 and e802 are consecutive selection opportunities.
    assert inst(0xe8f4)[0] == 'brcs' and irq['target'](ins[0xe8f6][2]) == TX
    assert {p[0] for p in h.pred[target]} == {0xe8f6}
    jump, = h.pred[target]
    assert {p[0] for p in h.pred[jump]} == {0xe8f4}
    assert rev[jump] == 2 and all(rev[p] == 3 for p in h.pred[jump])
    # Even on the shortest path from the vector target a newly
    # programmed compare cannot win before the enabling STS ends.
    root = next(iter(g))
    assert root[0] == 0xe5ba and irq['target'](ins[17*4][2]) == root[0]
    dist = nx.single_source_dijkstra_path_length(g, root, weight=low)
    earliest = {name: min(dist[u] for u in arming if u[1] == stack)+irq['cost']('sts')
                for stack, name in CALLERS.items()}
    assert earliest == dict(base=458, extra=527, lead=529)
    probe = {name: min(dist[u] for u in origins if u[1] == stack)
             for stack, name in CALLERS.items()}
    assert probe == dict(base=449, extra=518, lead=520)
    return dict(toTX=result, earliestA=earliest, earliestProbe=probe)


def linked(irq, path):
    saved = irq['admission_blocked_states']
    vectors, checks = [], []

    def observe(g, ins):
        blocked = saved(g, ins)
        vector = irq['VECTORS'][len(vectors)]
        vectors.append(vector)
        if vector == 17:
            checks.append(graph(g, ins, blocked, irq))
        return blocked

    with ZipFile(path) as z, redirect_stdout(sys.stderr), patch.dict(
            irq['inventory'].__globals__, admission_blocked_states=observe):
        report = irq['inventory'](z, first_e.BOARD)
    assert tuple(vectors) == irq['VECTORS'] and report[17]['selfMask']
    assert all(not data['interruptOpenSites'] for v, data in report.items() if v != 17)
    result, = checks
    return result


def flag_bounds(old, remaining=0):
    """From the start of IN at 2ee12, counter sampled after one cycle."""
    if type(old) is not int or not 0 <= old <= 255 or remaining not in (0, 36, 40):
        raise ValueError('Unproved start')
    delta = old if old <= 1 else (remaining+1 if remaining else 2)
    return 2+64*delta, 1+64*(delta+1)


def active(a, grant, tx=84):
    """0xe802 x 0xe438, 10196 phases, future correction with open X."""
    if a not in (0, 145, 231) or grant not in (392, 516, 537) or tx not in (61, 74, 78, 84):
        raise ValueError('Unproved service')
    # wait_activereturn future row and grant_clock first four openings.
    first = tx+487+grant+a+2*int(a > 0)
    count = 2 if first+84+82 < 1280 else 3
    last = first + (count-1)*84
    deadline = max(1179, last+1)
    assert last < deadline <= 1532 and last+82 < count*640
    return dict(firstRead=first+33, strictFrom=max(1, first+33+1-1280),
                lastSelection=last, lastReturn=last+82, timer1=deadline,
                tcnt1=3000-deadline-4, basePlusCount=6002-deadline-4)


def fresh(prefix, grant):
    """Last start in this Timer1. Spacing from advance/spacing, I=36."""
    row = active(0, grant)
    need = row['lastSelection']+1
    spacing = {'pulse': 2544, 'turn': 2744}
    # Count four ticks uncertainty even though the path prefix omits
    # entry and vector jump. C limits all intervening nested service.
    next_a = {name: prefix+delay-row['tcnt1']-4 for name, delay in spacing.items()}
    if min(next_a.values()) < need:
        raise ValueError('Next COMPA may precede the last RX selection')
    return dict(**row, nextA=next_a)


def cold(links, grant):
    """Include 36/40 remaining at the last start (advance/interval). """
    row = active(0, grant)
    need = row['lastSelection']+1
    # Retained target: one waiting service before TX, autonomous follow-up.
    # Replaced target: the first match itself stays away until after RX2.
    result = {}
    for rest in (36, 40):
        assert max(flag_bounds(i, rest)[1] for i in (0, 1)) < 235
        retained = min(links['earliestA'].values()) + 2470 - need - 4
        first = min(flag_bounds(i, rest)[0] for i in range(2, 256))
        replaced = min(links['earliestProbe'].values()) + first - need - 4
        result[str(rest)] = {'retained': retained, 'replaced': replaced,
                             'tcnt1': min(retained, replaced, row['tcnt1'])}
    return result


def run(root, *paths):
    if not __debug__:
        raise ValueError('Enable assertions')
    first_e.bind(paths)
    tool = Path(root).resolve()/'tools/task0034'
    for name, pin in TOOLS.items():
        assert sha256((tool/(name+'.py')).read_bytes()).hexdigest() == pin
    sys.path.insert(0, str(tool))
    try:
        irq = runpy.run_path(str(tool/'irq-mask-cfg.py'))
        arduino, native = (linked(irq, path) for path in paths)
        for name in set(TOOLS)-{'irq-mask-cfg'}:
            assert Path(sys.modules[name].__file__).resolve() == tool/(name+'.py')
    finally:
        sys.path.pop(0)
    assert arduino == native
    due = max(flag_bounds(i)[1] for i in range(256))
    assert due == 193 < min(min(r) for r in arduino['toTX'].values())-3
    assert flag_bounds(2, 36)[1] > 352
    prefix = min(arduino['earliestA'].values())
    rows = {str(g): fresh(prefix, g) for g in (392, 516, 537)}
    fallback = {str(g): {str(a): active(a, g) for a in (145, 231)} for g in (392, 516)}
    waits = {str(g): cold(arduino, g) for g in (392, 516, 537)}
    return dict(images=[3000, 1436], own=arduino, flag=due, active=rows, fallback=fallback, cold=waits,
                conditional=True, firstGapOnly=True, runHistory=False, releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(run(*sys.argv[1:]), sort_keys=True))
