"""X44 #2995, actual Z wait and an EEPROM settings fault at 0x1168a.

Use on the same image after wait_stop, wait_terminal and wait_stop_gap.
The conditions are per read. Keep the unshortened no-cut arm.
"""
from functools import cache, partial
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_stop as stop, wait_stop_gap as gap, wait_terminal as term

wire,due,fault = term.wire,stop.due,stop.fault
SET,Z = stop.faults.SET,stop.Z
OFFSETS = (0,2,4,6,7,9,14)
TAILS = dict(positive=612,positive15=605,offHomed16=584)
HEAT = ('any','valid','hotendZero','hotendZeroValid','bedZero','bedZeroValid','bothZero','failed')
# DMS, first E reset, second E reset.
RESET = {'':(25,55,52),'Idle':(23,55,52),'NoDir':(25,36,36),'NoDirIdle':(23,36,36),
         'Long':(25,32,32),'LongIdle':(23,32,32)}
MODES = {key+suffix:(stop.FEES[key][0],*values)
         for key in HEAT for suffix,values in RESET.items()}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in (SET,0x11694,0x1169c,0x1169e,0x116a0,0x116a4,0x116a8,
                             0x116ac,0x116b0,0x116b2)]==[
        ('cli',''),('brcs','.+32'),('breq','.+24'),('ldi','r24, 0x07'),
        ('sts','0x0aa2, r24'),('call','0x2b444'),('call','0x246ba'),('call','0x27732'),
        ('out','0x3f, r29'),('call','0x24546')]
    assert [op(p) for p in range(0x1ec1e,0x1ec2e,4)]==[
        ('lds',f'r{i+24}, 0x{0xa3a+i:04x}') for i in range(4)]
    assert [op(p) for p in range(0x1ec2e,0x1ec38,2)]==[
        ('cpi','r24, 0x28'),('cpc','r25, r1'),('cpc','r26, r1'),
        ('cpc','r27, r1'),('brcc','.+48')]
    assert [op(p) for p in (0x31042,0x31048,0x3104a,0x3104c,0x3104e,0x31050,
                             0x31052,0x28410,0x2842e,0x1fe08)]==[
        ('brge','.+24'),('cp','r18, r1'),('cpc','r19, r1'),('cpc','r20, r1'),
        ('ldi','r24, 0x01'),('cpc','r21, r24'),('brlt','.+8'),('brcc','.+58'),
        ('brcc','.+16'),('breq','.+62')]


def charges(ins,irq,g,r,c):
    """Call prices on the foreground graph indexed by the explicit conditions."""
    from pwm_sample_state import edge_cycles
    edge = partial(edge_cycles,ins,irq['cost'],irq['target'])
    def charge(start,gates=None,sub=None,end=None):
        gates,sub = gates or {},sub or {}
        @cache
        def walk(p):
            if p==end:
                return irq['cost'](ins[p][1])
            if p in sub:
                return sub[p]
            if not g[p]:
                assert end is None and ins[p][1]=='ret'
                return irq['cost']('ret')
            body = charge(c[p],gates,sub) if p in c else 0
            return body+max(edge((p,),(q,))+walk(q) for q in g[p] if q==gates.get(p,q))
        return walk(start)
    idle,stale = {0x1ebd4:0x1ebdc},{0x1ebf2:0x1ebfa}
    assert max(charge(0x1ebce,idle),charge(0x1ebce,stale))==25
    assert charge(0x1ebce,idle|stale)==23
    assert g[0x1ec36]=={0x1ec38,0x1ec68}
    assert [charge(0x1ec1e,x) for x in ({},{0x1ec5c:0x1ec5e},
            {0x1ec3e:0x1ec68},{0x1ec36:0x1ec68})]==[55,52,36,32]
    def calls(mode):
        heater,dms,first,second = MODES[mode]
        common = {0xdc98:heater,0x1ebce:dms}
        return {0x2b444:charge(0x2b444,sub=common|{0x1ec1e:first}),
                0x246ba:charge(0x246ba,sub=common|{0x1ec1e:second}),
                0x27732:charge(0x27732,sub=common)}
    return charge,calls


def fees():
    return {k:712+(h-296)+3*(d-25)+(e-55)+(f-52) for k,(h,d,e,f) in MODES.items()}


def foreground(code,ins,irq):
    graph = fault.fg.graph(code)
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    stop.duty.chain(r,0x1169e,0x116a0,0x116a4,0x116a8,0x116ac,0x116b0,0x116b2)
    assert [c[p] for p in (0x116a4,0x116a8,0x116ac)]==[0x2b444,0x246ba,0x27732]
    assert g[0x2b44e]=={0xdc98} and SET not in stop.faults.revoke.live(graph)
    assert fault.offsets(ins,irq,g,r,c)[SET]==OFFSETS
    watched = {0x38,0x6e,0x6f,0x71,0x84,0x85,0x88,0x89,0x90,0x91,
               0x94,0x95,0x98,0x99,0x9a,0x9b,0xaa2}
    assert not any(watched&addresses for addresses in stop.duty.objects.expected().values())
    def writes(rows):
        return {p for p in rows if ins[p][1] in ('sts','out','sbi','cbi')
                and int(op(p)[1].split(',')[0],16)+(0 if ins[p][1]=='sts' else 32) in watched}
    body = fault.ticket.reachable(graph,SET,{0x116b2,0x116b6})
    assert writes(body)=={0x116a0,0x1ec6e,0xdc66,0xdb64}
    # Until selection seven only six foreground instructions can run.
    more = {0x24546}
    for i in range(6):
        assert not writes(more)
        # discardScans may return at precisely the sixth instruction.
        assert {p for p in more if not g[p]}==({0x24570} if i==5 else set())
        assert i!=5 or op(0x24570)==('ret','')
        more = {q for p in more for q in ([c[p]] if p in c else g[p])}
    charge,calls = charges(ins,irq,g,r,c)
    gates = {0x11694:0x11696,0x1169c:0x1169e}
    assert charge(SET,{0x1169c:0x116b6},end=0x116b8)==17
    result = {k:charge(SET,gates,calls(k),0x116b2) for k in MODES}
    assert result==fees()
    intro = charge(SET,gates,{0x1ebce:25,0xdc98:0,0x116a8:0})
    assert intro==152
    # wait_stop.horizon bounds this same paired revocation with one
    # more cycle of prefix, including all 256 possible prescaler phases.
    horizon = stop.horizon((intro+1,13),61,296)
    return dict(fees=result,minimum=horizon['minimum'][0],intro=intro)


def tails(g,start,ins,irq,archive):
    debt = 5998-1179
    assert debt+84+625+4<0x18e92<1<<24
    table = due.slots.bounds(g,start,ins,irq,unrestricted=True)
    def observe(ins,irq,price,pos,homed):
        assert due.uart.z_prices(ins,irq,price,pos,homed)
        clear = {0x31090:-1,0x31052:0x3105c,0x28410:0x28412}
        assert price(pos|clear)==TAILS['positive']
        assert price(pos|clear|{0xec8a:0xec8c,0x2842e:0x28440})==TAILS['positive15']
        assert [price(d|clear|{0xec8a:0xecc4,0x2842e:0x28440})
                for d in (pos,homed)]==[TAILS['offHomed16']]*2
        assert max(409,522)<min(TAILS.values())
    assert due.wait.bounds(g,start,ins,irq,table,archive,observe=observe)[Z]=={0:625}
    return TAILS


def linked(g,start,ins,irq,*_,archive):
    if not __debug__:
        raise ValueError('Run with assertions enabled')
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x1169e:'r24, 0x08',0x116a4:'0x246ba',0x116ac:'0x246ba',
        0x1ec1e:'r24, 0x0a3b',0x1ec2e:'r24, 0x29',0x1ec36:'.+46',
        0x3104e:'r24, 0x02',0x28410:'.+56',0x1fe08:'.+60'})
    build = fault.builds.inspect(archive)
    assert build.info['archiveSha256']==fault.m.ARCHIVE and build.parts['elf']==fault.m.ELF
    code = build.flash[:build.text_size]
    # Terminal values 7 and 8 take exactly the same masked Timer1 path.
    term.anchors(ins)
    gap.anchors(ins)
    assert all((v-1)>=6 and v and v!=9 for v in (7,8))
    assert gap.TICKS[gap.P]==227
    return dict(**foreground(code,ins,irq),tails=tails(g,start,ins,irq,archive),
                timer=227,firstGapOnly=True,conditional=True,releaseProof=False)


def offsets(pc):
    if pc==SET:
        return OFFSETS
    if pc==term.CLI:
        return term.cut.OFFSETS
    row = stop.FULL[pc]
    return tuple(n-row[0] for n in row)


def check(pc,m):
    """Sufficient bound at all four CLIs, including terminal T and B/O."""
    ticks = {SET:227,term.CLI:149,**gap.TICKS}[pc]
    row = offsets(pc)
    assert 1150<=m<=1448 and len(row)==7 and row[0]==0
    assert all(x<y for x,y in zip(row,row[1:]))
    extra = max(0,m+34-1280)
    # First two selections precede B/O and T, including a tie at 1531.
    floor = m+row[1]+term.R+1
    assert 1179<=floor<=1532 and m+term.READ<1280+extra
    assert floor-1+term.READ<1920+extra
    assert (term.R,term.READ,term.O)==(82,33,85) and term.B==(654,740,723,723)
    regions = wire.g.f.cost.geometry()
    assert len(gap.ORDERS)==210 and term.COMMON.bit_count()==10196
    assert not any(term.COMMON&term.phase.visible(e,1531) for e in (2,4))
    assert not any(term.COMMON&region&term.phase.visible(4,3839) for region in regions[1:])
    assert max(term.B[0]+term.O,*term.B)==740
    end = m+row[-1]+ticks+740+4*term.R
    # Even on the 227-cycle path, TOP cannot be hit a second time.
    assert end<min(2560+extra,2*floor,2996) and 2560+extra<=3839
    worst = [0]*4
    for order in gap.ORDERS:
        for region,b in zip(regions,term.B,strict=True):
            read = paid = 0
            seen = {'B':4096,'O':16384}
            for offset,s in zip(row,order,strict=True):
                tick = m+offset+paid
                if s=='T':
                    if tick<floor:
                        break
                    paid += ticks
                elif s in seen:
                    seen[s] = tick
                    paid += b if s=='B' else term.O
                else:
                    if not term.COMMON&region&term.phase.mask(seen['B'],seen['O']):
                        break
                    assert tick+term.READ<wire.byte(read+3,extra)
                    worst[read] = max(worst[read],tick)
                    read += 1
                    paid += term.R
                    if tick+term.R<wire.byte(read+1,extra):
                        break
            else:
                raise AssertionError(order)
    assert worst[0]==m and max(worst)+term.R<=end
    assert not extra or worst[0]+term.READ==wire.byte(3,extra-1)
    return dict(first=m,third=1280+extra,shift=extra,timer=floor,tcnt1=2996-floor,
                agePlusCounter=5998-floor,selections=worst,end=end)


def audit(case,split):
    """Short unmodified exit, plus the complete fault with actual terminal 7."""
    tx = case[1]
    row = wire.costs(case,SET)
    assert row==tuple(tx+618+712+t for t in OFFSETS) and SET not in split
    all_fees = fees()
    assert len(all_fees)==48 and all(0<x<=712 for x in all_fees.values())
    scenarios = (('any',618),('valid',618),('bothZero',618),('bedZeroValidNoDirIdle',618),
                 ('validNoDirIdle',618),('validNoDirIdle',TAILS['positive15']),
                 ('validNoDirIdle',TAILS['offHomed16']),('bothZeroNoDirIdle',618),
                 ('bothZeroNoDirIdle',TAILS['offHomed16']),('failedNoDirIdle',TAILS['offHomed16']))
    def compare(key,old):
        price = all_fees[key]
        return dict(mode=key,old=old,f1=price,**check(SET,tx+old+price))
    results = [compare(k,n) for k,n in scenarios]
    assert results[0]['timer']==1415+tx and results[0]['third']==1364+tx
    assert results[6]['shift']==tx-18
    separate = [compare('validLongIdle',TAILS['positive15']),compare('bothZeroLongIdle',618)]
    return dict(tx=tx,regular=results,intervalAtLeast40=separate,releaseProof=False)
