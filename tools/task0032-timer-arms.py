"""Count E timer restart attempts on unrestricted linked T1 paths.

No queue landmark filter. Assume continuously pending enabled overflow,
no outside E writers, at most four intersecting T1 invocations, normal
clock/ABI/control flow and the timer-carry check's five B allowance.
The diagnostic counts even unsuccessful startTimer calls.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile

from irq_response_cover import endpoint_path_budget


def count(z,board,src,graph,root,ins,t1):
    from foreground_open_budget import path_bounds
    assert all(ins[x[0]][1]=='reti' for x in graph if not graph.out_degree(x))
    blocked=src['admission_blocked_states'](graph,ins)
    stored=t1['cumulativeAdmission']
    assert len(graph)==stored['states'] and len(blocked)==stored['blockedStates']
    symbols=z.read(board+'/symbols.txt').decode().splitlines()
    arm,=[int(line.split()[0],16) for line in symbols if ' ExtrusionOutput::startTimer(' in line]
    index={x:i for i,x in enumerate(graph)}
    edges=[[index[y] for y in graph.successors(x)] for x in index]
    closed=[x in blocked for x in index]
    charges=[int(x[0]==arm) for x in index]
    assert sum(charges)>0
    # Immediately before a hypothetical 12th intersecting A, only the
    # earlier eleven can have purchased open T1 instructions. Add five B,
    # an initial interrupted instruction and a lower carry as in the
    # existing joint admission bound. No T1 can return into another T1.
    limit=11+5+2
    anypart,prefix=path_bounds(edges,closed,charges,limit,root=index[root])
    suffix,full=path_bounds(edges,closed,charges,limit,root=index[root],return_only=True)
    by_count=[endpoint_path_budget(*map(tuple,(anypart,prefix,suffix,full)),n,limit,0)[-1]
              for n in range(1,5)]
    print('ARMS',board,hex(arm),'at',limit,'opens',by_count,
          'any,prefix,suffix,whole',[x[-1] for x in (anypart,prefix,suffix,full)],
          'releaseProof=False',flush=True)
    return by_count


def run(archive,accepted,board):
    sys.path.insert(0,str(accepted/'tools/task0034'))
    src=runpy.run_path(str(accepted/'tools/task0034/irq-mask-cfg.py'))
    assert sha256(archive.read_bytes()).hexdigest()==os.environ['ZIP_SHA']
    with ZipFile(archive) as z:
        irq=json.loads(z.read('task0032/irq-cpu.json'))
        assert irq['testedMerge']==os.environ['TARGET_SHA']
        t1=irq['boards'][board]['17']
        assert sha256(z.read(board+'/build/Repetier.ino.elf')).hexdigest()==t1['conditionalOwnCpuBudget']['elfSha256']
        namespace=src['inventory'].__globals__
        original=namespace['timer1_exclusion']
        result=[]
        def inspect(graph,root,ins):
            verified=original(graph,root,ins)
            assert verified==t1['selfMask']
            result.append(count(z,board,src,graph,root,ins,t1))
            return verified
        namespace['timer1_exclusion']=inspect
        try:
            src['inventory'](z,board)
        finally:
            namespace['timer1_exclusion']=original
        assert len(result)==1


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    archive,accepted,board=sys.argv[1:]
    run(Path(archive),Path(accepted),board)
