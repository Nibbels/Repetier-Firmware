"""X44 #2995, the first COMPA before applyCurrentSettings changes TIMER0.

Use check(archive,root) before Proof, with the qualified joint inputs.
"""
from functools import partial
from hashlib import sha256
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_auto_uart_clock as interval
import solo_qual_startup
from joint import fgwait_motors as motors, restore_idle, zpath_split

fault = motors.fault
PAIRS = {(0xec24,0xa95a),(0xec26,0xa958)}
FILES = ('EepromZoneLayout.h','EepromZonePatch.h','EepromZoneSession.h','EepromZoneRuntime.cpp')
SOURCE = '885692e89c43fbc6815737d8fe2ae0017db59f148f6d5ac7933181ff5b0ac3a3'
CALLERS = {0x12a1c,0x1ae02,0x1c71a,0x1e0ca,0x3617c}


def host_edit(root):
    """The host edit and its publication iterate over the same block."""
    data = b''.join((Path(root)/'Repetier'/name).read_bytes() for name in FILES)
    if not __debug__ or sha256(data).hexdigest()!=SOURCE:
        raise ValueError('Different M206 publication paths')
    # See zmove.md for the source link from the optional PID identity
    # to the same block as the first edit. Neither can add a motion bit.
    assert b'edits[1].pos!=address(id)+PayloadOffset+tag' in data
    assert b'mask|=blockBit(id)' in data
    assert b'if(!(mask&blockBit(id))) continue;' in data
    for block in range(1,22):
        motion = 1<=block<=6 or block in (17,18)
        assert motion == (((block-1)&255)<6 or ((block-17)&255)<2)
        assert not motion or (block&0xfd)!=8
        mask = 1<<block
        assert [i for i in range(1,22) if mask & (1<<i)]==[block]


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    for start,branch in ((0x1d848,'.+32'),(0x1dbba,'.+54')):
        assert [op(start+d) for d in (0,2,4,8,10)]==[
            ('ldi','r24, 0x01'),('ldi','r25, 0x00'),('call','0x9f90'),
            ('and','r24, r24'),('breq',branch)]
    assert [op(p) for p in (0x12602,0x12606,0x12608,0x126be,0x126cc,
                             0x125ee,0x125f0,0x125f2,0x126f2,0x126f4)]==[
        ('call','0x117e8'),('and','r24, r24'),('brne','.+2'),('call','0x7b70'),
        ('rjmp','.+152'),('mov','r24, r7'),('andi','r24, 0xfd'),('cpi','r24, 0x08'),
        ('ldi','r17, 0xef'),('add','r17, r7')]
    assert [op(p) for p in range(0x12756,0x12766,2)]==[
        ('ldi','r24, 0xff'),('add','r24, r7'),('cpi','r24, 0x06'),('brcc','.+2'),
        ('rjmp','.-162'),('cpi','r17, 0x02'),('brcc','.+2'),('rjmp','.-168')]
    assert [op(p) for p in range(0x12a7c,0x12a8c,2)]==[
        ('ldi','r24, 0xff'),('add','r24, r13'),('cpi','r24, 0x06'),('brcs','.+10'),
        ('ldi','r24, 0xef'),('add','r24, r13'),('cpi','r24, 0x02'),('brcs','.+2')]
    assert op(0x129a2)==('ldi','r31, 0x06') and op(0x129a4)==('cpse','r13, r31')
    assert all(op(p)==('call','0xa7b6') for p in CALLERS)
    assert [op(p) for p in range(0x35b80,0x35b90,4)]==[
        ('sts',f'0x{v:04x}, r1') for v in (0xa36,0xa35,0xa38,0xa37)]
    assert op(0xa958)==('in','r28, 0x3f') and op(0xa95a)==('cli','')


def graph_check(archive,code,ins,irq,g,r,c):
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x1d848:'r24, 0x00',0x1dbbe:'0x9f92',
        0x1dbc4:'.+52',0x12602:'0x117ea',0x126be:'0x7b72',0x125f0:'r24, 0xff',
        0x12760:'r17, 0x01',0x129a2:'r31, 0x05',0x12a86:'r24, r12',
        0x35b84:'0x0a36, r1',0xa958:'r28, 0x3e'})
    # Rebuild the idle and output proofs. In particular, a zero count
    # alone neither implies a zero balance nor requires an empty clock.
    idle = restore_idle.graph_check(archive,code,ins,irq,g,r,c)
    assert idle['disarmed'] is True
    graph = None,g,r,c
    op = partial(fault.dms.axes.op,ins)
    motors.scan_anchors(ins)
    motors.scan(ins,code,graph)
    edges = {}
    motors.raw.audit(code,17,edges=edges)
    motors.scan_irq(op,code,nx.DiGraph(edges))
    assert motors.costs(ins,irq,g,c)['scanA']==162
    solo_qual_startup.startup(code,graph)
    assert all(0x4a8<=p<0x17d5 for p in motors.E | motors.MOTION)
    main = fault.fg.MAIN
    reach = partial(fault.ticket.reachable,graph)
    assert r[0xa7b6]==CALLERS and r[0x1ad4c]=={0x12a8e,0x132d8}
    assert r[0x1c37e]=={0x1dadc} and r[0xa95a]=={0xa958}
    assert 0xa958 not in reach(main,CALLERS)
    assert 0x1c71a not in reach(main,{0x1dadc})
    # Both UI entries depend on an AllOutputs success. Check each
    # immediate return test and retain arbitrary earlier pump iterations.
    for wait,entry in ((0x1d84c,0x1dadc),(0x1dbbe,0x1e0ca)):
        motors.chain(r,wait-4,wait-2,wait,wait+4,wait+6,wait+8)
        assert entry in reach(wait+8,set()) and entry not in reach(main,{wait+8})
    # The single M206 mask bit giving either of these calls must take
    # 126be after the idle test (host_edit). No other admission edge.
    motors.chain(r,0x12602,0x12606,0x12608,0x1260c)
    motors.chain(r,0x126be,0x126c2,0x126c4,0x126c6,0x126c8,0x126cc)
    assert r[0x12766]=={0x12600,0x126cc,0x12762}
    assert 0x126be not in reach(main,{0x1260c})
    assert not {0x12a1c,0x12a8e} & reach(main,{0x12766})
    assert 0x12a1c not in reach(main,{0x129a8}) and r[0x129a8]=={0x129a4}
    assert 0x12a8e not in reach(main,{0x12a7c}) and r[0x12a8e]=={0x12a82,0x12a8a}
    assert 0x132d8 not in reach(main,{0x360d0,0x134e4})
    # As in restore_idle, no terminal return before an old WAIT can
    # bypass the locked disable. The power-on path also covers 3617c
    # after OCIE1A is enabled. Prove idle from reset, not IRQ masking.
    motors.chain(r,0x35b80,0x35b84,0x35b88,0x35b8c)
    assert 0x3617c not in reach(main,{0x35b8c})
    assert not {0x3617c,0x360d0} & reach(0x36180,set())
    def preserve(start,cut):
        path = reach(start,cut)
        assert 0x2223a not in reach(start,cut|{0x2222c})
        targets = motors.stores(op,path,motors.E|motors.MOTION)
        assert targets-{0x2223a}=={0x2362e,0x27406,0x27412,0x27416} | (
            set(range(0x35b80,0x35b90,4)) if start==main else set())
        assert all(op(p)[1].endswith(', r1') for p in targets-{0x2223a})
        assert not {0x2ee78,0x17076} & path
        return path
    assert 0x3617c in preserve(main,{0x36180})
    for start in (0x1d854,0x1dbc6,0x1260c,0x134e4):
        path = preserve(start,{0xa958})
        assert 0x2ee72 not in path and set(restore_idle.FAULTS)>=motors.stores(op,path,{0xaa2})
    # All seven foreground openings are at or before the two
    # instructions after the BRNE, even allowing a delayed restore.
    assert interval.verify(code)==(17,18)
    prefix = reach(0xa958,{0xa9fe,0xa9b0})
    assert not motors.stores(op,prefix,motors.E | motors.MOTION)
    assert {0xa99c,0xa9a6,0xa9a8,0xa9ac,0xa9fa,0xa9fc}<=prefix
    assert all(op(p)[0] in ('cp','cpc','brne','sts','movw') for p in prefix
               if 0xa99e<=p<0xa9fe)
    return dict(conditional=True,releaseProof=False,callers=len(CALLERS),earlyA=162)


def check(archive,root):
    host_edit(root)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    with patch.object(fault,'check_graph',partial(graph_check,archive,code)):
        return fault.prepare(archive,root)


class Proof(zpath_split.Proof):
    def timelines(self,case,key,split):
        for prices,times,when,slots,a,o in super().timelines(case,key,split):
            if key in PAIRS:
                assert a==231
                a = 162
            yield prices,times,when,slots,a,o


if __name__=='__main__':
    source,archive = (Path(s).resolve() for s in sys.argv[1:])
    print(check(archive,source))
