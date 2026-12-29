"""X44 #2995, one genuine terminal Timer1 after 0x27810 or 0x27812.

Use after wait_deadline.linked and wait_cut.check on the same image.
The short no-cut path still uses the original foreground prices.
"""
from functools import partial
from itertools import permutations
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_tx_fg_terminal as old
from joint import wait_cut as cut, wait_wire as wire

IN,CLI = cut.IN,cut.CLI
B,O,R,READ = wire.B,wire.O,wire.R,wire.READ
COMMON,phase = wire.COMMON,wire.phase
TICKS = 149
ORDERS = tuple(sorted(set(permutations('BOTRRRRR'))))


def anchors(ins):
    op = partial(cut.fault.dms.axes.op,ins)
    assert [op(p) for p in (0xe5f8,0xe5fa,0xe5fe,0xe600,0xe602,0xe608,
                             0xe60c,0xe60e,0xe610,0xe612,0xe616,0xe618,0xe61c)]==[
        ('in','r24, 0x18'),('lds','r25, 0x0071'),('and','r24, r25'),
        ('andi','r24, 0x06'),('breq','.+4'),('lds','r24, 0x0aa2'),
        ('subi','r24, 0x01'),('cpi','r24, 0x06'),('brcc','.+12'),
        ('lds','r24, 0x006f'),('andi','r24, 0xfd'),('sts','0x006f, r24'),
        ('rjmp','.+72')]
    assert [op(p) for p in (0xdc28,0xdc2a,0xdc2c,0xdc30,0xdc32,0xdc34,
                             0xdc5e,0xdc62,0xdc64,0xdc66,0xdb64)]==[
        ('ldi','r28, 0x02'),('and','r24, r24'),('breq','.+8'),('cpi','r24, 0x01'),
        ('brne','.+2'),('ldi','r28, 0x04'),('lds','r18, 0x0071'),('com','r28'),
        ('and','r28, r18'),('sts','0x0071, r28'),('sts','0x0071, r1')]
    assert op(0x2b31a)==('call','0x2aff0')


def foreground(ins,irq,code):
    graph = cut.fault.fg.graph(code)
    _,g,r,c = graph
    op = partial(cut.fault.dms.axes.op,ins)
    chain = cut.marker.chain
    # Every full shutdown writes one of 3, 5 or 6 before the two
    # revocations. The two other jumps to OUT are the no-cut case.
    assert r[0x27830]=={0x2782e,0x2787c,0x2788a}
    chain(r,0x2787a,0x2787c)
    chain(r,0x27888,0x2788a)
    chain(r,0x27830,0x27834,0x27836,0x27838,0x2783c,0x27840,0x27844,cut.END)
    assert [c[p] for p in (0x27838,0xdca0,0xdca6)]==[0x2b444,0xdc1e,0xdc1e]
    assert g[0x2b44e]=={0xdc98}
    chain(r,0xdc98,0xdc9a,0xdc9c,0xdc9e,0xdca0,0xdca4,0xdca6,0xdcaa)
    assert g[0xdc2c]=={0xdc2e,0xdc36} and g[0xdc32]=={0xdc34,0xdc36}
    chain(r,0xdc26,0xdc28,0xdc2a,0xdc2c)
    chain(r,0xdc2c,0xdc2e,0xdc30,0xdc32,0xdc34)
    # Both immediate channel numbers must reach the TIMSK3 update.
    seen = cut.marker.local(g|{0xdc66:set()},[0xdc1e])
    assert 0xdc66 in seen and all(g[p] for p in seen)
    assert {p for p in seen if op(p)[1].startswith('r28,')}=={
        0xdc28,0xdc2e,0xdc34,0xdc64}
    assert [op(p) for p in (0xdc9e,0xdca4)]==[('ldi','r24, 0x00'),('ldi','r24, 0x01')]
    assert seen&c.keys()=={0xdc3e} and c[0xdc3e]==0xdbba
    assert not any('r28' in op(p)[1] for p in cut.fault.ticket.reachable(graph,0xdbba,set()))
    chain(r,0xdc5e,0xdc62,0xdc64,0xdc66)
    assert all(not ((mask&~2&~4)&6) for mask in range(256))
    watched = {0x6e,0x6f,0x71,0xaa2}
    def writes(rows):
        return {p for p in rows if ins[p][1] in ('sts','out','sbi','cbi')
                and int(op(p)[1].split(',')[0],16)+(0 if ins[p][1]=='sts' else 32) in watched}
    body = cut.fault.ticket.reachable(graph,IN,{cut.END,cut.REJECT})
    assert writes(body)=={0x27830,0x1ec6e,0xdc66,0xdb64}
    objects = cut.marker.objects
    assert not any(watched&addresses for addresses in objects.expected().values())
    for v in (22,23,25):
        assert writes(objects.irq.audit(code,v)[1])==({0xdb64} if v==22 else set())
    # Eight positions if the first one was the IN. At direct CLI
    # include one further instruction through the CALL at 2b31a.
    path = (0x2b4ca,0x2b4cc,0x2b4ce,0x2b314,0x2b316,0x2b318,0x2b31a,0x2aff0)
    assert c[cut.END]==path[0]
    assert [ins[p][1] for p in path[:-1]]==['ldi','ldi','call','push','push','movw','call']
    offsets = [0]
    for p,q in zip(path,path[1:]):
        assert c[p]==q if p in c else g[p]=={q}
        offsets.append(offsets[-1]+irq['cost'](ins[p][1]))
    assert tuple(offsets)==cut.OFFSETS+(17,)


def linked(g,start,ins,irq,*_,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    from pwm_sample_state import edge_cycles
    anchors(ins)
    cut.fault.reject_changes(anchors,ins,{0xe600:'r24, 0x04',0xe60e:'r24, 0x05',
        0xe616:'r24, 0xff',0xe61c:'.+68',0xdc28:'r28, 0x04',0xdc34:'r28, 0x02',
        0xdc66:'0x0071, r18',0x2b31a:'0x2b314'})
    old.validate(g,start,ins,irq)
    timer = wire.g.timer
    build = timer.builds.inspect(archive)
    assert build.info['archiveSha256']==timer.m.ARCHIVE and build.parts['elf']==timer.m.ELF
    code = build.flash[:build.text_size]
    timer.check_vectors(code)
    foreground(ins,irq,code)
    assert start[0]==0xe5ba and timer.ENTRY==8
    for terminal in (3,5,6):
        assert (terminal-1)&255<6
    def ticks(branch):
        u,t = start,timer.ENTRY
        pcs = []
        while g[u]:
            assert not u[-1] and u[0] not in pcs
            pcs.append(u[0])
            force = {0xe602:branch,0xe610:0xe612}
            v, = (v for v in g[u] if v[0]==force.get(u[0],v[0]))
            t += edge_cycles(ins,irq['cost'],irq['target'],u,v)
            u = v
        assert {0xe602,0xe608,0xe610,0xe618,0xe61c}<=set(pcs)
        assert not u[-1] and u[0]==0xe6a2 and ins[u[0]][1]=='reti'
        return t+irq['cost']('reti')
    assert (ticks(0xe608),ticks(0xe604))==(TICKS,175)
    return dict(terminal=TICKS,ifMaskSet=175,dispatch=timer.ENTRY,conditional=True,
                firstGapOnly=True,releaseProof=False)


def costs(case,p,price):
    assert p in (IN,CLI) and 719<=price<=795
    # Re-check the separate short route, compare priority before IN,
    # and zero demand in the B prices. No terminal timing discount there.
    full = wire.costs(case,p)
    i = int(p==IN)
    result = full[:i]+tuple(case[1]+cut.OLD+i+price+t for t in (cut.OFFSETS+(17,))[:8-i])
    assert len(result)==8 and all(x-y==795-price for x,y in zip(full[i:],result[i:7],strict=True))
    assert len(ORDERS)==336 and B==(654,740,723,723) and (O,R,READ)==(85,82,33)
    assert not any(mask&COMMON&phase.visible(4,3839) for mask in wire.g.f.cost.geometry()[1:])
    assert result[-1]+max(B)+O+TICKS+5*R<3200
    # Without B, even four RX, T and O finish before byte five.
    # B therefore cannot first need the shortened price at slot eight.
    assert result[-1]+TICKS+O+4*R<2560
    return result


def prefixes(row,t,extra):
    failed = 0
    worst = [0]*5
    def visit(r,b,o,new,cost,mask):
        nonlocal failed
        if not mask:
            return
        tick = row[r+b+o+new]+r*R+cost*b+O*o+TICKS*new
        if tick+READ>=wire.byte(r+3,extra):
            failed |= mask
        else:
            worst[r] = max(worst[r],tick)
            if tick+R>=wire.byte(r+2,extra):
                assert r<4
                visit(r+1,b,o,new,cost,mask)
        if not b:
            visit(r,1,o,new,cost,mask&phase.visible(2,tick))
        if not o:
            visit(r,b,1,new,cost,mask&phase.visible(4,tick))
        if not new and tick>=t:
            visit(r,b,o,1,cost,mask)
    for mask,cost in zip(wire.g.f.cost.geometry(),B,strict=True):
        visit(0,0,0,0,cost,mask&COMMON)
    return failed,worst


def orders(row,t,extra):
    failed = 0
    worst = [0]*5
    for order in ORDERS:
        for region,b in zip(wire.g.f.cost.geometry(),B,strict=True):
            paid = read = 0
            seen = {'B':4096,'O':16384}
            for start,s in zip(row,order,strict=True):
                tick = start+paid
                if s=='T':
                    if tick<t:
                        break
                    paid += TICKS
                    continue
                if s in seen:
                    seen[s] = tick
                    paid += b if s=='B' else O
                    continue
                mask = COMMON&region&phase.mask(seen['B'],seen['O'])
                if not mask:
                    break
                if tick+READ>=(read+2)*640+extra:
                    failed |= mask
                    break
                worst[read] = max(worst[read],tick)
                read += 1
                paid += R
                if tick+R<read*640+(extra if read>=2 else 0):
                    break
            else:
                raise AssertionError(order)
    return failed,worst


def compare(row,t,extra):
    assert t>=cut.AT and 0<=extra<=wire.MAXIMUM
    result = prefixes(row,t,extra)
    assert result==orders(row,t,extra)
    return result


def fallback(case):
    """No queue, marker or lease qualification beyond the supplied TX model."""
    tx = case[1]
    result = {}
    for p,base in ((IN,1785),(CLI,2342)):
        row = costs(case,p,795)
        extra = base+tx-1280
        bad,worst = compare(row,cut.AT,extra)
        assert not bad
        count = compare(row,cut.AT,extra-1)[0].bit_count()
        assert count==tx+(115 if p==IN else 32)
        result[hex(p)] = dict(timer=cut.AT,third=1280+extra,below=count,latestSelections=worst)
    return result


def audit(case,split):
    """Apply the price hypotheses separately. Reopen every common phase."""
    tx = case[1]
    cut.audit(case,split)
    result = {}
    for value in ((719,730) if tx==84 else (730,754,756)):
        m = tx+cut.OLD+value
        floor = m+84
        assert floor<=1532
        for p in (IN,CLI):
            row = costs(case,p,value)
            extra = 0 if p==IN else m+READ+1-1280
            bad,worst = compare(row,floor,extra)
            assert not bad and worst[1]==floor-1
            prev = compare(row,floor-1,extra)[0].bit_count()
            assert prev==4*(floor-1382)
            if p==CLI:
                assert compare(row,floor,extra-1)[0]==COMMON
            result[hex(p),value] = dict(third=1280+extra,timer=floor,tcnt1=2996-floor,
                agePlusCounter=5998-floor,below=prev,latestSelections=worst)
    return [[p,n,data] for (p,n),data in result.items()]


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=4:
        raise SystemExit('wait_terminal.py SOURCE 2995.zip CHECKPOINT.pending')
    root,archive,checkpoint = (Path(s).resolve() for s in sys.argv[1:])
    def inspect(*args):
        assert cut.due.linked(*args,archive=archive)['withoutFallback']==cut.OLD
        print('WAIT_TERMINAL',linked(*args,archive=archive),flush=True)
    cut.due.solo_tx_phase.run(root,archive,follow=inspect)
    print('WAIT_CUT',cut.check(archive,root),flush=True)
    cases,split,_ = cut.pending.read(checkpoint)
    result = {}
    for tx in (74,84):
        case = cases['broad',tx,1][0]
        result[tx] = dict(qualified=audit(case,split),full=fallback(case))
    print(json.dumps(result,sort_keys=True))
