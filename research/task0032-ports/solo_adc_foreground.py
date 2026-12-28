"""Linked foreground classes for solo_adc_grid on #2995."""
from pathlib import Path
import runpy
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

import solo_timer_carry as carry


def windows(edges,blocked,charge):
    # At most two exposed instructions while B waits. The first
    # resumes after the old T1, the second may follow a single A.
    closed = nx.DiGraph()
    closed.add_nodes_from(i for i,x in enumerate(blocked) if x)
    closed.add_edges_from((i,j) for i in closed for j in edges[i] if blocked[j])
    order = list(reversed(list(nx.topological_sort(closed))))
    previous = [0]*len(edges)
    maxima = []
    for k in range(3):
        def step(i,values):
            return charge[i]+max((values[j] for j in edges[i]),default=0)

        current = [step(i,previous) if k and not stop else 0
                   for i,stop in enumerate(blocked)]
        for i in order:
            current[i] = step(i,current)
        maxima.append(max(current))
        previous = current
    return maxima,current


def run(root,archive):
    src = root/'tools/task0034'
    sys.path[:0] = [str(src),str(root/'tools/task0032')]
    load = lambda name:runpy.run_path(str(src/(name+'.py')))
    mask = load('foreground-irq-masks')
    cumulative = mask['cumulative']
    prior = cumulative.__globals__['bounds']
    result = []

    def review(ins,contexts,priced):
        sites = [u[0][0] if u[1] else None for c in contexts.values() for u in c['graph']]

        def observe(edges,blocked,charge,limit):
            assert len(sites)==len(edges)==107545
            maxima,values = windows(edges,blocked,charge)
            base = prior(edges,blocked,charge,limit)
            assert maxima==base[:3]
            by_pc = {}
            for pc,value in zip(sites,values,strict=True):
                if pc is not None:
                    by_pc[pc] = max(by_pc.get(pc,0),value)
            print('ADC_FG',maxima,len(by_pc),flush=True)
            result.append(by_pc)
            return base

        with patch.dict(cumulative.__globals__,bounds=observe):
            assert priced({})[:3]==[994,996,998]
            priced({carry.ARM:65536})

    with archive.open('rb') as f:
        assert carry.file_digest(f,'sha256').hexdigest()==carry.ARCHIVE
    assert carry.subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()==carry.COMMIT
    assert not carry.subprocess.check_output(['git','status','--porcelain','--','tools'],cwd=root)
    with ZipFile(archive) as z:
        assert carry.sha256(z.read(carry.BOARD+'/build/Repetier.ino.elf')).hexdigest()==carry.ELF
        carry.foreground(z,load('contextual-stack-diagnostic'),mask,load('irq-mask-cfg'),review=review)
    base,marked = result
    assert base.keys()==marked.keys()
    assert len(base)==84515
    for cap,expected in ((129,87),(176,66),(325,47),(372,36),(1006,13)):
        passed = {pc for pc,v in marked.items() if v<=cap}
        others = sorted(marked.keys()-passed)
        assert len(others)==expected
        print('ADC_FG_RETURN',cap,len(passed),len(others),[hex(p) for p in others],flush=True)
        assert all(base[pc]==marked[pc] for pc in passed)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
