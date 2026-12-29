"""X44 #2995, arbitrary TX at THIRD before settings or foreground faults.

Use with step_retry, step_terminal, step_peers and step_third_z. A
nonnegative Z epoch is sufficient for the two IN sites when E has room.
The unconditional union is retained, including the long Z request.
"""
from functools import partial, reduce
from operator import or_
from pathlib import Path
import sys
import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import step_third_z as z

h,f,s = z.h,z.h.f,z.s
IN = (0x11688,0x27810)
SITES = (IN[0],IN[0]+2,IN[1],IN[1]+2)
PREV = {0x11684:0x11682,0x11688:0x11684,0x1168a:0x11688,
        0x2780e:0x2780c,0x27810:0x2780e,0x27812:0x27810}
PRICE = dict(zero=271,marked=255,age=212,flag=364,long=386)


def anchors(ins):
    op = partial(s.retry.slots.axes.op,ins)
    assert [op(p) for p in (0x11682,0x11684,0x11688,0x1168a,0x2780c,
                            0x2780e,0x27810,0x27812)]==[
        ('ldi','r24, 0x01'),('sts','0x04be, r24'),('in','r29, 0x3f'),('cli',''),
        ('push','r29'),('mov','r29, r24'),('in','r28, 0x3f'),('cli','')]
    assert [op(p) for p in (0xe93e,0xe942,0xe618)]==[
        ('lds','r24, 0x006f'),('ori','r24, 0x02'),('sts','0x006f, r24')]
    assert op(0x2d278)==('sbis','0x16, 1') and op(0x2d216)==('cli','')


def limits():
    # Allow any of the peer vectors at any of the three earlier slots,
    # including a previous TX. No first-offer or backlog restriction.
    counter = 4+1567+2+196+2+2*1567
    assert counter==4905 and counter+84+175+231+386+160+4<32768<61000
    # In a failing order A must precede the old Z test. Even with
    # no earlier service at either NOP this exceeds the 512 threshold.
    low = 8+118+169+46+61+121-4
    assert low==519 and z.bounds()['withA']==639
    return dict(clock=counter,sampleWithA=low,ageWithA=512-low,
                preCLI=list(map(hex,IN)),conditional=True,releaseProof=False)


def linked(g,start,ins,irq,archive):
    """Previous admission, TIMER1_COMPA restore and the single foreground IN."""
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    from pwm_sample_state import edge_cycles
    anchors(ins)
    s.zpath_retry.timer_phase.uart.reject_changes(anchors,ins,{
        0x11684:'0x0aa2, r24',0x11688:'r29, 0x3c',0x2780e:'r29, r25',
        0x27810:'r28, 0x3d',0xe618:'0x006f, r25',0xe942:'r24, 0x01'})
    timer = h.s.pwmprice.timer
    build = timer.builds.inspect(archive)
    assert build.info['archiveSha256']==timer.m.ARCHIVE and build.parts['elf']==timer.m.ELF
    _,_,rev,_ = timer.timer_wait.entry.fg.graph(build.flash[:build.text_size])
    assert all(rev[p]=={q} for p,q in PREV.items())
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    assert [cost((PREV[p],),(p,)) for p in SITES]==[2,1,1,1]
    assert all(PREV[p+2]==p and ins[p][0]==2 for p in IN)
    assert ins[0xe944][1]=='rjmp' and irq['target'](ins[0xe944][2])==0xe618
    assert min(13,128-115)>2
    node = partial(s.retry.retire.node,g)
    end = node(0xe6a2)
    for pc in (s.retry.E,s.retry.FLAG):
        at = node(pc)
        tail = g.subgraph(nx.descendants(g,at)|{at})
        assert [u for u in tail if not tail[u]]==[end]
        restore = [s.retry.retire.node(tail,p) for p in (0xe93e,0xe942,0xe944,0xe618)]
        assert all(set(tail[u])=={v} for u,v in zip(restore,restore[1:]))
        assert not nx.has_path(nx.restricted_view(tail,[restore[0]],[]),at,end)
    # The terminal byte is zero at e884 by step_grant_entry. Repeat
    # the 169-clock minimum of step_peers independently at all four PCs.
    rules = s.retry.slots.axes.adc.MOVING|{0xe884:0xe8ae}
    view = nx.subgraph_view(g,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
    assert nx.shortest_path_length(view,node(s.NOP),node(s.STEP),
                                  weight=lambda a,b,d:cost(a,b))==169
    return limits()


def bad(row,tx,mask,*,old=386,verify=True):
    """This projection shortens only the row without any new Timer1."""
    prices,times,when,slots,a,o = row
    if old!=386:
        assert when==(7,0) and times[0]==175 and times[1]>177
        times = (175,)+tuple(t-(386-old) for t in times[1:])
    result = {}
    for region,b in zip(f.cost.geometry(),prices,strict=True):
        args = times,when,b,tx,1,region&mask,slots,a,o
        data = f.failures(*args)
        if verify:
            other = f.independent(*args)
            assert f.dominates(data,other) and f.dominates(other,data)
        for corner,bits in data.items():
            result[corner] = result.get(corner,0)|bits
    return result


def responses(proof,case,split,p,*,verify=True):
    assert case[:3] in (('broad',74,1),('broad',84,1))
    tx,key = case[1],(h.THIRD,p)
    assert p in SITES and p not in split and p not in case[5]
    assert case[10][h.THIRD]=={1:561,2:563} and case[11][h.THIRD]==(175,177)
    # Re-open every common phase. All returns with a new Timer1 and
    # all orders with the extra e7ba admission are already covered.
    check = partial(bad,tx=tx,mask=h.ready_grid.COMMON,verify=verify)
    critical, = (row for row in proof.timelines(case,key,split) if check(row))
    b,times,when,slots,a,o = critical
    assert b==(654,738,723,723) and (a,o)==(231,85)
    assert times==(175,)+tuple(561+t for t in case[4][p][:6])
    assert when==(7,0) and slots==1+int(p in IN)
    def phases(n):
        data = check(critical,old=n)
        # 397 is the minimum after the old RETI (step_third_z).
        # With one old opening, this A has to win at STEP.
        assert set(data)<={(tx+175,f.LIMIT)} and tx+175<397
        return reduce(or_,data.values(),0)
    # A marked E or a FLAG retry restores OCIE1A with a sticky match.
    # After one IN, the new Timer1 must win before the CLI. This
    # eliminates the sole critical row. At CLI itself keep the
    # full foreground price including the stop sequence.
    masks = {kind:0 if p in IN and kind in ('marked','flag') else phases(old)
             for kind,old in PRICE.items()}
    assert masks['long']==case[3][key] and all(not b & ~masks['long'] for b in masks.values())
    return masks


def qualify(case,split,caps,*,verify=True):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    proof = h.s.pwmprice.Proof(h.s.pwmprice.timer.Proof(caps))
    return {hex(p):{k:m.bit_count() for k,m in responses(proof,case,split,p,verify=verify).items()}
            for p in SITES}
