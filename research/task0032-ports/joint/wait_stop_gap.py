"""X44 #2995, actual Timer1 reentry during a motion or pressure fault.

Use after wait_terminal.linked and wait_stop.linked on the same image.
Keep the no-cut alternatives separate and use only the checked F1 limits.
"""
from functools import cache, partial
from itertools import permutations

from joint import wait_stop as stop, wait_terminal as term

M,P = stop.STOPS
TICKS = {M:149,P:227}
COMMON,phase = term.COMMON,term.phase
B,O,R,READ = term.B,term.O,term.R,term.READ
ORDERS = tuple(sorted(set(permutations('BOTRRRR'))))


def anchors(ins):
    op = partial(stop.fault.dms.axes.op,ins)
    assert [op(p) for p in (0x246e2,0x246f0,0x246f2,0x246ea,0x246ec,0x3307c,0x3307e,
                             0x33082,0x3308c,0x33120)]==[
        ('brne','.+12'),('ldi','r24, 0x01'),('sts','0x0aa2, r24'),('out','0x3f, r28'),
        ('pop','r28'),('ldi','r24, 0x08'),('sts','0x0aa2, r24'),('call','0xdc98'),
        ('call','0x1ec84'),('out','0x3f, r17')]
    assert [op(p) for p in (0xe63c,0xe640,0xe642,0xe656,0xe658,0xe65a,0xe65e,0xe662)]==[
        ('lds','r24, 0x0aa2'),('cpi','r24, 0x09'),('brne','.+2'),('ldi','r24, 0xb8'),
        ('ldi','r25, 0x0b'),('sts','0x0089, r25'),('sts','0x0088, r24'),('sbic','0x16, 1')]


def linked(g,start,ins,irq,*_,archive):
    from pwm_sample_state import edge_cycles
    if not __debug__:
        raise ValueError('Run with assertions')
    anchors(ins)
    stop.fault.reject_changes(anchors,ins,{0x246f0:'r24, 0x08',0x3307c:'r24, 0x09',
        0xe640:'r24, 0x08',0xe642:'.+4',0xe658:'r25, 0x00',0xe65e:'0x0089, r24'})
    timer = term.wire.g.timer
    build = timer.builds.inspect(archive)
    assert build.info['archiveSha256']==timer.m.ARCHIVE and build.parts['elf']==timer.m.ELF
    code = build.flash[:build.text_size]
    graph = stop.fault.fg.graph(code)
    _,edges,r,c = graph
    op = partial(stop.fault.dms.axes.op,ins)
    chain = stop.duty.chain
    chain(r,0x246f0,0x246f2,0x246f6,0x246fa,0x246fe)
    assert edges[0x246fe]=={0x246ea} and c[0x246f6]==0x2b444
    assert edges[0x2b44e]=={0xdc98}
    chain(r,0x3307c,0x3307e,0x33082,0x33086,0x3308a,0x3308c)
    assert c[0x33082]==0xdc98
    watched = {0x6e,0x6f,0x71,0x84,0x85,0x88,0x89,0xaa2}
    assert not any(watched&s for s in stop.duty.objects.expected().values())
    def writes(rows):
        return {p for p in rows if ins[p][1] in ('sts','out','sbi','cbi')
                and int(op(p)[1].split(',')[0],16)+(0 if ins[p][1]=='sts' else 32) in watched}
    for v in (22,23,25):
        assert writes(stop.duty.objects.irq.audit(code,v)[1])==({0xdb64} if v==22 else set())
    # Check every instruction through the seventh foreground opening.
    for p,end,store in ((0x246f0,0x246ec,0x246f2),(0x3307c,0x33122,0x3307e)):
        body = stop.fault.ticket.reachable(graph,p,{end})
        assert writes(body)=={store,0xdc66,0xdb64,0x1ec6e}
    assert r[0x246cc]=={0xa9c8,0x1c866,0x1ca02}
    assert [ins[p][1] for p in (0xa9cc,0xa9d0,0xa9d4,0xa9d6,0xa9d8)]==[
        'lds','lds','adiw','pop','pop']
    assert [ins[p][1] for p in range(0x1ca06,0x1ca10,2)]==['pop']*5
    assert [ins[p][1] for p in range(0x1c86a,0x1c87a,2)]==[
        'adiw','in','cli','out','out','out','pop','pop']
    assert not writes(range(0x1c86a,0x1c87a,2))
    assert [ins[p][1] for p in range(0x33122,0x33130,2)]==['ldi']*6+['call']
    def longest(flag):
        gates = {0xe602:0xe608,0xe610:0xe61e,0xe638:0xe63c,0xe642:0xe646,0xe662:flag}
        seen = set()
        @cache
        def visit(u):
            assert not u[-1]
            seen.add(u[0])
            if not g[u]:
                assert u[0]==0xe6a2 and ins[u[0]][1]=='reti'
                return irq['cost']('reti')
            return max(edge_cycles(ins,irq['cost'],irq['target'],u,v)+visit(v)
                       for v in g[u] if v[0]==gates.get(u[0],v[0]))
        result = visit(start)+timer.ENTRY
        assert gates.keys()<=seen and writes(seen)=={0xe65a,0xe65e}
        return result
    assert term.TICKS==TICKS[M] and longest(0xe664)==TICKS[P] and longest(0xe666)==221
    return dict(motion=TICKS[M],pressure=TICKS[P],clear=221,top=3000,
                conditional=True,releaseProof=False)


def horizon():
    """One Timer1 at most even though the pressure path leaves OCIE1A set."""
    assert len(ORDERS)==210 and COMMON.bit_count()==10196
    assert (B,O,R,READ)==((654,740,723,723),85,82,33)
    regions = term.wire.g.f.cost.geometry()
    assert not any(COMMON&phase.visible(event,1531) for event in (2,4))
    assert not any(COMMON&x&phase.visible(4,2559) for x in regions[1:])
    assert max(B[0]+O,*B)==740
    # Without a new T, three RX finish before any B or O can intervene.
    last = max(1246+v[2]-v[0]+2*R for v in stop.FULL.values())
    assert last==1417 and last+R<1532<1920
    # With T>=1179, the first compare is no earlier than 1179
    # (including the four-cycle allowance). Old TOP >= T+4.
    # The pressure rewrite is complete well before another match on
    # that TOP. A fresh period on TOP=3000 exceeds the whole horizon.
    assert last+max(TICKS.values())<2*1179 and 3000-4>2560
    return last


def orders(row,p,t):
    """Actual T at most once. Enumerate through the last possible RX."""
    failed = 0
    worst = [0]*4
    for order in ORDERS:
        for region,b in zip(term.wire.g.f.cost.geometry(),B,strict=True):
            paid = read = 0
            seen = {'B':4096,'O':16384}
            for start,s in zip(row,order,strict=True):
                tick = start+paid
                if s=='T':
                    if tick<t or not COMMON&region&phase.mask(seen['B'],seen['O']):
                        break
                    assert tick<=1417
                    paid += TICKS[p]
                elif s in seen:
                    seen[s] = tick
                    paid += b if s=='B' else O
                else:
                    bits = COMMON&region&phase.mask(seen['B'],seen['O'])
                    if not bits:
                        break
                    if tick+READ>=(read+2)*640:
                        failed |= bits
                        break
                    worst[read] = max(worst[read],tick)
                    read += 1
                    if tick+R<read*640:
                        break
                    paid += R
            else:
                raise AssertionError(order)
    return failed,worst


def check(p,m):
    """M = TX + old return + F1. No early reentry discount."""
    assert p in TICKS and 1100<=m<=1246
    row = tuple(m+x-stop.FULL[p][0] for x in stop.FULL[p])
    assert m+READ<1280
    # If T wins before RX2, there must still be no B/O at the
    # delayed second selection. Otherwise postpone T until after it.
    second = row[1]+R
    delayed = row[2]+R+TICKS[p]
    floor = max(1179,1+(m if delayed<1532 else second))
    assert (floor>second or delayed<1532) and second<1532
    assert row[-1]+TICKS[p]+740+2*R+READ<2560
    end = row[-1]+TICKS[p]+740+4*R
    assert end<2560
    bad,worst = orders(row,p,floor)
    assert not bad and worst[0]==m and worst[1]<1532 and max(worst)+R<=end
    prev = orders(row,p,floor-1)[0].bit_count() if floor>1179 else None
    assert prev is None or prev>0
    return dict(first=m,earliest=floor,tcnt1=2996-floor,agePlusCounter=5998-floor,
                selections=worst,end=end,below=prev)


def audit(case,split):
    """Use after wait_stop.audit on this pair of prices and split."""
    assert case[:3] in (('broad',84,1),('broad',74,1))
    tx = case[1]
    result = {}
    for i,p in enumerate(stop.STOPS,1):
        term.wire.costs(case,p)
        # Even with the original 625 the no-cut path ends before T.
        assert tx+625+stop.SHORT[p][1]+R<1179
        assert tx+625+stop.SHORT[p][1]+2*R<1280
        fee = stop.FEES['bedZeroValid'][i]
        assert stop.f.covered(stop.trial(case,split,p,fee),1,1)
        result[hex(p)] = dict(bedZeroValid=check(p,tx+618+fee),boundary=check(p,1246))
    assert result[hex(M)]['boundary']['earliest']==1247
    assert result[hex(P)]['boundary']['earliest']==1330
    return dict(tx=tx,lastTimer=horizon(),cases=result,conditional=True,releaseProof=False)
