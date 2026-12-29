"""X44 #2995, TCNT1 at STEP/TX after three non-A services.

Use with progress.ready_age, the warm autonomous grid (including preceding
services) and the zero-remainder entry bound. See step_clock.md for scope.
"""
from functools import partial
from pathlib import Path
import sys

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import ready_age as s, zpath_retry as prior

PRE,CLI = 0xe436,0xe438
TESTS = (0xe862,0xe920)
NORMAL = {0xe610:0xe61e,0xe638:0xe63a}


def openings(code,ins,irq):
    op = partial(prior.timer_phase.uart.dms.axes.op,ins)
    _,_,rev,_ = prior.timer.timer_wait.entry.fg.graph(code)
    expected = {CLI:{PRE},PRE:{0xe432,0xe434},0xe434:{0xe432},0xe432:{0xe430},
                0xe430:{0xe408},0xe408:{0xe406}}
    assert all(rev[p]==v for p,v in expected.items())
    assert [op(p) for p in (0xe430,0xe432,0xe434,PRE,CLI)]==[
        ('ldi','r16, 0x02'),('cpse','r24, r1'),('ldi','r16, 0x04'),
        ('in','r10, 0x3f'),('cli','')]
    assert ins[0xe408][1]=='rjmp' and irq['target'](ins[0xe408][2])==0xe430
    assert ins[0xe406][1]=='cpse' and ins[0xe434][0]==2
    assert irq['cost']('in')==irq['cost']('ldi')==1
    assert [op(p) for p in (0xe608,0xe60c,0xe60e,0xe632,0xe636)]==[
        ('lds','r24, 0x0aa2'),('subi','r24, 0x01'),('cpi','r24, 0x06'),
        ('lds','r24, 0x0aa2'),('and','r24, r24')]
    assert ins[0xe610][1]=='brcc' and irq['target'](ins[0xe610][2])==NORMAL[0xe610]
    assert ins[0xe638][:2]==(2,'brne') and NORMAL[0xe638]==0xe638+2


def suffix(h,start,blocked,cost,ret):
    """Stop *before* executing the second last compulsory opening."""
    end, = [u for u in h if not h[u]]
    assert end[0]==0xe6a2
    work = [(end,0,ret)]
    seen = {}
    high = 0
    while work:
        u,n,t = work.pop()
        assert t<=1292 and u!=start
        if seen.get((u,n),-1)>=t:
            continue
        seen[u,n] = t
        n += int(u not in blocked)
        if n==2:
            high = max(t,high)
            continue
        assert h.pred[u]
        work.extend((v,n,t+cost(v,u)) for v in h.pred[u])
    return high


def tails(g,start,ins,irq,blocked):
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    view = nx.subgraph_view(g,filter_edge=lambda u,v:NORMAL.get(u[0],v[0])==v[0])
    h = nx.DiGraph(view.subgraph(nx.descendants(view,start)|{start}))
    end, = [u for u in h if not h[u]]
    assert ins[end[0]][1]=='reti' and irq['cost']('reti')==5
    gates = {u for u in h if u[0] in TESTS}
    assert not nx.has_path(nx.restricted_view(h,gates,[]),start,end)
    # A second traversal counts from each possible last flag test.
    ticks = {}
    for u in gates:
        group = nx.descendants(h,u)|{u}
        assert group<=blocked
        for v in reversed(list(nx.topological_sort(h.subgraph(group)))):
            ticks[v] = max((cost(v,w)+ticks[w] for w in h[v]),default=5)
    prices = sorted(ticks[u] for u in gates)
    assert prices==[87,87,87,96]
    return suffix(h,start,blocked,cost,5),prices[-1]


def limits(entry=198,tail=1292,after=96):
    """Conservative on both sides of the foreground IN."""
    b,a,r,o = max(s.B),s.A,s.R,s.O
    assert (b,a,r,o)==(837,231,82,85)
    assert 0<entry<=198 and 0<tail<=1292 and 0<after<=a
    # Look back from PRE across LDI/CPSE[/LDI]. If a T1 occurred
    # there use its last two guaranteed opportunities instead. Only A
    # can displace an eligible B. Include one service already in progress.
    age = tail+3+b+a
    assert tail+3+a < s.ready.GAP
    # At most two earlier R/O before another B can win at THIRD.
    # No extra e7ba admission without A. A new match needs 4096.
    span = age+b+1+entry+2+2*max(r,o)+4
    assert span<4096
    # Timer1 has priority at PRE. Its carried time can only come from
    # one service and IN, or the tail after a clear second test.
    regular = 177+max(s.charge(1,0,2),s.charge(1,1,1),s.charge(0,1,2))
    no_b = 177+s.charge(0,1,2)
    assert (regular,no_b)==(1178,426)
    assert 177+3*r+84<3*s.BYTE-s.LONG_RX
    prices = dict(timer=after+regular,pwm=b+no_b,other=max(a,r,o,84,111)+regular)
    return dict(entry=entry,priorSuffix=tail,afterTest=after,pwmAge=age,
                pwmSpan=span,clock={k:v+1+entry+4 for k,v in prices.items()})


def linked(g,start,ins,irq,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    build = prior.timer.builds.inspect(archive)
    assert build.info['archiveSha256']==prior.timer.m.ARCHIVE and build.parts['elf']==prior.timer.m.ELF
    openings(build.flash[:build.text_size],ins,irq)
    blocked = irq['admission_blocked_states'](g,ins)
    prior.anchors(ins,irq)
    prior.prior(g,start,ins,blocked)
    prior.current(g,start,ins,irq,archive,blocked)
    tail,after = tails(g,start,ins,irq,blocked)
    assert (tail,after)==(1292,96)
    return limits(198,tail,after)


def check(root,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    prior.nominal(root)
    result = []
    def inspect(g,start,ins,irq,*_):
        result.append(linked(g,start,ins,irq,archive))
    prior.solo_tx_phase.run(root,archive,follow=inspect)
    row, = result
    print('STEP_CLOCK',row,'conditional=True releaseProof=False')
    return row


if __name__=='__main__':
    check(*(Path(x).resolve() for x in sys.argv[1:]))
