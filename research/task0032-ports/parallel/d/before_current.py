"""X44 #3002 and #1438. Recompute the stationary suffix without old traces."""
from itertools import pairwise
import json
from pathlib import Path
import re
import runpy
import struct
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

from parallel.d import current

BOARD = 'RF2000-X44'
FRAME = 640
LOCK, RESUME, RETIRE, STORED, SITE = 0x31262, 0x312b6, 0x28454, 0x28484, 0xec26


def bounds(lock, opened, to_zero, to_return, fresh, low_rx, high_rx, read):
    """Own times only. The first changed selection can displace an old service."""
    first = 1 - (lock + opened + to_zero)
    shifted = first + low_rx + to_zero + to_return + fresh
    fixed = to_return + fresh
    critical = min(shifted, fixed)

    def changed(latest):
        gap = first + FRAME - latest - high_rx
        if gap <= 0 or latest < first or not 0 < read <= low_rx <= high_rx:
            raise ValueError('Missing strict first gap or invalid path bounds')
        return dict(selectedBy=latest, readBy=latest+read, age=latest+read-first,
                    retiBy=latest+high_rx, gap=gap)

    # Require the old A selection strictly before the earliest possible TX.
    # An RX that changes that selection must in turn precede the old A.
    return dict(firstCompletion=first, firstStart=first-FRAME,
                fixedQueueStart=1-to_zero-FRAME, shiftedSite=shifted, fixedSite=fixed,
                requireABy=critical-1, requireFlagFromResumeBy=opened+to_zero+fixed-1,
                changedPulse=changed(critical-2), changedQueue=changed(-to_zero))


def timer(g, start, ins, irq, cost):
    blocked = irq['admission_blocked_states'](g, ins)
    lock, = (u for u in g if u[0] == LOCK and u[1] == (0xe8d0, 0x2d0a6))
    # Healthy Advance, finishMove(true), zero queue count and neither scan.
    edges = {0x31268:0x3126c, 0x31270:0x31274, 0x31278:0x3127c,
             0x2c97c:0x2c97e, 0x2ca28:0x2ca2c, 0x24576:0x2457a,
             0x24580:0x24584, 0x2ca30:0x2ca34}
    def op(pc):
        return ins[pc][1], ins[pc][2].split(';')[0].strip().lower()
    registers = {0x2c97c:22, 0x24580:25}
    assert all(op(pc) == ('cpse', f'r{registers.get(pc,24)}, r1') for pc in edges)
    assert op(0x2d0a6) == ('ldi','r22, 0x01')
    # The stationary caller returns 1000, hence the low branch at 3000.
    assert [op(p) for p in range(0x2d108,0x2d110,2)] == [
        ('ldi',f'r{i}, 0x{v:02x}') for i,v in enumerate((1000).to_bytes(4,'little'),22)]
    assert all(op(p)[0] == 'pop' and op(p)[1] not in ('r22','r23','r24','r25')
               for p in range(0x2d04e,0x2d060,2))
    assert [op(p) for p in range(0xe8e4,0xe8f4,2)] == [
        ('movw','r12, r22'), ('movw','r14, r24'), ('ldi','r20, 0xb8'), ('cp','r12, r20'),
        ('ldi','r20, 0x0b'), ('cpc','r13, r20'), ('cpc','r14, r1'), ('cpc','r15, r1')]
    assert ins[0xe8f4][1] == 'brcs' and irq['target'](ins[0xe8f4][2]) == 0xe8f8
    edges[0xe8f4] = 0xe8f8
    view = nx.subgraph_view(g, filter_edge=lambda u,v: edges.get(u[0],v[0]) == v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,lock) | {lock}))
    assert nx.is_directed_acyclic_graph(h)
    assert set(edges) <= {u[0] for u in h}
    def unique(pc):
        node, = (u for u in h if u[0] == pc)
        return node
    resume, cli, done, end = map(unique,(RESUME, RETIRE, STORED, 0xe6a2))
    for pc in (0x2d0a6,0x2d108):
        assert not nx.has_path(nx.restricted_view(h,[unique(pc)],[]),lock,end)
    seq = [0x2d0ae,*range(0x2d108,0x2d112,2),*range(0x2d04e,0x2d062,2),
           0xe8d0,*range(0xe8e4,0xe8f6,2)]
    for p,q in pairwise(seq):
        assert set(h[unique(p)]) == {unique(q)}
    assert cli[1] == (0xe8d0,0x2d0ae,0x2ca52)
    assert ins[LOCK][1] == ins[RETIRE][1] == 'cli'
    assert ins[0x28480][1] == 'sts' and ins[0x28480][2].lower().startswith('0x168f, r24')
    assert ins[end[0]][1] == 'reti' and {u for u in h if not h[u]} == {end}
    assert all(u[0] != SITE for u in h)
    for cut in (resume, cli, done):
        assert not nx.has_path(nx.restricted_view(h,[cut],[]),lock,end)
    assert not any(u[-1] for u in nx.descendants(h,cli))

    def lengths(a,b):
        for path in nx.all_simple_paths(h,a,b):
            yield sum(cost(u,v) for u,v in pairwise(path))

    (opened,) = lengths(resume,cli)
    path, = nx.all_simple_paths(h,resume,cli)
    assert len(path) == 17 and set(h)-blocked == set(path)|{lock}
    assert {u[0] for u in h.pred[done]} == {0x28480}
    assert {u[0] for u in h.pred[resume]} == {RESUME-2}
    assert (ins[RESUME-4][1], ins[RESUME-2][1]) == ('sei','pop')
    until_zero, until_return = set(lengths(cli,done)), set(lengths(done,end))
    assert until_zero == {25,28} and until_return == {230,232,242,244}
    site, = (u for u in g if u[0] == SITE)
    assert ins[SITE][1] == 'cli' and site not in blocked

    def minimum(u,v,data):
        op = ins[u[0]][1]
        return 1 if op.startswith('br') or op in irq['SKIP'] else irq['cost'](op)

    return dict(lock=min(lengths(lock,resume)), opened=opened, to_zero=min(until_zero),
                to_return=min(until_return)+5,
                fresh=nx.shortest_path_length(g,start,site,weight=minimum))


def receiver(g, start, ins, cost):
    """Five until the vector plus JMP, include the two clocks of the UDR load."""
    assert nx.is_directed_acyclic_graph(g)
    end, = (u for u in g if not g[u])
    assert ins[end[0]][1] == 'reti'
    assert ins[0x29f80][1] == 'lds' and ins[0x29f80][2].lower().startswith('r18, 0x00c6')
    reads, totals = set(), []
    for path in nx.all_simple_paths(g,start,end):
        t = 8
        for u,v in pairwise(path):
            t += cost(u,v)
            if u[0] == 0x29f80:
                reads.add(t)
        assert [u[0] for u in path].count(0x29f80) == 1
        totals.append(t+5)
    assert sorted(totals) == [66,66,79,82]
    read, = reads
    return dict(low_rx=min(totals), high_rx=max(totals), read=read)


def linked(source,a,n):
    sys.path.insert(0,str(source/'tools/task0034'))
    from pwm_sample_state import edge_cycles
    irq = runpy.run_path(str(source/'tools/task0034/irq-mask-cfg.py'))
    programs = []
    for z in (a,n):
        asm = z.read(BOARD+'/disassembly.txt').decode()
        reads = [(int(m[1],16), int(m[2],16)) for m in re.finditer(
            r'^\s*([0-9a-f]+):\s+.*?\blds\s+r\d+,\s*0x0*([cC][06])\b',asm,re.M)]
        assert reads == [(0x29f7c,0xc0),(0x29f80,0xc6)]
        img = z.read(BOARD+'/build/Repetier.ino.elf')
        kind,offset,virtual,physical,size,memsize,flags,align = struct.unpack_from('<8I',img,52)
        assert (kind,virtual,physical,flags,size) == (1,0,0,5,memsize)
        programs.append(img[offset:offset+size])
    results = {}
    counts = {}

    def inspect(g,ins):
        start = next(iter(g))
        for vector,calc in ((17,timer),(25,receiver)):
            _,op,arg = ins[4*vector]
            assert op == 'jmp'
            if irq['target'](arg) != start[0]:
                continue
            assert vector not in results and len(nx.descendants(g,start))+1 == len(g)
            pcs = {u[0] for u in g} | {4*vector}
            for p in pcs:
                end = p+ins[p][0]
                assert end <= min(map(len,programs)) and programs[0][p:end] == programs[1][p:end]
            counts[vector] = [len(g),len(pcs)]
            def cost(u,v):
                width,op,arg = ins[u[0]]
                if op.startswith('br'):
                    assert irq['target'](arg) != u[0]+width
                return edge_cycles(ins,irq['cost'],irq['target'],u,v)
            args = (g,start,ins,irq,cost) if vector == 17 else (g,start,ins,cost)
            results[vector] = calc(*args)
        return irq['admission_blocked_states'](g,ins)

    with patch.dict(irq['inventory'].__globals__,admission_blocked_states=inspect):
        report = irq['inventory'](a,BOARD)
    assert report[17]['selfMask'] and not any(report[k]['interruptOpenSites'] for k in (21,22,23,25,26))
    data = results[17] | results[25]
    return dict(counts=counts, own=data, conditional=True, limits=bounds(**data),
                replayed=False, releaseProof=False)


def check(source,arduino,native):
    current.bind((arduino,native))
    with ZipFile(arduino) as a, ZipFile(native) as n:
        return dict(commit=current.CURRENT, **linked(source,a,n))


if __name__ == '__main__':
    print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True))
