"""Planar queue on #2995, arbitrary ADC counter. Run after solo_adc_wrap.py."""
from hashlib import file_digest
import json
from pathlib import Path
import subprocess
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

import solo_tx_grid as grid
import solo_tx_queue as queue


def operation(ins,pc):
    return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()


def arms(g, ins, irq, points):
    first, = (u for u in g if u[0] == 0xe7a0)
    filtered = nx.subgraph_view(g,filter_edge=lambda u,v:queue.PRINT.get(u[0],v[0]) == v[0])
    reached = nx.descendants(filtered,first) | {first}
    live = filtered.subgraph(reached)
    stores = {u for u in reached if ins[u[0]][1] == 'sts' and
              operation(ins,u[0])[1].startswith('0x006e,')}
    assert {u[0] for u in stores} == {0x1ec6e,0x2ee72}
    stop = {u for u in stores if u[0] == 0x1ec6e}
    arm = stores-stop
    assert (len(reached),len(stop),len(arm)) == (30239,16,13)
    assert all(not nx.descendants(live,u).intersection(arm) for u in stop)

    # Walk back to the actual OCIE0A test on every arm path.
    guards = {0x2d454,0x2d4f4,0x2eea4}
    stack, seen = list(arm),set()
    while stack:
        u = stack.pop()
        if u in seen:
            continue
        seen.add(u)
        assert not u[-1]
        if u[0] in guards:
            continue
        assert live.in_degree(u)
        stack.extend(live.pred[u])
    assert len(seen) == 1040 and nx.is_directed_acyclic_graph(live.subgraph(seen))
    assert {u[0] for u in seen if u[0] in guards} == guards
    assert {v[0] for u in seen if u[0] == 0x2edac for v in live.pred[u]} == {p+6 for p in guards}
    for pc in guards:
        assert operation(ins,pc) == ('lds','r22, 0x006e')
        assert operation(ins,pc+4) == ('sbrs','r22, 1')
        assert ins[pc+6][1] in ('call','jmp') and irq['target'](ins[pc+6][2]) == 0x2edac
        for to,src in ((pc+6,pc+4),(pc+4,pc)):
            assert {v[0] for u in seen if u[0]==to for v in live.pred[u]} == {src}
    assert {v[0] for u in seen if u[0] in guards for v in live[u] if v in seen} == {p+4 for p in guards}
    tests = {p+4 for p in guards}
    assert {v[0] for u in seen if u[0] in tests for v in live[u] if v in seen} == {p+6 for p in guards}
    print('ADC_ARM',len(reached),len(stop),len(arm),len(seen),flush=True)


def pulse(ins,cost,target,compa,overflow):
    from pwm_sample_state import SKIP
    assert compa == 0xd8cc
    graph = nx.DiGraph()
    stack = [compa]
    while stack:
        pc = stack.pop()
        if pc in graph and graph.out_degree(pc):
            continue
        width,op,arg = ins[pc]
        follow = pc+width
        if op == 'reti':
            continue
        if op == 'rjmp':
            children = [target(arg)]
        elif op.startswith('br'):
            children = [follow,target(arg)]
        elif op in SKIP:
            children = [follow,follow+ins[follow][0]]
        else:
            assert op not in ('jmp','ret','call','icall','rcall','ijmp','eijmp')
            children = [follow]
        stack.extend(children)
        graph.add_edges_from((pc,v) for v in children)

    # Pulse paths never clear OCIE0A. This also covers pulse instructions
    # earlier than the cut, with the remaining A suffix still running.
    step = 0xda44
    assert operation(ins,step) == ('sbi','0x02, 4')
    stores = {pc for pc in graph if ins[pc][1] == 'sts' and operation(ins,pc)[1].startswith('0x006e,')}
    assert stores == {0xd9de,0xdaf8}
    assert stores.isdisjoint(nx.descendants(graph,step) | nx.ancestors(graph,step))

    # Vector 32 necessarily latches the failure before returning.
    assert ins[0xdb90][1]=='call' and target(ins[0xdb90][2]) == 0xdb4e
    assert all(ins[p][1] in ('push','eor','in') for p in range(0xdb6a,0xdb90,2))
    assert {p for p in ins if ins[p][1]=='sts' and operation(ins,p)[1].startswith('0x0809,')} == {0xd900,0xdb50}
    for pc in (0xd900,0xdb50):
        assert operation(ins,pc-2) == ('ldi','r24, 0x01')
        assert operation(ins,pc) == ('sts','0x0809, r24')
    assert operation(ins,0xd930) == ('lds','r18, 0x0809')
    assert operation(ins,0xd934) == ('cpse','r18, r1')
    assert set(graph.pred[0xd900]) == {0xd8fe}
    assert set(graph.pred[0xd934]) == {0xd930}
    graph.remove_edge(0xd934,0xd938)
    assert not nx.has_path(graph,compa,step)
    print('ADC_PULSE',len(graph),flush=True)


def report(extra):
    # All orderings of the publication counter versus the PWM cycle.
    classes = {(old == 0) | 8*bool((old+2)&4) for old in range(0,256,2)}
    assert classes == {0,1,8}
    exclude = grid.pair.KEYS | grid.pair.FAN | grid.pair.LOW_MUX
    rows = [[max(t for (m,n),t in extra.items() if not m & exclude and m & 9 == mask and n==calls)
             for calls in (0,1)] for mask in (0,1,8)]
    assert rows == [[599,739],[710,850],[668,808]]
    # The first member of a repeated pair cannot have emitted a pulse.
    # After an interrupted vector 32 neither A can emit a pulse.
    single = max(90+236,111+202)
    twice = max(90+202+236,111+2*202)
    stay = 1140+twice
    plain = 1006+single+206
    leave = [681+single+206+fg for fg in (557,456)]
    assert max(stay,plain,*leave)+236 < 2470
    bounds = [[max(stay,plain,leave[i])+b for i,b in enumerate(row)] for row in rows]
    print('ADC_PHASE_FREE',rows,stay,plain,leave,bounds,flush=True)
    assert max(map(max,bounds)) == 2519 < 2529
    assert 4096+153+72-14*128-max(map(max,bounds)) == 10


def run(root,observer,archive):
    sys.path[:0] = [str(root/'tools/task0034'),str(root/'tools/task0032')]
    assert subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==grid.carry.COMMIT
    assert not subprocess.check_output(['git','status','--porcelain','--','tools'],cwd=root)
    with archive.open('rb') as f:
        assert file_digest(f,'sha256').hexdigest() == grid.carry.ARCHIVE
    with ZipFile(archive) as z:
        q = json.loads(z.read('task0032/irq-cpu.json'))['boards'][grid.m.BOARD]
        assert [q[str(v)]['ownCpuBodyCycles']+10 for v in (23,25,26,32)] == [87,86,90,111]

    prior = grid.pair.classes
    linked = grid.pair.linked
    checks = []
    def check_timer(*args,**kw):
        def review(*values):
            arms(*values)
            checks.append('t1')
        return prior(*args,**kw,returns=review)
    def check_a(*values):
        linked(*values)
        pulse(*values)
        checks.append('a')
    with patch.object(grid.pair,'classes',check_timer), patch.object(grid.pair,'linked',check_a):
        extra = grid.profile(root,observer,archive)
    assert sorted(checks) == ['a','t1']
    report(extra)


if __name__ == '__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
