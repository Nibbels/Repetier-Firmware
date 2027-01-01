"""Pair ISR states by execution order, independent of symbol order or PC ranges.

This layer checks control flow, masks, and edge timing. Data addresses and
the meaning of operands need a separate check before drawing conclusions.
"""
from functools import partial
from hashlib import sha256
from pathlib import Path
from importlib import import_module
import re
import runpy
import struct
import sys
from unittest.mock import patch

from parallel.d import first_e, first_e_arm

BOARD=first_e.BOARD
VECTORS=(17,21,23,25,26)


def tools(source):
    if not __debug__:
        raise ValueError('enable assertions')
    root=Path(source).resolve()/'tools/task0034'
    for name,pin in first_e_arm.TOOLS.items():
        assert sha256((root/(name+'.py')).read_bytes()).hexdigest()==pin
    sys.path.insert(0,str(root))
    try:
        irq=runpy.run_path(str(root/'irq-mask-cfg.py'))
        for name in set(first_e_arm.TOOLS)-{'irq-mask-cfg'}:
            assert Path(import_module(name).__file__).resolve()==root/(name+'.py')
        return irq
    finally:
        sys.path.pop(0)


def code(z):
    elf=z.read(BOARD+'/build/Repetier.ino.elf')
    kind,pos,va,pa,size,used,flags,align=struct.unpack_from('<8I',elf,52)
    assert (kind,va,pa,size,flags)==(1,0,0,used,5) and 0<size<=len(elf)-pos
    return elf[pos:pos+size]


def capture(irq,archive,native=None):
    """Run the board's mask graph and bind every reached word to the load text."""
    from pwm_sample_state import edge_cycles
    saved=irq['admission_blocked_states']
    result={}
    images=[code(z) for z in (archive,native) if z is not None]
    pairs=re.finditer(r'^[ \t]*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)[ \t]*\t',
                      archive.read(BOARD+'/disassembly.txt').decode(),re.M)
    raw={}
    for m in pairs:
        pc=int(m[1],16)
        assert pc not in raw
        raw[pc]=bytes.fromhex(m[2])
    def inspect(g,ins):
        root=next(iter(g))[0]
        v,=(n for n in irq['VECTORS'] if irq['target'](ins[4*n][2])==root)
        assert v not in result and ins[4*v][1]=='jmp'
        for pc in {u[0] for u in g}|{4*v}:
            end=pc+ins[pc][0]
            assert end<=min(map(len,images)) and all(raw[pc]==s[pc:end] for s in images),hex(pc)
        blocked=saved(g,ins)
        price=partial(edge_cycles,ins,irq['cost'],irq['target'])
        result[v]=g,blocked,price,ins
        return blocked
    with patch.dict(irq['inventory'].__globals__,admission_blocked_states=inspect):
        report=irq['inventory'](archive,BOARD)
    assert set(result)==set(report)=={17,21,22,23,25,26,32}
    assert report[17]['selfMask'] and not any(report[v]['interruptOpenSites'] for v in report if v!=17)
    return result,report


def put(mapping,k,v):
    if mapping.setdefault(k,v)!=v:
        raise ValueError(f'not a function at {k!r}')


def pair(old,new,flash,inverse):
    """Pair only like transitions. Every incoming edge must agree at joins."""
    before,masked_old,time_old,ins_old=old
    after,masked_new,time_new,ins_new=new
    def children(g,ins,u):
        nxt=u[0]+ins[u[0]][0]
        return sorted(g[u],key=lambda v:v[0]!=nxt)
    states={}
    todo=[(next(iter(before)),next(iter(after)))]
    while todo:
        u,v=todo.pop()
        if u in states:
            put(states,u,v)
            continue
        put(states,u,v)
        x,y=u[0],v[0]
        put(flash,x,y)
        put(inverse,y,x)
        if (ins_old[x][:2]!=ins_new[y][:2] or u[2:]!=v[2:] or
                (u in masked_old)!=(v in masked_new)):
            raise ValueError(f'changed instruction or mask at {x:#x} -> {y:#x}')
        for a,b in zip(u[1],v[1],strict=True):
            put(flash,a,b)
            put(inverse,b,a)
        p,q=children(before,ins_old,u),children(after,ins_new,v)
        for a,b in zip(p,q,strict=True):
            if ((a[0]==x+ins_old[x][0])!=(b[0]==y+ins_new[y][0]) or
                    time_old(u,a)!=time_new(v,b)):
                raise ValueError(f'changed edge at {x:#x} -> {y:#x}')
            todo.append((a,b))
    assert len(states)==len(before)==len(after) and set(states.values())==set(after)
    return states


def match(old,new):
    flash,inverse,states={},{},{}
    for v in VECTORS:
        states[v]=pair(old[v],new[v],flash,inverse)
    assert len(flash)==len(inverse)
    return flash,states


def summary(states):
    return {v:[len(table),len({u[0] for u in table})] for v,table in states.items()}
