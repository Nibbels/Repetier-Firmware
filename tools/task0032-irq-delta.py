"""Compare the reached instructions of all seven vectors across two builds.

Pass FIRMWARE_ROOT OLD_CANONICAL_ZIP NEW_CANONICAL_ZIP. Requires networkx
and the sibling task0032-register-delta.py for the archive digest pairs.
Observe the real IRQ walk immediately after state expansion. Label sites
by demangled symbol and offset. For direct calls and jumps compare the
resolved target label instead of relocated address bytes. Retain the
opcode and literal bytes for every other instruction. This only checks
static sites and edges, not data, event arrival, timing or release.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
from zipfile import ZipFile


def inventory(root):
    directory=root/'tools/task0034'
    sys.path.insert(0,str(directory))
    code=(directory/'irq-mask-cfg.py').read_text()
    assert sha256(code.encode()).hexdigest()=='2ae6e99b06107a6e4ebd9ef35fa7c51aead4b52f10a7d7ae67ac2881f0fb5d8b'
    point='        assert v == 17 or (not opened and not timsk), (board, v)'
    assert code.count(point)==1
    code=code.replace(point,point+'''
        results[v]=snapshot(g,name,ins,raw,target)
        continue''')
    env=dict(snapshot=snapshot,__name__='irq_observer')
    exec(compile(code,'irq_observer','exec'),env)
    return env['inventory']


def snapshot(graph,name,ins,raw,target):
    sites={}
    for pc in {v[0] for v in graph}:
        w,op,arg=ins[pc]
        payload=bytes(raw[pc+i] for i in range(w)).hex()
        if op in ('call','jmp','rcall','rjmp'):
            payload=name(target(arg))
        sites[pc]=name(pc),op,payload
    assert len({row[0] for row in sites.values()})==len(sites)
    return len(graph),Counter(sites.values()),Counter((sites[a[0]][0],sites[b[0]][0]) for a,b in graph.edges)


def collect(path,key,walk,board):
    _,commit=key
    with ZipFile(path) as z:
        a=json.loads(z.read('task0032/irq-cpu.json'))
        assert a['testedMerge']==commit
        results=walk(z,board,constant_pwm=True)
        assert set(results)=={17,21,22,23,25,26,32}
        for v,(count,_,_) in results.items():
            assert count==a['boards'][board][str(v)]['states'],(board,v,count)
        return results


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit(__doc__)
    sys.dont_write_bytecode=True
    walk=inventory(Path(sys.argv[1]))
    keys=runpy.run_path(str(Path(__file__).with_name('task0032-register-delta.py')))['ARCHIVES']
    files=list(zip(map(Path,sys.argv[2:]),keys,strict=True))
    for p,(digest,_) in files:
        assert sha256(p.read_bytes()).hexdigest()==digest
    for board in ('RF2000','RF2000v2','RF2000-X44','RF1000'):
        a,b=[collect(p,key,walk,board) for p,key in files]
        for v in a:
            assert a[v][0]==b[v][0],(board,v,'state count')
            for j in (1,2):
                left,right=a[v][j],b[v][j]
                assert left==right,(board,v,j,list((left-right).items())[:3],
                                     list((right-left).items())[:3])
            print(board,v,a[v][0],len(a[v][1]),'sites and edge counts match')
