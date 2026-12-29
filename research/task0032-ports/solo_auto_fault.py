"""X44 #2995, joint cost of foreground fault revocation.

Run after the heater sample lifetime and register ownership passes.
Keep the existing regular Timer1 and first RX window hypotheses.
"""
from functools import cache, partial
from pathlib import Path
import re
import runpy
import sys

import solo_auto_build as builds
import solo_auto_heat as heat
import solo_auto_revoke as revoke
import solo_auto_ticket as ticket
import solo_native_stack as fg
from solo_auto_uart import dms, m, reject_changes

# Only these CLI entries and their immediately preceding IN have
# either zero or one position before the first mask.
BASE = {0x1168a:729, 0x246d0:604, 0x27812:812}
LIMITS = {0x1168a:712, 0x246d0:589, 0x27812:795}


def anchors(ins):
    op = partial(dms.axes.op,ins)
    for p,reg in ((0x1168a,29),(0x246d0,28),(0x27812,28)):
        assert op(p-2)==('in',f'r{reg}, 0x3f') and op(p)==('cli','')
    assert [op(p) for p in (0x1f544,0x1f546,0xdc4c,0xdc4e,0xdc5a,0xdcc4)] == [
        ('ori','r24, 0x1c'),('st','z, r24'),('ld','r18, z'),('sbrs','r18, 4'),
        ('andi','r18, 0xa7'),('andi','r25, 0x23')]
    assert [op(p) for p in (0x1ec58,0x1ec5c,0x1ec68,0x1ec6c,0x1ec6e)] == [
        ('lds','r18, 0x006e'),('sbrs','r18, 1'),('lds','r18, 0x006e'),
        ('andi','r18, 0xfd'),('sts','0x006e, r18')]
    assert [op(p) for p in (0x2b44a,0x1eca0,0x246c8,0x2b44e,0xdc9a,0xdc9c,0xdcaa)] == [
        ('call','0x1ec84'),('call','0x1ec1e'),('jmp','0x1ec84'),('jmp','0xdc98'),
        ('in','r28, 0x3f'),('cli',''),('out','0x3f, r28')]
    assert [op(p) for p in (0x2b444,0x246ba,0x1ebfc)] == [('call','0x1ebce')]*3
    assert [op(p) for p in (0x1ebd4,0x1ebf2)] == [('breq','.+6'),('brne','.+6')]


def inactive(graph):
    # solo_auto_ticket checks the preconditions on all releases and
    # solo_auto_revoke checks that bit 4 implies bit 3. Here neither
    # channel can still hold a reservation at any of the six entries.
    sites = set(BASE) | {p-2 for p in BASE}
    # Include the producer itself, the full active lifetime and the
    # transitive callees of each release before the actual bit clear.
    assert not sites & revoke.live(graph)


def bounds(ins,irq,g,r,c):
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    cost,target = irq['cost'],irq['target']

    def charge(start, gates=None, prices=None, stop=None):
        gates,prices = gates or {},prices or {}
        @cache
        def walk(p):
            if p==stop:
                return cost(ins[p][1])
            if not g[p]:
                assert ins[p][1]=='ret' and stop is None
                return cost('ret')
            if p in prices:
                return prices[p]
            extra = walk(c[p]) if p in c else 0
            return extra + max(edge_cycles(ins,cost,target,(p,),(q,))+walk(q) for q in g[p]
                               if q==gates.get(p,q))
        return walk(start)

    # Same ordered lease calculation as solo_auto_revoke, but
    # SampleMatch is clear on *both* channels. Preserve both possible
    # fault placements in broad. Include PUSH, IN and RET here.
    assert g[0xdc4e]=={0xdc50,0xdc52}
    both = revoke.solve(ins,irq,g,c,0xdc9c,tight=True,recent=False)
    assert both==288 and g[0xdcac]=={0xdcae} and op(0xdcae)==('ret','')
    tight=charge(0xdc98,prices={0xdc9c:both+cost('ret')})
    assert tight==296

    # solo_auto_scanentry.sensor proves that a nonzero observation excludes stage 3.
    # Each call leaves that invariant intact. Either store is skipped.
    sense=charge(0x1ebce)
    idle=charge(0x1ebce,{0x1ebd4:0x1ebdc})
    busy=charge(0x1ebce,{0x1ebf2:0x1ebfa})
    assert (sense,idle,busy)==(27,25,25)

    # The first reset clears bit 1. The second may still restart
    # the direction delay through a nonzero remaining cooldown.
    assert g[0x1ec5c]=={0x1ec5e,0x1ec60} and g[0x1ec5e]=={0x1ec68}
    assert (charge(0x1ec1e),charge(0x1ec1e,{0x1ec5c:0x1ec5e}))==(55,52)
    # Check every instruction between the first clear and the second
    # reset, including the disabled heater calls and all returns.
    path=ticket.reachable((None,g,r,c),0x2b444,set()) | ticket.reachable((None,g,r,c),0x246ba,set())
    assert {p for p in path if op(p)[0]=='sts' and op(p)[1].startswith('0x006e,')}=={0x1ec6e}
    assert {p for p in path if op(p)[0] in ('out','sei')}=={0xdcaa}
    assert {p for p in path if op(p)[0] in ('st','std')}=={
        0x1ec90,0x1ec96,0x1ec98,0x1ec9a,0x1ec9c,0x1ec9e,0xdc56,0xdc5c,0xdc7c,0xdb60,0xdb62}

    # No path in the first inhibit helper can return without the
    # reset, or in the reset helper without the OCIE0A clear.
    for start,last in ((0x1ec84,0x1eca0),(0x1ec1e,0x1ec6e)):
        seen,todo=set(),[start]
        while todo:
            p=todo.pop()
            if p==last or p in seen:
                continue
            assert g[p]
            seen.add(p)
            todo.extend(g[p])
        assert r[last] & seen
    assert g[0x2b444]=={0x2b448} and g[0x2b448]=={0x2b44a} and g[0x2b44a]=={0x2b44e}
    assert g[0x246c8]=={0x1ec84} and g[0x2b44e]=={0xdc98}

    # Count the KILL arm only, through the instruction following OUT.
    # heat.variants retains the full independent no-cut curves.
    arms={
        0x1168a:(0x116b2,{0x11694:0x11696,0x1169c:0x1169e},0x116a4),
        0x246d0:(0x246ec,{0x246da:0x246dc,0x246e2:0x246f0},0x246f6),
        0x27812:(0x27846,{0x27836:0x27838},0x27838),
    }
    # For 27812 the still earlier reject branches all reach OUT at
    # 27868, bypassing KILL. Keep all routes reaching 27838.
    assert g[0x27836]=={0x27838,0x27868} and g[0x27868]=={0x2786a}
    assert g[0x2786a]=={0x2786c} and g[0x2786c]=={0x2786e}
    assert op(0x2786e)==('ret','')
    assert all(r[p+4]=={p} and c[p]==0x2b444 and c[p+4]==0x246ba
               for _,_,p in arms.values())
    assert op(0x116b0)==('out','0x3f, r29') and op(0x116b2)==('call','0x24546')
    assert op(0x27844)==('out','0x3f, r28') and op(0x27846)==('call','0x2b4ca')
    assert op(0x246ea)==('out','0x3f, r28') and op(0x246ec)==('pop','r28')

    def first(heater,dms_cost,second):
        sub = {0xdc98:heater,0x1ebce:dms_cost}
        prices = {0x2b444:charge(0x2b444, prices=sub),
                  0x246ba:charge(0x246ba, prices=sub | {0x1ec1e:second}),
                  0x27732:charge(0x27732, prices=sub),
                  0x1e684:charge(0x1e684),0x7146:charge(0x7146)}
        return {p:charge(p,gates,prices | {0x27868:0},stop)
                for p,(stop,gates,_) in arms.items()}

    # Existing solo_tx_fg_lease envelope with both optional consumptions.
    assert first(304,sense,55)==BASE
    result=first(tight,max(idle,busy),52)
    assert result==LIMITS
    return result


def offsets(ins,irq,g,r,c):
    """Count the next six positions, including any delayed SREG restore."""
    from pwm_sample_state import edge_cycles
    op = partial(dms.axes.op,ins)
    cost,target = irq['cost'],irq['target']
    assert [op(p) for p in range(0x1c86c,0x1c876,2)] == [
        ('in','r0, 0x3f'),('cli',''),('out','0x3e, r29'),
        ('out','0x3f, r0'),('out','0x3d, r28')]
    assert all(g[p]=={p+2} for p in range(0x1c86c,0x1c876,2))
    assert r[0x246cc]=={0xa9c8,0x1c866,0x1ca02}
    assert all(c[p]==0x246cc and g[p]=={p+4} for p in r[0x246cc])
    assert op(0x246ee)==('ret','') and g[0x246ec]=={0x246ee}

    @cache
    def tail(p,n):
        if not n:
            return 0
        if p==0x246ee:
            return cost('ret') + max(tail(q+4,n-1) for q in r[0x246cc])
        if p==0x1c86e:
            block=sum(cost(ins[q][1]) for q in range(p,0x1c876,2))
            return block + tail(0x1c876,n-1)
        if p in c:
            assert ins[p][1]=='call'
            return cost('call') + tail(c[p],n-1)
        if not g[p]:
            assert p==0x24570 and op(p)==('ret','') and n==1
            return cost('ret')
        assert ins[p][1] not in ('out','cli','sei')
        return max(edge_cycles(ins,cost,target,(p,),(q,))+tail(q,n-1) for q in g[p])

    starts = {0x1168a:c[0x116b2],0x246d0:0x246ee,0x27812:c[0x27846]}
    result = {p:tuple(tail(q,n) for n in range(7)) for p,q in starts.items()}
    assert result=={0x1168a:(0,2,4,6,7,9,14),0x246d0:(0,5,7,9,12,14,16),
                    0x27812:(0,1,2,7,9,11,12)}
    return result


class Proof:
    def __init__(self,first,suffix):
        self.curves = {}
        for cli,limit in first.items():
            for p,prefix in ((cli,()),(cli-2,(1,))):
                assert heat.off.THERMAL[p]==len(prefix)
                def curve(x):
                    return (prefix+tuple(len(prefix)+x+d for d in suffix[cli]))[:7]
                old,new = curve(BASE[cli]),curve(limit)
                plain = heat.PROOF['off'][0][p]
                assert all(a<=b<=c for a,b,c in zip(plain,new,old,strict=True))
                self.curves[p] = old,new

    def restrict(self,case):
        table = case[4].copy()
        for p,(old,new) in self.curves.items():
            if p not in table:
                assert all(q!=p for _,q in case[3])
                continue
            assert case[0]=='broad' and p not in case[5] and tuple(table[p])==old
            table[p]=new
        return (*case[:4],table,*case[5:])


def prepare(archive,root):
    if not __debug__:
        raise RuntimeError('Assertions required')
    build = builds.inspect(archive)
    assert build.info['archiveSha256']==m.ARCHIVE and build.parts['elf']==m.ELF
    root = Path(root).resolve()
    sys.path[:0] = [str(root/'tools/task0034'),str(root/'tools/task0032')]
    irq = runpy.run_path(str(root/'tools/task0034/irq-mask-cfg.py'))
    pattern = r'^\s*([0-9a-f]+):\t((?:[0-9a-f]{2} )+)\s*\t([.a-z][a-z0-9.]*)\s*(.*?)$'
    ins = {int(hit[1],16):(len(bytes.fromhex(hit[2])),hit[3],hit[4])
           for line in build.listing.decode().splitlines() if (hit:=re.match(pattern,line))}
    graph = fg.graph(build.flash[:build.text_size])
    return check_graph(ins,irq,*graph[1:])


def check_graph(ins,irq,g,r,c):
    anchors(ins)
    reject_changes(anchors,ins,{0x1f544:'r24, 0x0c',0xdc4e:'r18, 5',0xdc5a:'r18, 0xb7',
        0x1ec5c:'r18, 0',0x1ec6c:'r18, 0xff',0x246c8:'0x1ec1e',0x2b44a:'0x1ec1e',
        0xdcaa:'0x3f, r29',0x246ba:'0x1ebfc',0x1ebd4:'.+8'})
    inactive((None,g,r,c))
    return Proof(bounds(ins,irq,g,r,c),offsets(ins,irq,g,r,c))

