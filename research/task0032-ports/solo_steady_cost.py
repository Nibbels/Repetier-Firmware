"""Instruction prices for #2995 Solo triple, reconciled with long wet Timer1 visits.

Usage: python3 solo_steady_cost.py AVR_OBJDUMP TRIPLE_BUILD TRIPLE_LONG/wet.json
The disassembly supplies edge costs, the trace supplies independent time anchors.
This checks selected return-sensitive walks, not uniqueness or a worst case.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch

from solo_rate_check import cfg, EXTRA, Clock


TRACE = 'ecacf6f6f796ff27828aca339817844e3fd8cb9be69497d0accd4ae1a255ab20'

# Byte PCs for *taken* conditional branches and skips. All other conditions
# fall through. Calls, returns and unconditional jumps come from cfg.explore.
COMMON = """
12b06 12b14 12b30 12bc2 12bdc 12c1a 12d88 12db6 12dba 131f0 131f8
2f6c6 2f6e2 1ab06 1b60c 1b614 1ab98 1aba0 1ac0a 1ac12 1ac1a 1ac22
1ad9e 1aecc 1b4e8 2f2ce 2f2d6 2f2de 1b15a 1b174 1b188 2f4d8 2f4e8
2f4f0 2f4f8 2f514 1b198 1b566 1b5ae 2f072 2f07a 2f084 1b5b6 12df8 12e0e
"""
NO_E = '1abdc 1abea 1ac26'
VARIANTS = {
    'base': NO_E,
    'after': NO_E + ' 12cb2',  # OCIE0A still enabled
    'book': '1ac66 1c662 1c66a 1c684 1c68c 1c694 1c69e 1c6a8 1c6e8 1ac90',
}

# End PC (first instruction *after* each segment), base clocks.
SEGMENTS = [
    ('entry',0x12afc,67), ('clock+reserve',0x12c9a,93), ('dispatch',0x2f5ea,105),
    ('queue',0x1aad0,48), ('frame',0x1aaea,25), ('recheck',0x1ab1c,21),
    ('E-admission',0x1aba4,35), ('E-residual',0x1ac04,49),
    ('guards+booking',0x1ac2a,53), ('X-up',0x1ae9c,57),
    ('position+axes',0x1b4ec,66), ('Z-service',0x1b4f0,84), ('X-down',0x1b14c,24),
    ('line',0x1b190,38), ('advance',0x1b194,94), ('reuse',0x1b1ac,104),
    ('return',0x12dd4,46), ('next-TOP',0x12e1a,27), ('restore',None,78),
]


# The previous Z direction is observable before the start of the window.
# For the nonzero error paths, distinguish direction and direction changes.
Z = {
    None: ('',0,None),
    (False,False): ('33306 2f3ee',283,324),
    (True,False): ('23b5c 23b68 23b8a 2f3c2 2f3d8 2f3e8 2f3ee',288,329),
    (False,True): ('33306',295,336),
    (True,True): ('23b5c 23b68 23b8a 2f3c2 2f3d8 2f3e8 2f3f6',297,338),
}


def walk(ins,root,graph,mode,z):
    taken = {int(pc,16) for pc in (COMMON+' '+VARIANTS[mode]).split()}
    switches,delta,offset = Z[z]
    if z is not None:
        switches += ' 2f30a 2f34a 2f36e 2f37c 23b94 2f3b4 2f3ca 2f474'
        taken.update(int(pc,16) for pc in switches.split())
    node = root
    t = 5 + cfg.clocks(ins,68,root[0])  # AVR6 interrupt entry + vector JMP
    at = {}
    seen = set()
    while True:
        assert node not in seen
        seen.add(node)
        pc = node[0]
        at.setdefault(pc,[]).append(t)
        edges = graph[node]
        if not edges:
            assert node == (0x12ba6,()) and ins[pc][1] == 'reti'
            at[None] = [t+cfg.clocks(ins,pc,None)]
            break
        if pc in taken:
            assert len(edges) == 2 and edges[1][0] != pc+ins[pc][0]
        elif len(edges) == 2:
            assert edges[0][0] == pc+ins[pc][0]
        node = edges[int(pc in taken)]
        t += cfg.clocks(ins,pc,node[0])
    assert taken <= at.keys()
    assert len(at[0x1c644]) == 3   # stopBraking
    assert [b-a for a,b in zip(at[0x1c644],at[0x1c65c])] == [12]*3
    assert at.get(0x1ac84,[]) == ([521] if mode=='book' else [])
    if z is not None:
        assert at[0x2f404][0]-at[0x1ae9c][0]==offset
        assert at[0x2f4b4][0]-at[0x2f404][0]==84
    prices = {}
    prev = 0
    for name,end,base in SEGMENTS:
        finish, = at[end]
        prices[name] = finish-prev
        extra = {'after':{'dispatch':2}, 'book':{'E-residual':3,'guards+booking':127}}
        surcharge = delta if name=='Z-service' else extra.get(mode,{}).get(name,0)
        assert finish-prev == base + surcharge, (mode,name,finish-prev)
        prev = finish
    if z is None:
        print(mode, len(seen), 'instructions', prev, 'clocks',prices)
    return tuple(at[p][0] for p in (0x12c9a,0x1ae9c,0x1b14c,0x12e1a,None))


def reconcile(d,models):
    clock = Clock(d['rows'])
    assert d['case']=='wet' and d['mode']=='print'
    x = [(t,s,r,pc,n) for t,a,s,r,pc,n in d['pulses'] if t>d['commands'][7] and a==0]
    assert len(x)==2*12191
    x = x[2000:-2000]  # 1000 complete steps from each end
    tops = {}
    for t,pc,_ in d['tops']:
        tops.setdefault(clock.irq(t),[]).append((t,pc))
    bookings = {clock.irq(t):(t,pc) for t,pc,a,val,_,v in d['eLog']['writes'] if a==0xa35 and v==17}
    z = {}
    bottoms = {}
    previous = None
    for t,a,s,r,pc,n in d['pulses']:
        if a==2 and not r:
            bottoms[clock.irq(t)] = (t,s,pc)
        if a==2 and r:
            z[clock.irq(t)] = (s,s!=previous),t,pc
            previous = s
    costs = []
    prefixes = []
    counts = Counter()
    first = clock.irq(x[0][0])
    for i,(high,low) in enumerate(zip(x[::2],x[1::2]),first):
        u,v = high[0],low[0]
        assert high[1:]==(True,True,0x1ae9c,10) and low[1:]==(True,False,0x1b14c,10)
        _,start,end = clock.calls[i]
        (r,pr),(t,pt) = tops[i]
        assert (pr,pt)==(0x12c9a,0x12e1a) and start<r<u<v<t<end
        mode = 'book' if i in bookings else 'after' if i-1 in bookings else 'base'
        if mode=='book':
            e,p = bookings[i]
            assert p==0x1ac84 and clock.own(start,e)==521 and i-1 not in bookings
        branch = None
        if i in z:
            branch,up,pc = z[i]
            down,direction,lowpc = bottoms[i]
            assert lowpc==0x2f4b4 and direction==branch[0] and clock.own(up,down)==84
            assert pc==0x2f404 and clock.own(u,up)==Z[branch][2]
        expected = models[mode,branch]
        assert tuple(clock.own(start,y) for y in (r,u,v,t,end)) == expected
        counts[mode,Z[branch][1]] += 1
        costs.append(expected[-1])
        prefixes.append(expected[1])
    # Clip the two outer visits at their X rise to match solo_rate.md.
    assert sum(costs[:-1])-prefixes[0]+prefixes[-1]==11455412
    assert counts=={('base',0):8678,('after',0):749,('book',0):747,
                    ('base',283):6,('base',288):6,('base',295):2,('base',297):1,
                    ('book',283):1,('book',288):1}
    print('Timer1 visits',sum(counts.values()),'by (path, Z surcharge)',counts)


def main(objdump,folder,trace):
    if not __debug__:
        raise RuntimeError('Assertions required')
    assert sha256((folder/'RF2000-X44/build/Repetier.ino.hex').read_bytes()).hexdigest()==EXTRA['triple'][0]
    raw = trace.read_bytes()
    assert sha256(raw).hexdigest()==TRACE
    with patch.dict(cfg.TEXT,{1:EXTRA['triple'][1:]}):
        ins = cfg.read(objdump,folder,1)
    root,graph = cfg.explore(ins)
    observed = [('after',None),('book',None),('book',(False,False)),('book',(True,False))]
    models = {(k,z):walk(ins,root,graph,k,z) for k,z in [('base',z) for z in Z]+observed}
    reconcile(json.loads(raw),models)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
