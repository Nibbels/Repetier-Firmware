"""X44 #2995, COMPA stays disarmed through the final loadFull publication.

Requires valid idle queue ownership (no current slot at count zero),
foreground object/stack ownership and the AVR ABI used by the base proofs.
"""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import fgwait, heatwait, timer_retire

fault,irq = fgwait.fault,fgwait.inhibit.irq
SITES = {0x1331c,0x1331e}
TIMERS = {0xe7a8,0xe7f6,0xe802,0xec24,0xec26,0x28454,0x31464}
FAULTS = {0x116a0:7,0x246e6:2,0x246f2:1,0x27754:4,0x27782:4,0x27830:3}
IDLE = {0x168f,0x168b,0x168c,0x856}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def seq(p,expected):
        for item in expected:
            assert op(p)==item,(hex(p),op(p),item)
            p += ins[p][0]
    seq(0x134ca,[('call','0x117e8'),('cpse','r24, r1'),('rjmp','.+18')])
    seq(0x1180c,[('lds','r24, 0x168f'),('cpse','r24, r1'),('rjmp','.-36'),
                 ('lds','r24, 0x0856'),('cpse','r24, r1'),('rjmp','.-44')])
    seq(0x117f0,[('ldi','r24, 0x00'),('rjmp','.+66')])
    seq(0x134ec,[('ldi','r22, 0x00'),('ldi','r24, 0x01'),('call','0x12dd2')])
    seq(0x12e08,[('mov','r9, r22'),('call','0x10816'),('cpse','r9, r1'),
                 ('rjmp','.+14'),('call','0x7b70')])
    seq(0x1331c,[('in','r16, 0x3f'),('cli','')])
    seq(0x16ad0,[('lds','r25, 0x0aa2'),('ldi','r24, 0x01'),
                 ('and','r25, r25'),('breq','.+8')])
    assert op(0x16ae2)==('ret','')
    for p,test,target in ((0x7b74,'brne','.+2'),(0x7eb8,'breq','.+94'),(0xa712,'brne','.+2')):
        seq(p,[('call','0x16ad0'),('and','r24, r24'),(test,target)])
    seq(0xa734,[('ldi','r24, 0x04'),('call','0x1ec84')])
    seq(0x1ec88,[('ldi','r30, 0x35'),('ldi','r31, 0x0a'),('ldd','r25, z+16'),
                 ('or','r24, r25'),('std','z+16, r24')])
    assert op(0x1eca0)==('call','0x1ec1e')
    seq(0x1ec68,[('lds','r18, 0x006e'),('andi','r18, 0xfd'),('sts','0x006e, r18')])
    seq(0x2edb4,[('lds','r18, 0x0a45'),('cpse','r18, r1'),('rjmp','.+186')])
    for p,v in FAULTS.items():
        seq(p-2,[('ldi',f'r24, 0x{v:02x}'),('sts','0x0aa2, r24')])
    seq(0xe632,[('lds','r24, 0x0aa2'),('and','r24, r24'),('brne','.+2')])
    seq(0xe582,[('lds','r24, 0x0856'),('andi','r24, 0xfd'),('cpi','r24, 0x04'),
                 ('breq','.+4'),('cpi','r24, 0x08'),('brne','.+38')])
    seq(0xe5b6,[('ldi','r24, 0x00'),('ret','')])
    seq(0xe6f4,[('call','0xe582'),('and','r24, r24'),('brne','.+2')])


def graph_check(archive,code,ins,decoder,g,r,c):
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x11810:'r24, r2',0x11814:'r24, 0x0855',
        0x134ec:'r22, 0x01',0x12e08:'r9, r20',0x7ebe:'.+92',0xa734:'r24, 0x00',
        0x1ec6c:'r18, 0xff',0x2edb4:'r18, 0x0a44',0x27752:'r24, 0x00',
        0xe632:'r24, 0x0aa1',0xe58c:'r24, 0x00'})
    heatwait.occupied(ins,code)
    assert g[0x11812]==g[0x1181a]=={0x117f0} and g[0x117f2]=={0x11836}
    witness = fgwait.idle_irq(archive,ins,code)
    graph = None,g,r,c
    reach = partial(fault.ticket.reachable,graph)
    op = partial(fault.dms.axes.op,ins)
    def writes(path,addresses):
        return {p for p in path if op(p)[0]=='sts' and int(op(p)[1].split(',')[0],16) in addresses}
    def local(first,stops=()):
        todo,seen = [first],set()
        while todo:
            p = todo.pop()
            if p not in stops and p not in seen:
                seen.add(p)
                todo.extend(g[p])
        return seen
    def exits(path):
        return {p for p in path if not g[p]}

    # The boot call runs before the first TIMSK1 arm. At runtime the
    # successful idle() is mandatory even if the heater test fails.
    main = fault.fg.MAIN
    assert r[0x12dd2]=={0x134f0,0x360d0}
    assert not reach(main,{0x12dd2}) & SITES
    boot = reach(main,{0x360d4})
    assert SITES<=boot and writes(boot,{0x6f})=={0x359f2,0x36e7e}
    assert all(op(p)==('sts','0x006f, r1') for p in (0x359f2,0x36e7e))
    assert 0x360d0 not in reach(0x360d4,set())
    assert r[0x134e4]=={0x134d0} and r[0x134d0]=={0x134ce} and r[0x134ce]=={0x134ca}
    assert r[0x11836]=={0x117f2,0x11834}
    assert 0x11834 not in local(0x117e8,{0x1180c})
    assert 0x11834 not in local(0x117e8,{0x11814})
    assert not writes(reach(0x1181c,set()),IDLE)
    assert not SITES & reach(main,{0x360d0,0x134e4})
    assert not SITES & local(0x12dd2,{0x12e10,0x12e12})
    assert not any('r22' in op(p)[1] or p in c for p in local(0x12dd2,{0x12e08}))
    assert 0x1331c not in local(0x12dd2,{0x12e08})
    for p in (0x134ee,0x134f0,0x12e0a,0x12e0e,0x12e10):
        assert len(r[p])==1
    assert r[0x12e12]=={0x12e0e} and r[0x134ec]=={0x134ea}
    assert r[0x11810]=={0x1180c} and r[0x11818]=={0x11814}
    assert exits(local(0x117e8))=={0x11836}
    assert all(0x11834 not in local(0x117e8,{p}) for p in (0x11810,0x11818))

    # During the whole foreground section reset/discard writes only
    # zero. stopDirectMove(0) returns without writing, as in idle_irq.
    path = reach(0x134e4,{0x134f4})
    assert SITES<=path and writes(path,IDLE)=={0x2223a,0x2362e,0x27406,0x27412,0x27416}
    assert all(op(p)[1].endswith(', r1') for p in writes(path,IDLE)-{0x2223a})
    assert 0x2223a not in reach(0x134e4,{0x134f4,0x2222c})
    assert writes(path,{0xaa2})==FAULTS.keys()
    assert all(r[p]=={p-2} for p in FAULTS.keys()-{0x27830})
    assert r[0x27830]=={0x2782e,0x2787c,0x2788a}
    for p,v in ((0x2787c,5),(0x2788a,6)):
        assert r[p]=={p-2} and op(p-2)==('ldi',f'r24, 0x{v:02x}')
    assert not any(t & {0xaa2,0x6f} for t in fgwait.inhibit.objects.expected().values())
    for vector in irq.VECTORS:
        edges = {}
        pcs = irq.audit(code,vector,edges=edges)[1]
        assert writes(pcs,{0xaa2})<=FAULTS.keys()
        if vector!=17:
            assert not writes(pcs,{0x6f})
            continue
        # A nonzero terminal byte cannot reach a selected old Timer1
        # site. The mechanical exception also needs a live direct move.
        blocked = fgwait.restricted(edges,17,{0xe638:0xe63c,0xe58a:0xe58c,
                                               0xe58e:0xe5b6,0xe6fa:0xe6fc})
        assert TIMERS<=pcs and not TIMERS & blocked

    # All three motor checks return true. Every remaining normal
    # return inhibits E and clears OCIE0A even with a pending flag.
    assert exits(local(0x7b70))=={0x7f22,0xa7b0}
    assert not exits(local(0x7b70,{0x7b7c,0x7f1e,0xa71a,0xa736}))
    assert all(r[p]=={p-2} for p in (0x7b7a,0x7b7c,0x7ebe,0xa718,0xa71a,
                                     0x1ec8a,0x1ec8c,0x1ec8e,0x1ec90,0x1ec6e))
    assert r[0x7f1e]=={0x7b7c,0x7ebe} and r[0xa736]=={0xa734}
    assert all(not exits(local(0x1ec84,{p})) for p in (0x1ec90,0x1eca0))
    assert not exits(local(0x1ec1e,{0x1ec6e}))
    assert writes(path,{0x6e,0xa45})=={0x1ec6e,0x2ee72,0x36e82}
    assert op(0x36e82)==('sts','0x006e, r1')
    assert 0x2ee72 not in reach(0x134e4,{0x134f4,0x2edb4})
    assert 0x2ee72 not in local(0x2edac,{0x2edbc})
    assert r[0x2edbc]=={0x2edb8}
    # The seven required foreground openings precede the return.
    # All paths go through the linear pop sequence with SREG restored.
    assert exits(local(0x1331c))=={0x12f08}
    assert 0x12f08 not in local(0x1331c,{0x12ed6})
    assert all(op(p)[0]=='pop' and g[p]=={p+2} for p in range(0x12ee6,0x12f08,2))
    return dict(**witness,foregroundPCs=len(path),disarmed=True,releaseProof=False)


class Proof(timer_retire.Proof):
    """Use only after check() on the same linked input as pending.prepare."""
    def timelines(self,case,key,split):
        assert key[0] in TIMERS and key[1] in SITES
        for b,t,w,slots,a,o in super().timelines(case,key,split):
            yield b,t,w,0,a,o


def check(archive,root):
    build = fault.builds.inspect(archive)
    with patch.object(fault,'check_graph',partial(graph_check,archive,build.flash[:build.text_size])):
        return fault.prepare(archive,root)


if __name__=='__main__':
    root,archive = (Path(s).resolve() for s in sys.argv[1:])
    print(check(archive,root))
