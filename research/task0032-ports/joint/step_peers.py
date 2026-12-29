"""X44 #2995, the five other first-ready STEP pairs, including the IN.

Use with step_terminal, step_clock, step_retry, step_capacity, step_grant,
step_wire and the three occupied NOPs of ready_age. See step_peers.md.
"""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import late, step_terminal, step_wire as wire, timer_retire

s,g,f = wire.s,wire.g,wire.f
gate,grant,capacity = wire.gate,wire.grant,wire.e
STEP,PRE = s.STEP,grant.grant_clock.PRE
PEERS = (0xe432,0xe434,PRE,0xf08a,0x2b4f6)


def clocks(one=2,two=4):
    """Use the immediate predecessor, plus two opportunities before it."""
    assert 1<=one<=2 and 2<=two<=4
    prev = gate.c.limits(196)
    assert (prev['priorSuffix'],prev['afterTest'])==(1292,96)
    b = max(s.B)
    assert (b,s.A,s.R,s.O,s.later.AFTER)==(837,231,82,85,2321)
    # A previous B cannot be charged again by the third NOP.
    assert 1292+two+s.A<s.later.AFTER
    age = 1292+two+b+s.A
    span = age+b+one+196+2+2*s.O+4
    assert span<4096
    ordinary = 177+max(s.charge(1,0,2),s.charge(1,1,1),s.charge(0,1,2))
    no_b = 177+s.charge(0,1,2)
    assert (ordinary,no_b)==(1178,426)
    # If A was selected just before the last instruction, the next A
    # cannot come early enough to participate in any failing prefix.
    after_a = s.later.AFTER-one-196-ordinary
    assert after_a>472
    clock = one+196+4+max(96+ordinary,b+no_b,max(111,84,s.O,s.R)+ordinary)
    assert clock+1407+4<3000 and clock+84+386+160+4<32768
    return dict(pwmSpan=span,clock=clock,afterA=after_a)


def comparison(early=169):
    """A after IN, then the short zero-remainder E return with Z due."""
    assert early==169 and capacity.HEAD[2]==(116,129,131) and capacity.ZERO==140
    top = 118+early+3*66+61+min(capacity.HEAD[2])+48+160-4
    span = capacity.ZERO-48+1+s.A+516+172+4-160
    assert top==866>span==856 and top>512
    # For B or O first becoming pending after the previous opening,
    # even a two-clock CPSE fits the age bound. A long grant excludes e604.
    assert 2<13 and 2+111+170+4<=wire.PRE==312
    return [top,span]


def linked(g,start,ins,irq,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    timer = capacity.s.pwmprice.timer
    build = timer.builds.inspect(Path(archive))
    assert build.info['archiveSha256']==timer.m.ARCHIVE and build.parts['elf']==timer.m.ELF
    _,_,rev,_ = timer.timer_wait.entry.fg.graph(build.flash[:build.text_size])
    op = partial(late.op,ins)
    assert [op(p) for p in PEERS]==[
        ('cpse','r24, r1'),('ldi','r16, 0x04'),('in','r10, 0x3f'),
        ('in','r29, 0x3f'),('in','r14, 0x3f')]
    assert set(timer_retire.CLI)=={p+2 for p in PEERS[-2:]}
    # Up through both restorations of SREG (and one call instruction
    # if selection after OUT is deferred), no intervening timer owner.
    timer_retire.foreground(ins,irq)
    capacity.s.ownership(ins,irq)
    bounds = []
    for pc in PEERS:
        for path in step_terminal.prior(rev,ins,pc):
            q,a,b = [int(p,16) for p in path]
            assert rev[b] and all(ins[p][1] in ('mov','call','ldd','cpse','rjmp') for p in rev[b])
            # A CALL continuation is an ordinary RET, not a RETI.
            cost = lambda x,y: late.cycles(ins,irq,(x,),(y,))
            bounds.append((cost(q,pc),cost(a,q)+cost(b,a)))
    assert len(bounds)==7
    one,two = map(max,zip(*bounds))
    assert (one,two)==(2,4)
    node = partial(capacity.s.retry.retire.node,g)
    first,step = node(capacity.s.NOP),node(STEP)
    rules = late.ready.adc.MOVING|{0xe884:0xe8ae}
    view = nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    low = nx.shortest_path_length(view,first,step,weight=lambda u,v,d:late.cycles(ins,irq,u,v))
    return dict(**clocks(one,two),early=low,comparison=comparison(low),releaseProof=False)


def failures(row,tx,mask,verify,offset=0):
    """Open the entire common region. Also test a uniform wire offset."""
    prices,times,when,slots,a,o = row
    assert 0<=offset<=25 and not mask&((1<<offset)-1)
    result = {}
    for region,cost in zip(f.cost.geometry(),prices,strict=True):
        bits = mask&region
        if not bits:
            continue
        moved = bits>>offset
        assert not moved&~(region&g.COMMON)
        args = times,when,cost,tx-offset,1,moved,slots,a,o
        data = f.failures(*args)
        if verify:
            other = f.independent(*args)
            assert f.dominates(data,other) and f.dominates(other,data)
        for key,value in data.items():
            result[key] = result.get(key,0)|(value<<offset)
    return result


def short(row,old,fg=516,credit=0):
    """Undo the old four-clock credit. The timer only starts at slot i."""
    prices,times,(i,t),slots,a,o = row
    assert 0<=i<7 and times[i]-t==166 and 1<=old<=271
    assert credit in (0,2) and (not credit or i==1 and old>=256)
    assert fg==516 or i==1 and t==903 and 392<=fg<516
    drop = 386-old
    curve = tuple(x-drop+(4-credit+fg-516 if j>=i else 0) for j,x in enumerate(times))
    return prices,curve,(i,t-drop+fg-516),slots,a,o


def replay(proof,case,split,verify):
    table = grant.grant_clock.restrict(case)
    assert table[10][STEP]=={0:386} and table[12]==13
    assert not set(PEERS)&(table[5].keys()|split.keys())
    tx = case[1]
    result = {}
    selected = []
    for pc in PEERS:
        key = STEP,pc
        assert table[3][key] and not table[3][key]&~g.COMMON
        initial = remaining = last_a = last_t = 0
        for row in proof.timelines(table,key,split):
            prices,times,(i,t),slots,a,o = row
            bad = failures(row,tx,g.COMMON,verify)
            if not bad:
                continue
            assert 1<=i<=(3 if pc<=PRE else 1)
            assert (a,o)==(231,85)
            for (x,y),bits in bad.items():
                assert x<=472 and y<=1407
                initial |= bits
                last_a,last_t = max(last_a,x),max(last_t,y)
            # The long path is excluded by clocks(). With a flag at
            # commit, T1 would have won immediately after the first
            # foreground instruction. Only short unmarked retries remain.
            if times[i]-t==198:
                continue
            left = failures(short(row,271),tx,g.COMMON,verify)
            if not left:
                continue
            assert pc==PRE and (i,t,slots,prices)==(1,903,7,gate.QUIET)
            assert not failures(short(row,241),tx,g.COMMON,verify)
            assert not failures(short(row,271,392),tx,g.COMMON,verify)
            assert set(left)=={(tx+272,tx+1019)}
            assert tuple(v-t+4 for v in times[1:4])==(170,171,172)
            selected.append(row)
            for bits in left.values():
                remaining |= bits
        result[hex(pc)] = [initial.bit_count(),last_a,last_t,remaining.bit_count()]
    assert [v[0] for v in result.values()]==[165-4*(84-tx),161-4*(84-tx)]+3*[10196]
    assert [v[-1] for v in result.values()]==[0,0,10196,0,0] and selected
    return result,selected


def deadline(tx,old,fg,a=231):
    """A wins after IN. The three RX use the three new NOPs."""
    assert tx in (74,84) and 1<=old<=271 and 392<=fg<=516 and 0<a<=231
    assert not g.COMMON&(s.phase.visible(2,1531)|s.phase.visible(4,1531))
    first = tx+old+1
    # If R itself won after IN, the first gap would precede RX2.
    assert first+s.R<s.BYTE
    times = [first+a+fg+168+j*(1+s.R) for j in range(3)]
    assert times[-1]+s.R<=1519<1532<3*s.BYTE<s.later.AFTER
    assert all(t+wire.READ<(j+2)*s.BYTE for j,t in enumerate(times[1:],1))
    return max(0,times[0]+wire.READ-1279),times[-1]+s.R


def profile(tx,old,rx_age,age):
    """Charge IN and the intervening A before the first TOV3 test."""
    mask = gate.eligible(rx_age,age)
    assert not mask&(s.phase.visible(2,2527)|s.phase.visible(4,2463))
    total = need = latest = 0
    for r in range(64):
        fg = grant.cap(tx,old,(r-1-s.A)%64)
        extra,_ = deadline(tx,old,fg)
        bits = wire.histories(rx_age,age,extra)&grant.residue_mask(r)
        if bits:
            total += bits.bit_count()
            need = max(need,extra)
            latest = max(latest,tx+old+1-(tx+old+1-r)%64)
    assert total<=mask.bit_count()
    return dict(old=old,open=total,extra=need,requireFlag=latest+1,
                requireSelection=tx+old+2 if total else 1)


def qualify(proof,case,split,*,verify=True):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    name,tx,first = case[:3]
    assert name=='recent' and tx in (74,84) and first==1
    clocks()
    comparison()
    initial,rows = replay(proof,case,split,verify)
    off,early,due = capacity.bounds()['zero']
    assert max(off+early)==241 and due==[256,269,271]
    large = gate.eligible(*wire.AGES[1])
    assert not gate.eligible(*wire.AGES[0])&~large
    limits = []
    for old in due:
        for fg in (501,516):
            d,end = deadline(tx,old,fg)
            limits.append([old,fg,d,end])
            for row in rows:
                fixed = short(row,old,fg,2)
                assert not failures(fixed,tx,large,verify,d)
                if d:
                    assert failures(fixed,tx,large,verify,d-1)=={(tx+old+2-d,tx+old+fg+s.A+2-d):large}
    conditions = [dict(rx=rx,age=h,due=[profile(tx,old,rx,h) for old in due])
                  for rx,h in (*wire.AGES,(223,1523),(224,1523),(0,0))]
    return dict(tx=tx,peers=initial,limits=limits,conditions=conditions,
                noSimultaneousRetry=0,conditional=True,firstGapOnly=True,releaseProof=False)
