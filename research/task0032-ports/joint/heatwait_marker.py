"""X44 #2995, exclude a marked TX during the queued M116 shutdown.

Keep the command dispatcher, completed UART initialization, object and stack
premises of the predecessor. No command injection, reset or other TX writer.
"""
from contextlib import redirect_stdout
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import heatwait_duty as duty, txring
import solo_tx_marker

fault, objects = duty.fault, duty.objects
local, chain, region = duty.local, duty.chain, duty.region
MARK, DISPATCH, PUMP = 0x1069e,0x364c2,0x9df2
PHASE, TERMINAL, START, REPLAY = 0xa9d,0xaa2,0x6cd,0x720


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    assert [op(p) for p in (0x106a8,0x106ac,0x106ae,0x103f4,0x103f8,0x100ae,0x100b2,
                             0x100b4,0x100b6)]==[
        ('call','0x29fd2'),('and','r24, r24'),('brne','.+2'),('lds','r24, 0x0629'),
        ('sbrc','r24, 7'),('lds','r18, 0x0720'),('cpi','r18, 0x03'),('brne','.+28'),
        ('sts','0x0720, r1')]
    assert [op(p) for p in (0x36410,0x36418,0x3641c,0x3641e,0x36426,0x3642a,0x3642c,
                             0x3643e,0x36442,0x36444,0x3645e,DISPATCH,0x34a96)]==[
        ('call','0x70ea'),('call','0x1e684'),('mov','r15, r24'),('cpse','r24, r1'),
        ('call','0xf13c'),('and','r24, r24'),('breq','.+6'),('lds','r24, 0x0a9d'),
        ('cpi','r24, 0x04'),('brne','.+12'),('cpse','r15, r1'),
        ('call','0x341e8'),('call','0xaf78')]
    assert [op(p) for p in (0xf13c,0xf140,0xf144,0xf148,0xf14a,0xf14c,0xf14e,0xf150)]==[
        ('lds','r25, 0x0720'),('lds','r24, 0x04f0'),('cpse','r24, r1'),('andi','r25, 0xfb'),
        ('ldi','r24, 0x01'),('brne','.+2'),('ldi','r24, 0x00'),('ret','')]
    assert [op(p) for p in (0x153c2,0x153c6,0x153e4,0x3778e,0x37da0,0x2819a,0x2831e)]==[
        ('lds','r24, 0x06cd'),('cpse','r24, r1'),('sts','0x06cd, r24'),
        ('sts','0x06cd, r24'),('sts','0x06cd, r1'),('sts','0x0a9d, r24'),
        ('sts','0x0a9d, r24')]
    assert [op(p) for p in (0x9e02,0x9e24,0x9e28,0x9e2c,0x9e3a,0x9e3c,0x9e3e,0x9e40,
                             0x9e42,0x9e44,0x9ee6,0x9ee8,0x9f1e,0x9f20,0x32a94,0x32a98,
                             0x32a9a)]==[
        ('movw','r28, r24'),('lds','r24, 0x06cd'),('cpse','r24, r1'),('lds','r25, 0x0a9d'),
        ('ldi','r24, 0xfe'),('add','r24, r25'),('cpi','r24, 0x05'),('brcs','.+4'),
        ('cpi','r25, 0x0b'),('brne','.+4'),('sbiw','r28, 0x00'),('breq','.+68'),
        ('sbiw','r28, 0x00'),('brne','.+36'),('lds','r24, 0x0a9d'),('cpi','r24, 0x07'),
        ('brcs','.+8')]


def writes(op,rows,addr):
    return {p for p in rows if op(p)[0]=='sts' and op(p)[1].startswith(f'0x{addr:04x},')}


def until(g,start,stops,gates=None):
    """No local return before one of the designated stops."""
    visited = local(g|{p:set() for p in stops},[start],gates)
    assert visited&stops==stops and all(g[p] for p in visited)
    return visited


def replay(ins,irq,code,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    with redirect_stdout(sys.stderr):
        solo_tx_marker.verify(ins,irq['target'])
        txring.publish(code,graph)
        txring.closure()
    # The second producer capacity test succeeds after setting the marker.
    # No dispatch can interleave until the Sending store, even if a TX
    # already retired some of the newly published bytes.
    rows = until(g,MARK,{0x106be},{0x106ae:0x106b2})
    assert rows&c.keys()=={0x106a8} and DISPATCH not in fault.ticket.reachable(graph,0x29fd2,set())
    values = {0xd51c:4,0xf34e:4,0xf39a:1,0x10038:4,0x10440:3,0x104f2:4,
              0x10504:4,0x10596:4,0x105a2:1,0x106be:2,0x36e46:4}
    assert writes(op,ins,REPLAY)==set(values)|{0x100b6}
    for p,value in values.items():
        reg = op(p)[1].split(', ')[1]
        assert r[p]=={p-2} and op(p-2)==('ldi',f'{reg}, 0x{value:02x}')
    # Only Waiting (3) can reach Healthy (0). Waiting requires the TX
    # marker already clear. Neither helper reenters the producer.
    chain(r,0x100ae,0x100b2,0x100b4,0x100b6)
    rows = region(graph,0x103f4,0x10440)
    assert rows&c.keys()=={0x103fc,0x10402} and 0x103fa not in rows
    assert g[0x103f8]=={0x103fa,0x103fc}
    assert all(MARK not in fault.ticket.reachable(graph,c[p],set()) for p in rows&c.keys())
    # Fatal (4) is accepted by dispatchDeferred alone. The mandatory
    # transport check immediately before it forces the terminal latch.
    assert [op(p) for p in (0x7106,0x710a,0x710c,0x710e,0x7110,0x7114,0x7116,0x7118,0x711a,
                             0xf152,0xf156,0xf15a,0xf15e,0xf160,0xf162,0xf166,0xf168,
                             0xf17e,0xf180)]==[
        ('lds','r24, 0x0aa2'),('subi','r24, 0x01'),('cpi','r24, 0x06'),('brcs','.+14'),
        ('call','0xf152'),('and','r24, r24'),('breq','.+6'),('ldi','r24, 0x00'),
        ('call','0x2780a'),('lds','r24, 0x0523'),('cpse','r24, r1'),('lds','r25, 0x0629'),
        ('andi','r25, 0x7f'),('brne','.+28'),('lds','r18, 0x0720'),('cpi','r18, 0x04'),
        ('breq','.+20'),('ldi','r24, 0x01'),('ret','')]
    assert [op(p) for p in (0x27824,0x27828,0x2782a,0x2782c,0x2782e,0x27830)]==[
        ('lds','r24, 0x0aa2'),('subi','r24, 0x01'),('cpi','r24, 0x06'),('brcs','.+58'),
        ('ldi','r24, 0x03'),('sts','0x0aa2, r24')]
    assert local(g,[0xf152],{0xf168:0xf17e})&r[0xf180]=={0xf17e,0xf158}
    assert op(0xf158)==('rjmp','.+38') and g[0xf158]=={0xf180}
    until(g,0x70ea,{0x711a,0x7132},{0x710e:0x7110,0x7116:0x7118})
    until(g,0x2780a,{0x27830},{0x27816:0x27818,0x2781e:0x27820,0x27822:0x27824,0x2782c:0x2782e})
    assert writes(op,fault.ticket.reachable(graph,0x70ea,set()),REPLAY)=={0xd51c}
    # Thus, while the marker is pending, the guard cannot return zero.
    assert g[0xf146]=={0xf150} and g[0xf14c]=={0xf14e,0xf150}
    assert all(n&0xfb for n in (1,2,3))


def owners(ins,code,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    # From the last write setting the start-line owner every local exit
    # crosses its clear. The panel can only cancel an existing owner.
    assert writes(op,ins,START)=={0x3778e,0x37da0,0x153e4}
    chain(r,0x153c2,0x153c6,0x153c8,0x153e2,0x153e4)
    assert g[0x153c6]=={0x153c8,0x153ca}
    until(g,0x3778e,{0x37da0})
    # Consider the last write of a transient completion phase. The
    # terminal latch must remain clear up to the accepted HeatWait fault.
    assert writes(op,ins,TERMINAL)==writes(op,fault.ticket.reachable(graph,0x2ddaa,set()),TERMINAL)
    assert writes(op,ins,PHASE)=={0xb49e,0x156ec,0x274de,0x277cc,0x2819a,0x2831e,
                                  0x2837e,0x32b54,0x32d5a,0x36ed2}
    assert [op(p) for p in (0x36ed0,0x36ed2,0x2837e,0xb49c,0xb4a4,0x28198,0x28314,
                             0x28318,0x2831a,0x2831c,0x28324,0x28326,0x28332,0x2838e,
                             0x28394)]==[
        ('ldi','r24, 0x01'),('sts','0x0a9d, r24'),('sts','0x0a9d, r1'),('ldi','r24, 0x02'),
        ('call','0x280f6'),('ldi','r24, 0x05'),('lds','r19, 0x0a9d'),('cpi','r19, 0x04'),
        ('brne','.+26'),('ldi','r24, 0x03'),('cpi','r19, 0x04'),('brne','.+106'),
        ('jmp','0x280f6'),('ldi','r24, 0x06'),('call','0x27d5a')]
    for p in (0xb49e,0x2819a,0x2831e,0x3778e):
        assert DISPATCH not in fault.ticket.reachable(graph,p,set())
    chain(r,0xb49e,0xb4a2,0xb4a4)
    assert r[0x2831e]=={0x2831c,0x28390} and r[0x28390]=={0x2838e}
    until(g,0x2831e,{0x280f6},{0x28326:0x28328})
    until(g,0x2831e,{0x28394},{0x28326:0x28392})
    # Phase 2/3 means finishing() true. Phase 5/6 means presenting()
    # true. The two comparisons subtract the first of each pair.
    for p,first in ((0x27c90,2),(0x23682,5)):
        assert [op(p+i) for i in (-6,-4,-2,0,2,4,6,8,10)]==[
            ('subi','r24, 0x01'),('cpi','r24, 0x06'),('brcs','.+8'),
            ('subi',f'r25, 0x{first:02x}'),('ldi','r24, 0x01'),('cpi','r25, 0x02'),
            ('brcs','.+2'),('ldi','r24, 0x00'),('ret','')]
    assert [op(p) for p in (0x27c82,0x27c86,0x23676,0x23678,0x2367a,0x2818e,0x28192,0x28194)]==[
        ('lds','r25, 0x0a9d'),('lds','r24, 0x0aa2'),('movw','r30, r24'),
        ('ld','r25, z'),('ldd','r24, z+5'),('call','0x27c82'),('and','r24, r24'),('brne','.+2')]
    until(g,0x280f6,{0x2811e,0x2819a,0x27b06},{0x28194:0x28198})
    for start in (0x2819a,0x27d5a):
        until(g,start,{0x27db0,0x28082})
    until(g,0x27b40,{0x27b06})
    assert r[0x27b06]=={0x2811e,0x28296,0x28082,0x27b80}
    for p in (0x2811a,0x28278,0x2807e):
        assert [op(p),op(p+2)]==[('ldi','r24, 0x9d'),('ldi','r25, 0x0a')]
    assert all(op(p)[0]=='pop' and op(p)[1] not in ('r24','r25') for p in range(0x2827c,0x28296,2))
    # Fourth caller uses the captured pointer at frame Y+1. As in the
    # ownership pass, helpers retain caller locals and preserved registers.
    assert [op(p) for p in (0x27d8e,0x27d90,0x27d96,0x27d98,0x27dac,0x27dae,0x27db0,
                             0x27b44,0x27b78,0x27b7a,0x27b80)]==[
        ('ldi','r18, 0x9d'),('ldi','r19, 0x0a'),('std','y+2, r19'),('std','y+1, r18'),
        ('movw','r24, r28'),('adiw','r24, 0x01'),('call','0x27b40'),('movw','r28, r24'),
        ('ld','r24, y'),('ldd','r25, y+1'),('jmp','0x27b06')]
    assert {p for p in local(g,[0x27d5a]) if op(p)[0]=='std'
            and op(p)[1].split(', ')[0] in ('y+1','y+2')}=={0x27d96,0x27d98}
    assert [op(p) for p in range(0x27b0a,0x27b1e,2)]==[
        ('movw','r28, r24'),('ldd','r24, y+5'),('subi','r24, 0x01'),('cpi','r24, 0x06'),
        ('brcs','.+10'),('ld','r24, y'),('cpi','r24, 0x02'),('brne','.+10'),
        ('ldi','r24, 0x01'),('st','y, r24')]
    assert [op(p) for p in (0x27b24,0x27b26,0x27b28,0x27b2a,0x27b2e,0x27b30,0x27b34,0x27b36)]==[
        ('ld','r24, y'),('cpi','r24, 0x03'),('brne','.+4'),('st','y, r1'),
        ('movw','r24, r28'),('call','0x23676'),('cpse','r24, r1'),('rjmp','.-14')]
    for phase in (2,3,5,6):
        until(g,0x27b06,{0x27b1c if phase==2 else 0x27b2a},
              {0x27b12:0x27b14,0x27b18:0x27b1a if phase==2 else 0x27b24,
               0x27b28:0x27b2a if phase==3 else 0x27b2e,0x27b34:0x27b36})


def dispatch(ins,code,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    # A previous blocked branch bypasses dispatchDeferred, but cannot
    # pass 3645e. The same saved r15 is used at both decisions.
    assert duty.origins(code,graph,0x3645e,15)=={0x3641c}
    assert r[0x36452]=={0x36420,0x3643c,0x36444}
    assert r[0x36462]=={0x3645e} and g[0x36420]=={0x36452}
    chain(r,0x36410,0x36414,0x36418,0x3641c,0x3641e,0x36422,0x36426,0x3642a,0x3642c,0x36434)
    chain(r,0x36434,0x36438,0x3643a,0x3643c,0x3643e,0x36442,0x36444)
    assert [op(p) for p in (0x36434,0x36438,0x3643a,0x3643c)]==[
        ('lds','r24, 0x0aa2'),('subi','r24, 0x01'),('cpi','r24, 0x06'),('brcs','.+20')]
    assert r[0x341e8]=={DISPATCH} and r[0xaf78]=={0x34a96}
    # Therefore every admission has REPLAY=0 and phase 0 or 1. Phase
    # 4 would divert into the outer output instead of dispatch.
    assert 0x36444 in region(graph,0x36410,DISPATCH)
    assert 0x36462 in region(graph,0x36462,DISPATCH)
    assert g[0x36444]=={0x36446,0x36452}
    for lo,hi in ((0x36410,DISPATCH),(0x341e8,0x34a96),(0xaf78,0xbf44),(0xbf44,0xbfac)):
        rows = local(r|{lo:set()},[hi])
        assert lo in rows and all(r[p] for p in rows) and not (rows-{lo})&set(c.values())
        for p in rows&c.keys()-{hi,0x36410,0xbf8a}:
            rows |= fault.ticket.reachable(graph,c[p],set())
        assert not {MARK,0x3778e,0x153e4}&rows and not writes(op,rows,REPLAY)
        # 34226 may set a stop phase. It cannot reach the accepted
        # HeatWait fault since M116 rejects commandsBlocked at entry.
        assert writes(op,rows,PHASE)<={0x274de,0x277cc}
    assert [op(p) for p in (0xbf5e,0xbf62,0xbf64)]==[
        ('call','0x1e684'),('cpse','r24, r1'),('rjmp','.-3948')]


def pump(ins,code,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    body = fault.ticket.reachable(graph,PUMP,set())
    # Last-publication proof applies also to earlier M116 iterations:
    # pick the last publication since command admission. All iterations
    # share the same service body and still end before the outer fault.
    assert not {0x27b06,0x2819a,0x2831e,0x3778e}&body
    assert writes(op,body,START)=={0x153e4}
    assert writes(op,body,PHASE)=={0x156ec,0x274de,0x277cc,0x32b54,0x32d5a}
    assert r[0x1037c]&body=={0x9e46,0x9f3a,0x32acc,0x32ad6}
    # Every transitively nested call supplies a nonzero state. The
    # motion wait selects between 1 and 2, both nonzero.
    assert len(r[PUMP]&body)==11 and r[0xa038]=={0xa032,0xa036}
    for p in ((r[PUMP]&body)-{0xa038})|{0xbf8a,0xa038,0xa030}:
        if p!=0xa038:
            chain(r,p-4,p-2,p)
        else:
            assert r[p-2]=={p-4}
        assert op(p-4)[0]=='ldi' and op(p-4)[1] in {f'r24, 0x{x:02x}' for x in range(1,5)}
        assert op(p-2)==('ldi','r25, 0x00')
    assert g[0xa032]=={0xa038} and r[0xa032]=={0xa030}
    for p in (0x9ee8,0x9f20):
        rows = region(graph,0x9e02,p)
        assert {k for k in rows if 'r28' in op(k)[1] or 'r29' in op(k)[1]}=={
            0x9e02,0x9e4a,0x9e4e,p-2}
    assert op(0x9e4a)==('sbiw','r28, 0x00') and op(0x9e4e)==('movw','r24, r28')
    gates = {0x9e28:0x9e2c,0x9e40:0x9e42,0x9e44:0x9e4a,
             0x9ee8:0x9eea,0x9f20:0x9f46,0x32a9a:0x32aa4}
    for phase in (0,1):
        assert (phase-2)&255>=5 and phase!=11 and phase<7
    assert all(q in g[p] for p,q in gates.items())
    guarded = None,g|{p:{q} for p,q in gates.items()},r,c
    assert {MARK,0x1037c}<=body
    assert not {MARK,0x1037c}&fault.ticket.reachable(guarded,PUMP,set())
    assert MARK not in fault.ticket.reachable(graph,0x2780a,{0x27812})


def check_graph(code,ins,irq,g,r,c):
    out = duty.check_graph(code,ins,irq,g,r,c)
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x103f8:'r24, 6',0x100b2:'r18, 0x02',0x106ae:'.+4',
        0x36426:'0xf152',0x3645e:'r16, r1',0xf148:'r25, 0xfd',0x153c6:'r24, r2',
        0x37da0:'0x06cd, r24',0x9e24:'r24, 0x06cc',0x9e3e:'r24, 0x06',
        0x9ee6:'r28, 0x03',0x9f20:'.+34',0x32a98:'r24, 0x06'})
    graph = None,g,r,c
    assert not any({START,PHASE,TERMINAL,REPLAY,0x629}&s for s in objects.expected().values())
    replay(ins,irq,code,graph)
    owners(ins,code,graph)
    dispatch(ins,code,graph)
    pump(ins,code,graph)
    assert out['unsettledByTX']['74']==[] and out['heatWaitByLoss'][1]==783
    assert 74+386+783+33==1276 and 84+386+719+33==1222
    out.update(markerExcluded=True,queuedM116TX=74,
               markerPremises=['completed initialization','regular command dispatch',
                               'exclusive UART and print object ownership','no intervening reset'])
    return out


def check(archive,root):
    if not __debug__:
        raise RuntimeError('Assertions required')
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    with patch.object(fault,'check_graph',partial(check_graph,code)):
        return fault.prepare(archive,root)


if __name__=='__main__':
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    print(json.dumps(check(archive,root),sort_keys=True))
