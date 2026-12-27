"""Extend the #2995 Solo Timer0 calculation to bounded early Timer1 returns.

Arguments as for solo_timer_carry.py. Print separate budgets for a final
lock that clears OCIE1A and a counted mechanical bypass that leaves it on.
"""
from pathlib import Path
import sys
from unittest.mock import patch
import networkx as nx

import solo_clock_words as words
import solo_timer_carry as carry
import solo_tx_phase as phase

original_t1=carry.timer1
original_link=carry.linked
original_cover=carry.cover


def inspect_paths(z,irq,q,graph,root,ins,advance,response):
    assert q["17"]["admissionBoundaries"]["entryToReturnWithoutAdmissionCycles"]==296
    assert q["17"]["unresolvedAdmissionMaskedCycles"]==0 and carry.ENTRY==10
    gate,=(v for v in graph if v[0]==0xe7a0)
    before=nx.subgraph_view(graph,filter_node=lambda u:u!=gate)
    reachable=nx.descendants(before,root)|{root}
    assert len(reachable)==280 and not any(u[-1] for u in reachable)
    assert not any(u[0]==carry.ARM for u in reachable)
    sub=graph.subgraph(reachable)
    paths={}
    for u in nx.topological_sort(sub):
        flags={0} if u==root else set().union(*(paths[v] for v in sub.pred[u]))
        kind={0xe618:1,0xe65e:2}.get(u[0],0)
        paths[u]={k|kind for k in flags}
    endings={v for u in sub if ins[u[0]][1]=='reti' for v in paths[u]}
    assert endings=={1,2}
    assert all(paths[u]=={0} for u in graph.pred[gate])
    code=z.read(carry.BOARD+'/build/Repetier.ino.elf')[148:]
    with patch.dict(words.REGISTERS,{0x6f:'TIMSK1'}):
        direct={pc:reg for pc,(name,op,reg) in words.writes(code).items() if name=='TIMSK1'}
    assert direct=={0xe618:'r24',0xe786:'r24',0x359f2:'r1',0x3615c:'r1',0x36178:'r24',0x36e7e:'r1'}
    assert code[0xe608:0xe61e].hex()=='8091a20a8150863030f480916f008d7f80936f0024c0'
    assert code[0xe656:0xe662].hex()=='88eb9be09093890080938800'
    # No join inside the two immediate value producers.
    for seq in ((0xe612,0xe616,0xe618,0xe61c),(0xe656,0xe658,0xe65a,0xe65e)):
        for a,b in zip(seq,seq[1:]):
            assert {v[0] for u in sub if u[0]==b for v in sub.pred[u]}=={a}
    assert irq['target'](ins[0xe61c][2])==0xe666
    for u in sub:
        if u[0]==0xe618:
            assert {ins[v[0]][1] for v in nx.descendants(sub,u)}<={'rjmp','pop','out','reti'}
    phase.lease_bound(ins,irq)
    from rx_chain import ENTRY
    assert ENTRY==10 and phase.LATCHED[0]==236
    assert carry.intervals.sample_lower(z,carry.BOARD,irq,ins,root,advance,9573)==101
    print('EARLY_PATHS',len(reachable),sorted(endings),'A<=9573',flush=True)
    return original_t1(z,irq,q,graph,root,ins,advance,response)


def linked(z,irq,q,advance,m):
    r=advance.pending_admission_upper(q,m)
    assert r['charges']==dict(oneNonTimer1CarryIn=1567,currentTimer1BlackoutIncludingEntry=1388,
        oneForegroundBlackout=1000,nextNormalTimer1PrefixIncludingEntry=402,twoResumedInstructions=12)
    # A remains pending. One final lock replaces the last 402-clock
    # prefix. Three mechanical early returns can precede it. Charge a
    # complete extra foreground blackout after each additional RETI.
    assert r['priorCoarseUpperCycles']+4*(1000+6)+3*306+262==9573
    return original_link(z,irq,q,advance,m)


def expanded(fg,fragment,prefix,suffix):
    def elapsed(gap,h,b,cost,tail,j):
        a=1+(h+262)//gap
        m=b//2
        n=a+1+m+2
        kt=1+n+b
        # A returning old T1 can arm only once. Three returns are
        # nested inside each completed fresh T1, never to foreground.
        kf=a+6+b+j
        assert max(kt,kf,1+a+b+2)<=23
        stays=fragment[1+a+b+2]
        leaves=suffix[1+a+b+1]+fg[kf]+m*(400+prefix[kt])+404+j*306
        return 111+6+a*236+cost+tail+max(stays,leaves)

    original_cover(fg,fragment,prefix,suffix)
    for gap,max_short,expected in ((2150,2,16278),(2470,3,16348)):
        direct=[elapsed(gap,4032,0,0,112,j) for j in range(3)]
        prior=[elapsed(gap,8128,1,1402+690,112,j)-4096 for j in range(4)]
        wrap=[elapsed(gap,16384,5,1402+5*690,74,j) for j in range(max_short+2)]
        assert direct==[3708,4016,4324] and direct[1]<4032<=direct[2]
        assert prior==[2819,3129,3436,3746] and max(prior)<4032
        assert wrap[-2]==expected<16384<=wrap[-1]
        print('BYPASS',gap,'direct',direct,'prior',prior,'wrap',wrap,'releaseProof=False')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    with patch.multiple(carry,timer1=inspect_paths,linked=linked,cover=expanded):
        carry.run(*(Path(s).resolve() for s in sys.argv[1:]))
