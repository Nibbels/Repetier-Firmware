"""X44. Check IRQ paths outside the changed queue executor on both builds."""
from contextlib import redirect_stdout
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx
from parallel.d import current, first_e, first_e_arm

START, AFTER, SHIFT = 0x2d1f8, 0x2ddaa, 102
VECTORS = (17,21,22,23,25,26,32)


def relocate(p,delta):
    if START <= p < AFTER-delta:
        raise ValueError('inside the changed executor')
    return p if p < START else p+delta


def signature(ins,p,irq,delta):
    width,op,arg = ins[p]
    if op in ('jmp','call','rjmp','rcall') or op.startswith('br'):
        dest = irq['target'](arg)
        arg = START if dest==START else relocate(dest,delta)
    else:
        arg = arg.split(';')[0].strip()
    return width,op,arg


def collect(irq,archive,delta):
    saved = irq['admission_blocked_states']
    vectors = {}
    counts = []

    def observe(g,ins):
        v = VECTORS[len(vectors)]
        mask = saved(g,ins)

        def changed(p):
            return START <= p < AFTER-delta

        def state(u):
            pc,returns,*rest = u
            return (relocate(pc,delta),tuple(relocate(a,delta) for a in returns),*rest)

        def stable(u):
            return not changed(u[0]) and not any(map(changed,u[1]))

        # Keep every position that does not currently execute, or have a
        # pending return into, performMove<1>. Calls into the changed
        # routine stay explicit as cut edges. No comparison across its body.
        outside = {u for u in g if stable(u)}
        assert v==17 or len(g)==len(outside)
        pcs = {u[0] for u in g if not changed(u[0])} | {4*v}
        assert len(pcs) == len({relocate(p,delta) for p in pcs})
        inst = {relocate(p,delta):signature(ins,p,irq,delta) for p in pcs}
        assert inst[4*v][1]=='jmp'
        topology = {}
        for u in outside:
            exits = set()
            for nxt in g[u]:
                if nxt not in outside:
                    assert nxt[0]==START and v==17
                    exits.add(None)
                else:
                    exits.add(state(nxt))
            topology[state(u)] = (u in mask,exits)
        assert len(topology)==len(outside)
        if v==17:
            e = [u for u in g if u[0]==0xe802]
            assert len(e)==4 and sum(u in mask for u in e)==2
            for u in e:
                rest = nx.descendants(g,u)
                assert u in outside and rest <= outside & mask
                assert {x[0] for x in rest if not g[x]} == {0xe6a2}
            assert len([u for u in outside if u[0]==0xec26])==1
        counts.append([v,len(g),len(outside),len(pcs)])
        vectors[v] = inst,topology
        return mask

    with ZipFile(archive) as z, redirect_stdout(sys.stderr), patch.dict(
            irq['inventory'].__globals__, admission_blocked_states=observe):
        report = irq['inventory'](z,first_e.BOARD)
    assert tuple(vectors)==VECTORS and report[17]['selfMask']
    assert all(not report[v]['interruptOpenSites'] for v in VECTORS[1:])
    return vectors,counts


def check(source,old,*images):
    current.bind(images)
    assert sha256(Path(old).read_bytes()).hexdigest()==first_e.PINS[0]
    tools = Path(source).resolve()/'tools/task0034'
    for name,pin in first_e_arm.TOOLS.items():
        assert sha256((tools/(name+'.py')).read_bytes()).hexdigest()==pin
    sys.path.insert(0,str(tools))
    irq = runpy.run_path(str(tools/'irq-mask-cfg.py'))
    ref,base = collect(irq,old,0)
    for path in images:
        new,stats = collect(irq,path,SHIFT)
        for v in VECTORS:
            assert ref[v][0]==new[v][0], ('instructions',v)
            assert ref[v][1]==new[v][1], ('paths',v)
        assert base[1:]==stats[1:]
        assert base[0][1]==38254 and stats[0][1]==38223
        del new
    return dict(sha=current.CURRENT, before=base, after=stats,
                excluded='performMove<1>', runHistory=False,releaseProof=False)


if __name__ == '__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
