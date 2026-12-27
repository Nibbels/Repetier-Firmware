"""Timer0 during a settings or mechanical hold on the Solo #2995 image.

Read solo_timer_fences.md for the accounting and the running-clock premises.
Usage: python3 -B solo_timer_fences.py CHECKOUT_1b16d032 ARDUINO_2995_ZIP
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

import solo_clock_words as words
import solo_timer_bypass as early
import solo_timer_carry as carry

SWITCH = {0x3307e, 0x116a0}
MARK = 1 << 20
PENALTY = 1 << 16


def registers(root, archive):
    with ZipFile(archive) as z:
        elf = z.read(carry.BOARD + '/build/Repetier.ino.elf')
        assert carry.sha256(elf).hexdigest() == carry.ELF
        for name in ('PrintJob.h','RF.cpp','HAL.cpp','Printer.cpp','Motion.cpp','ExtrusionOutput.h'):
            source = (root/'Repetier'/name).read_bytes()
            line, body = z.read(carry.BOARD+'/build/sketch/'+name).split(b'\n',1)
            assert line.startswith(b'#line 1 ') and body == source
    code=elf[148:]
    with patch.dict(words.REGISTERS,{n:n for n in (128,129,130,132,133,136,137)}):
        stores=words.writes(code)
    assert [pc for pc,(addr,_,_) in stores.items() if isinstance(addr,int)]==[
        0xe65a,0xe65e,0xe78e,0xe792,0xe850,0xe854,0xe90e,0xe912,
        0x359f6,0x359fa,0x359fe,0x35a02,0x35a06,0x35a10,0x35a16,
        0x36154,0x36158,0x36162,0x3616a,0x3616e]
    # TCCR1A/C zero, TIMSK1 zero, TCCR1B WGM12|CS10, then the startup TOP.
    assert code[0x36154:0x36166].hex()=='109280001092820010926f0089e080938100'
    assert [pc for pc,(r,_,_) in stores.items() if r=='TIMSK0']==[
        0xd9de,0xdaf8,0x1ec6e,0x2ee72,0x359e0,0x35aa8,0x3613c,0x3614e,0x36e82]
    words.signatures(code)
    assert code[0x2edde:0x2ede6].hex()=='2091a20a211148c0'
    assert code[0xe632:0xe646].hex()=='8091a20a882309f461c08091a20a893009f457c0'
    assert code[0x3307c:0x33082].hex()=='88e08093a20a'
    assert code[0x1169e:0x116a4].hex()=='87e08093a20a'
    assert code[0x32870:0x32876].hex()=='89e08093a20a'


def owners(ins,contexts):
    # Check every represented entry and tail-call context at these stores.
    def hits(pc):
        found=[(ctx,u) for ctx in contexts.values() for u in ctx['graph'] if u[0][0]==pc]
        assert found, hex(pc)
        return found

    def before_return(ctx,start,pc,target=None):
        graph=ctx['graph']
        seen=set()
        todo=[start]
        count=0
        while todo:
            u=todo.pop()
            if u in seen:
                continue
            seen.add(u)
            assert not u[1]
            if u[0][0]==pc:
                if target is not None:
                    assert ctx['calls'][u]==(target,0)
                count+=1
                continue
            assert graph.out_degree(u)>0
            todo.extend(graph[u])
        assert count and nx.is_directed_acyclic_graph(graph.subgraph(seen))

    for ctx,u in hits(0x3307e):
        before_return(ctx,u,0x3308c,0x1ec84)
    for ctx,u in hits(0x116a0):
        before_return(ctx,u,0x116a8,0x246ba)
    for pc in (0x246ba,0x1ec84):
        ctx=contexts[pc,0]
        before_return(ctx,ctx['entry'],0x1eca0,0x1ec1e)
    ctx=contexts[0x1ec1e,0]
    before_return(ctx,ctx['entry'],0x1ec6e)
    # In startTimer a nonzero terminal byte branches to RET before OCIE0A.
    for ctx,target in hits(carry.ARM):
        g=ctx['graph']
        assert not target[1]
        cut=g.subgraph(u for u in g if u[0][0]!=0x2edde)
        assert not nx.has_path(cut,ctx['entry'],target)
        for u in nx.ancestors(g,target):
            if 0x2edde<=u[0][0]<carry.ARM:
                assert not u[1]
    assert ins[0x2ede2][1]=='cpse' and ins[0x2ee76][1]=='ret'


def linked(z,irq,q,advance,m):
    r=advance.pending_admission_upper(q,m)
    # While A remains continuously enabled and pending, a transition
    # to the hold would first disable it. Only a final lock can return
    # before the gate. Price one extra foreground blackout after RETI.
    assert r['priorCoarseUpperCycles']+1006+262==5637<9573
    blocked=irq["admission_blocked_states"]
    sizes=set()
    def check(graph,ins):
        pcs={u[0] for u in graph}
        assert not pcs.intersection(SWITCH | {0x32872})
        sizes.add(len(graph))
        return blocked(graph,ins)
    with patch.dict(irq["inventory"].__globals__,admission_blocked_states=check):
        curves=early.linked(z,irq,q,advance,m)
    assert sizes=={q[str(v)]['states'] for v in (17,21,22,23,25,26,32)}
    return curves


def bounded_returns(fg,b):
    # A cannot be selected in the hold. After the first early return
    # a completed regular T1 would need three B returns at the entry gate.
    # Two consecutive B have at most one ADC publication.
    assert 1402+690+2<4096
    for j in range(3,8):
        prior=j-1
        b_work=1402+(b-1)*690 if b else 0
        # Stop just before the jth selection. Do not charge that call.
        elapsed=prior*306+fg[prior+b+1]+6+b_work
        if elapsed < (j-2)*3000:
            return prior
    raise AssertionError('no bound on repeated early returns')


def estimate(fg,switched,suffix,prefix,gap,h,b,bwork,fin):
    common=111+6+bwork+fin
    # The hold was already active at the cut. Allow a final regular
    # entry for the one possible retreat, or a terminal return.
    j=bounded_returns(fg,b)
    already=common+suffix[1+b]+fg[1+b+1+j+1]+j*306+404
    a=1+(h+262)//gap
    fresh=[]
    for m in range(1+b//2):
        j=bounded_returns(fg,b-2*m)
        n=a+1+m
        kt=1+n+b
        kf=1+n+b-3*m+1+m+j+1
        # First allow both foreground arms. No 24th open instruction
        # can be reached even with those two extra admissions.
        assert max(kf+2,kt+2,1+a+1+b)<=carry.LIMIT
        # If both complete, one must have used <= half the combined
        # admission budget. These curves also charge a new A per arm.
        complete=m*(400+prefix[kt]) if m<2 else 800+prefix[kt]+prefix[kt//2]
        # No entry into a retreat after the new fault in this window.
        # Still include the one eventual terminal return.
        elapsed=common+suffix[1+a+1+b]+switched[kf]+complete+306+j*306+a*236
        fresh.append(elapsed)
    return already,max(fresh)


def compare(raw,switched,fg,fragment,prefix,suffix):
    early.expanded(fg,fragment,prefix,suffix)
    assert [bounded_returns(raw,b) for b in range(6)]==[2,3,3,3,3,4]
    for gap,expected in ((2150,15539),(2470,15301)):
        def bound(h,b,cost,tail):
            return estimate(raw,switched,suffix,prefix,gap,h,b,cost,tail)
        direct=bound(4032,0,0,112)
        prior=tuple(t-4096 for t in bound(8128,1,1402+690,112))
        wrap=bound(16384,5,1402+5*690,74)
        assert direct==(3628,3838) and prior==(1935,3436) and wrap==(9603,expected)
        assert max(*direct,*prior)<4032 and max(wrap)<16384
        print('FENCES',gap,'direct',direct,'prior',prior,'wrap',wrap,'releaseProof=False')


def run(root,archive):
    registers(root,archive)
    extra=[]
    def review(ins,contexts,priced):
        owners(ins,contexts)
        raw=priced({})
        # The price of one switch exceeds the price of all other
        # stores. A single arm or retreat grant would add PENALTY.
        marked=priced({**dict.fromkeys(SWITCH,MARK),carry.ARM:PENALTY,0x32872:PENALTY})
        switched=[v-MARK for v in marked]
        assert min(switched)>=0 and max(switched)==1041<PENALTY
        assert raw[0]==994 and raw[-1]==1349
        print('FENCES_FG',raw,switched,flush=True)
        extra.extend((raw,switched))
    def cover(*curves):
        assert len(extra)==2
        compare(*extra,*curves)
    with patch.multiple(carry,foreground=partial(carry.foreground,review=review),
                        timer1=early.inspect_paths,linked=linked,cover=cover):
        carry.run(root,archive)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    run(*(Path(s).resolve() for s in sys.argv[1:]))
