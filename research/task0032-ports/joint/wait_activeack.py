"""X44 #2995. Traffic competing with a staged ACK before an active X stop."""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeclock as clock

y = clock.replay
d,h,fault = y.direct,y.marker,y.fault
chain,reach = h.chain,d.reach
PAUSE,LEDGER,FLAGS = 0xa6a,0x8bf,0x6b9
STOP,SPAN,BYTE = 0x711a,0x29fd2,0x2a05a
# Both arms and their continuations are ordinarily included for every CALL.
# For the activation already underway we add every possible return address.
STARTS = {0x36e64,0x100d6,0x102e4,0x10480,0x3640c,0x9f3e,0x364e4}
NORMAL = {d.MACHINE,d.ACTION,d.SCAN,STOP,d.DIAG,0x3307e,0x36338,0x363e0,
          0xf082,0x9e46,0x32a9c,0x2831c,0x28346}
PENDING = {0x36420,0x36434,0x103b6,0x10470,0x103f4,0x104aa}
QUEUED = {0x36334,0x8bba,0x8c16,0x32bb6,0x32cdc,0x333ba,0x33244,0x9eee,0x2ba20,0xf420}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xf054,'ld r24, z','ldd r25, z+1','sbrs r24, 2','rjmp .+12','ldi r28, 0x01',
        'ldd r18, z+8','ldd r19, z+9','cpi r18, 0x14','cpc r19, r1','breq .+2',
        'ldi r28, 0x00','sbrs r24, 1','rjmp .+82','ldd r18, z+6','ldd r19, z+7',
        'cpi r18, 0x6f','cpc r19, r1','brne .+72')
    row(0xf0c0,'cpse r28, r1','rjmp .-66')
    row(0x36334,'and r24, r24','breq .+14')
    row(0x28314,'lds r19, 0x0a9d','cpi r19, 0x04','brne .+26')
    row(0x28336,'lds r20, 0x0a9d','cpi r20, 0x0c','breq .+8',
        'lds r20, 0x0a9d','cpi r20, 0x0d','brne .+60')
    row(0x1e684,'lds r24, 0x0aa2','subi r24, 0x01','cpi r24, 0x06','brcs .+14',
        'lds r25, 0x0a9d','ldi r24, 0x01','cpi r25, 0x07','brcc .+6','ldi r24, 0x00','ret ')
    row(0x9eea,'sbiw r28, 0x03','brne .+6')
    row(0x9f44,'rjmp .-92')
    row(0x10494,'call 0xf258','call 0xf152','cpse r24, r1','rjmp .-230')
    row(0x103e0,'call 0xf258','call 0xf152','cpse r24, r1','rjmp .-50')
    row(0xf258,'call 0xf152','cpse r24, r1','rjmp .+32')
    row(0xf17e,'ldi r24, 0x01','ret ')
    row(0xf146,'rjmp .+8')
    row(0xf418,'lds r18, 0x04f0','cpse r18, r1','rjmp .+126')
    row(0x32bae,'call 0x30d80','and r24, r24','brne .+2')
    row(0x30d80,'lds r24, 0x168f','and r24, r24','breq .+4','ldi r24, 0x01','ret ')
    row(0xe87e,'lds r24, 0x0aa2','and r24, r24','breq .+40')
    row(0xe8ba,'lds r24, 0x0a6a','and r24, r24','brne .+2')
    row(0x2780a,'push r28','push r29','mov r29, r24','in r28, 0x3f','cli ')
    row(0x32cd4,'lds r24, 0x0a6a','cpi r24, 0x06','brne .+68')
    row(0x333b2,'lds r24, 0x0a6a','and r24, r24','breq .+46')
    row(0x1d556,'lds r24, 0x0a6a','cpi r24, 0x04','breq .+110','brcc .+30')
    row(0x1d57e,'cpi r24, 0x09','breq .+98')
    row(0x1ec00,'ldi r30, 0x6a','ldi r31, 0x0a')
    row(0x1ec1a,'st z, r1')
    row(0x33244,'call 0x7f6c')
    row(0x33258,'call 0x169f6','ldi r24, 0x01','call 0x1a0f4')
    row(0x1a0fc,'cli ','call 0x17a62','and r24, r24','breq .+16','call 0x1ebce',
        'ldi r24, 0x01','cpi r29, 0x01','brne .+2','ldi r24, 0x02','sts 0x0a6a, r24')
    row(0x17a62,'lds r24, 0x0a6a','and r24, r24','breq .+4','ldi r24, 0x00','ret ',
        'call 0x1e684','cpse r24, r1','rjmp .-12','lds r24, 0x0aa2','cpse r24, r1',
        'rjmp .-20','call 0x24572','ldi r25, 0x01','eor r24, r25','ret ')
    row(0x24572,'lds r24, 0x0907','cpse r24, r1','rjmp .+14','lds r25, 0x044c',
        'ldi r24, 0x01','cpse r25, r1','rjmp .+6','ldi r24, 0x00','ret ')
    row(0xef10,'lds r24, 0x06b9','bst r24, 2','eor r24, r24','bld r24, 0','ret ')
    row(0x2b4ec,'call 0xef10','ldi r28, 0x01','eor r28, r24','breq .+24')
    row(0x2b546,'mov r24, r28','pop r29','pop r28','pop r17','pop r16','pop r15',
        'pop r14','ret ')
    row(0x1f122,'call 0x2b4da','and r24, r24','breq .+52','pop r28','pop r17',
        'pop r16','jmp 0x2773e')
    row(0x2b704,'call 0x2b4da','ldi r25, 0x01','sts 0x0862, r25','cpse r24, r1',
        'call 0x2773e')
    row(0x2b788,'call 0x2b562','call 0x2773e')
    row(0x27746,'lds r29, 0x0aa2','lds r24, 0x0aa2','cpi r24, 0x01','brne .+34',
        'ldi r24, 0x04','sts 0x0aa2, r24')
    row(0x27774,'ldi r25, 0xff','add r25, r24','cpi r25, 0x06','brcs .+4',
        'cpi r24, 0x07','brne .-46')
    row(0x2ba16,'lds r24, 0x08bf','and r24, r24','brne .+2','rjmp .+2126')
    row(0x2c26e,'call 0x1efd8','cpse r24, r1','rjmp .-2134')
    row(0x1efd8,'lds r25, 0x0aa2','ldi r24, 0xff','add r24, r25','cpi r24, 0x06',
        'brcc .+6','ldi r24, 0x01','cpi r25, 0x04','brne .+2','ldi r24, 0x00','ret ')
    row(SPAN,'movw r30, r24','cpse r22, r1','rjmp .+4','ldi r24, 0x01','ret ',
        'or r24, r25','breq .+102','cpi r22, 0x40','brcc .+98','lds r25, 0x066a',
        'lds r18, 0x066b','subi r18, 0x01','sub r18, r25','andi r18, 0x3f',
        'cp r18, r22','brcs .+80')
    row(0x2a046,'ldi r24, 0x00','ret ')


def paths(graph,starts,skip):
    return set().union(*(reach(graph,p,skip) for p in starts))


def owners(code,ins,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    roots = {d.HEAD,*d.ENTRY.values()}
    normal = paths(graph,roots,NORMAL)
    assert r[0xf082]=={0xf07e,0xf0c2} and r[0xf04e]&normal=={0x10020,0x10232,0x34226}
    assert r[0x28346]=={0x2833c,0x28344}
    chain(r,0x28314,0x28318,0x2831a,0x2831c)
    chain(r,0x28336,0x2833a,0x2833c,0x2833e,0x28342,0x28344)
    chain(r,0x32a94,0x32a98,0x32a9a,0x32a9c)
    assert r[0x9e46]=={0x9e2a,0x9e40,0x9e44}
    assert r[0x36334]=={0x3630e} and r[0x36338]=={0x36336}
    assert not {0x27b06,0x27b1c,0x27b2a}&normal
    assert h.writes(op,normal,h.PHASE)=={0x32d5a,0x36ed2}
    assert op(0x32d5a)==('sts','0x0a9d, r1') and op(0x36ed0)==('ldi','r24, 0x01')
    chain(r,0x36ed0,0x36ed2)
    stable = {h.START,0x907,0x44c,0x44d}
    assert not any(h.writes(op,normal,a) for a in stable)
    watched = stable|{h.PHASE,PAUSE,LEDGER,FLAGS,y.tx.HEAD,*range(0x4ec,0x4f0)}
    assert not any(watched&targets for targets in h.objects.expected().values())
    for v in h.objects.irq.VECTORS:
        pcs = h.objects.irq.audit(code,v)[1]
        assert not any(h.writes(op,pcs,a) for a in watched-{PAUSE,FLAGS})
        assert not {0x1ec1a,0x27b1c,0x27b2a}&pcs
        assert h.writes(op,pcs,PAUSE)==({0x1a112} if v==17 else set())
        assert h.writes(op,pcs,FLAGS)==({0x30cee} if v==17 else set())
    return normal


def continuations(ins,graph,normal):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    assert r[y.gap.PUMP]&normal=={0x9f3a,0x36346,0x36408}
    callers = r[h.PUMP]&normal
    assert callers=={0xa038,0x13ade,0x2221e,0x23dc8,0x26aa4,0x26c4a,0x3472a,0x364d6,0x364e0}
    assert r[0x364d6]=={0x36432,0x364aa,0x364d4} and r[0x364e0]=={0x364de,0x3651c,0x36522}
    for p in callers-{0xa038,0x364d6,0x364e0}:
        chain(r,p-4,p-2,p)
        assert op(p-4) in (('ldi','r24, 0x01'),('ldi','r24, 0x02'))
        assert op(p-2)==('ldi','r25, 0x00')
    for p,n in ((0xa030,2),(0xa038,1),(0x36432,1),(0x364aa,2),
                (0x364d6,4),(0x364e0,1),(0x3651c,2)):
        assert r[p-2]=={p-4} and op(p-4)==('ldi',f'r24, 0x{n:02x}')
        assert op(p-2)==('ldi','r25, 0x00')
    assert op(0x36520)==('ldi','r24, 0x00') and op(0x3651e)==('ldi','r25, 0x00')
    chain(r,0x3651e,0x36520,0x36522)
    # h.pump checks that the two zero tests see the original Y. Neither
    # subtracts anything. The zero-state return can join the test for 3.
    assert r[0x9eea]=={0x9ee8,0x9f44}
    for p in (0x9eee,0x9f3a):
        use = {k for k in h.region(graph,0x9e02,p) if 'r28' in op(k)[1] or 'r29' in op(k)[1]}
        assert use=={0x9e02,0x9e4a,0x9e4e,0x9ee6,0x9f1e}|({0x9eea} if p==0x9eee else set())
    nonzero = {0x9ee8:0x9eea,0x9f20:0x9f46}
    assert 0x9f3a not in h.local(g,[h.PUMP],nonzero)
    returns = {0x100d2,0x102e0,0x1047c,0x36408,0x9f3a,0x364e0}
    assert STARTS=={0x36e64}|{p+4 for p in returns}
    for p in returns|{0x36346}:
        assert g[p]=={p+4} and p in c
    chain(r,0x10494,0x10498,0x1049c,0x104a0)
    chain(r,0x103e0,0x103e4,0x103e8,0x103ec)
    assert g[0x103ea]==g[0x1049e]=={0x103ba} and not y.WRITES.keys()&reach(graph,0x103ba,set())
    assert r[0xd3c2]&normal=={0xf270} and g[0xf25e]=={0xf280} and op(0xf280)==('ret','')
    chain(r,0x36418,0x3641c,0x3641e,0x36420)
    chain(r,0x36426,0x3642a,0x3642c,0x36434)
    assert g[0xf146]=={0xf150} and g[0x1046e]=={0x10480}
    pending = paths(graph,STARTS|{0x3634a},NORMAL|PENDING)
    assert d.PUBLISH not in pending and h.DISPATCH not in pending
    assert pending&y.WRITES.keys()=={y.STALL}
    return pending


def pause(code,ins,graph,normal):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    # The terminal-zero branch is indispensable. MOVING alone allows
    # a different exit from the terminal test, bypassing the pause read.
    edges = {}
    irq = h.objects.irq
    irq.audit(code,17,edges=edges)
    rules = d.cut.active.RULES
    assert rules[0xe8c0]==0xe8c2
    def visits(gates):
        seen,todo,states = set(),[((irq.VECTORS[17],()),False,False)],set()
        while todo:
            u,read,x = todo.pop()
            if (u,read,x) in seen:
                continue
            seen.add((u,read,x))
            if x and u[0]==d.cut.END:
                states.add(read)
            todo.extend((v,read or u[0]==0xe8c0,x or u[0]==d.cut.active.X)
                        for v in edges[u] if gates.get(u[0],v[0])==v[0])
        return states
    assert visits(rules)=={False,True} and visits(rules|{0xe884:0xe8ae})=={True}
    assert c[STOP]==0x2780a
    stores = h.writes(op,normal,PAUSE)
    assert stores=={0x1a112,0x1c816,0x1c912,0x1c940,0x1ca2e,0x1ca9a,
                    0x1d5a6,0x1d5e6,0x1d5f6,0x1d804,0x32d1c}
    for p in stores:
        assert op(p)==('sts','0x0a6a, r24')
        if p in (0x1a112,0x1d5a6):
            continue
        assert r[p]=={p-2} and op(p-2)[0]=='ldi' and op(p-2)[1] in {
            f'r24, 0x{i:02x}' for i in range(1,12) if i!=9}
    assert r[0x1a112]=={0x1a10e,0x1a110} and r[0x1d5a6]=={0x1d5a4,0x1d80c}
    chain(r,0x1a10a,0x1a10c,0x1a10e,0x1a110)
    chain(r,0x1d80a,0x1d80c)
    assert op(0x1d80a)==('ldi','r24, 0x06') and op(0x1d5a4)==('ldi','r24, 0x07')
    # cancelLocked clears the phase indirectly through Z. Before
    # excluding any pause or DMS paths, retain both diagnostic and
    # inactivity tests but enforce terminal zero and a positive queue.
    chain(r,0x1d556,0x1d55a,0x1d55c,0x1d55e,0x1d57e,0x1d580,0x1d5e4)
    assert r[0x1ebfc]=={0x169de,0x27732,0x33090}
    assert r[0x169d8]=={0x7ca2,0x7d70,0x7eae,0x1d794,0x277fc}
    assert {p for p in range(0x1ec04,0x1ec1a,2) if op(p)[0]!='std' or
            not op(p)[1].startswith('z+')}==set()
    before = NORMAL|PENDING|{0x7132,0x27754,0x27782,0x32bb6,0x36334,0x8c16,0x8bba}
    assert r[0x169d8]&paths(graph,STARTS,before)=={0x1d794}
    assert not {0x1ec1a,0x1ebfc,0x169d8}&paths(graph,STARTS,before|{0x1d5e4})
    chain(r,0x32cd4,0x32cd8,0x32cda,0x32cdc)
    chain(r,0x333b2,0x333b6,0x333b8,0x333ba)
    # The warning itself may run arbitrarily long. No service can
    # inspect its age or stop before the locked request takes effect.
    assert h.until(g,0x33244,{0x3325e})&c.keys()=={0x33244,0x33258,0x3325e}
    assert c[0x3325e]==0x1a0f4
    h.until(g,0x1a0f4,{0x1a112},{0x1a104:0x1a106})
    early = reach(graph,0x33244,{0x3325e})|reach(graph,0x1a0f4,{0x1a112})
    assert not {STOP,y.SERVICE,0xd3c2,y.STALL}&early
    return len(stores)


def thermal(ins,graph,normal):
    """First thermal confirmation from clear bit 2 necessarily stops printing."""
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    assert h.writes(op,normal,FLAGS)=={0x7ec6,0x22e98,0x2b500}
    for p in (0x7ec6,0x22e98,0x30cee):
        assert op(p-6)==('lds','r24, 0x06b9') and op(p)==('sts','0x06b9, r24')
        assert op(p-2) in (('ori','r24, 0x01'),('andi','r24, 0xfe'))
        if p!=0x30cee:
            chain(r,p-6,p-2,p)
    assert h.writes(op,normal,LEDGER)=={0x1f082}
    assert not {0x2b500,0x1f082}&paths(graph,{d.HEAD,*d.ENTRY.values()},NORMAL|{0x2b4da})
    assert r[0x2b4da]&normal=={0x1f122,0x2b58a,0x2b704} and r[0x2b562]&normal=={0x2b788}
    assert c[0x2b58a]==0x2b4da and 0x2b58a in h.local(g,[0x2b562])
    body = h.local(g,[0x2b4da])
    assert {p for p in body if not g[p]}=={0x2b554}
    assert {p for p in body if 'r28' in op(p)[1]}=={0x2b4e2,0x2b4f0,0x2b4f2,0x2b546,0x2b54a}
    h.until(g,0x2b4da,{0x2b4ec})
    h.until(g,0x2b4f2,{0x2b546})
    assert not {0x2ba20,STOP,y.STALL}&reach(graph,0x2b562,set())
    h.until(g,0x2773e,{0x27754},{0x27750:0x27774,0x2777a:0x2777c,0x2777e:0x27752})
    assert r[0x2ba20]=={0x2ba1c,0x2c274}
    chain(r,0x2ba16,0x2ba1a,0x2ba1c)
    chain(r,0x2c26e,0x2c272,0x2c274)
    return len(r[0x2b4da]&normal)


def publications(ins,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    skip = NORMAL|PENDING|QUEUED
    pending = paths(graph,STARTS,skip)
    assert r[y.SERVICE]&pending=={0x70ec,0x103e0,0x10494}
    assert r[y.gap.PUMP]&pending=={0x9f3a,0x36408}
    assert not {h.DISPATCH,d.PUBLISH,y.gap.READ,y.REQUEST,y.STAGE}&pending
    chain(r,0xf418,0xf41c,0xf420)
    chain(r,0x32bae,0x32bb2,0x32bb4,0x32bb6)
    assert r[0x8bba]=={0x8bb8,0x8c34} and 0x8c34 not in paths(graph,STARTS,skip-{0x8bba})
    assert h.writes(op,pending,y.tx.HEAD)=={0x2a02a}
    assert r[SPAN]&pending=={0xd430} and BYTE not in pending
    assert not h.writes(op,paths(graph,STARTS,skip|{SPAN}),y.tx.HEAD)
    assert r[0x2a046]=={0x29fde,0x29fe2,0x29ff4}
    assert {p for p in h.local(g,[SPAN]) if not g[p]}=={0x29fda,0x2a048}
    assert 0x2a048 not in reach(graph,0x29ff6,set())
    assert reach(graph,0x29ff6,set())&{0x29fd8,0x2a02a}=={0x29fd8,0x2a02a}
    assert 0x29fda not in reach(graph,0x29ff6,{0x2a02a})
    assert r[0xd436]=={0xd434} and c[0xd430]==SPAN
    for i in range(4):
        assert h.writes(op,ins,0x4ec+i)=={0x36e52+4*i}
    # Reopen one gate at a time. These are CFG routes, not executions.
    checks = {0x36334,0x8bba,0x9eee,0xf420,0x2ba20,0x32bb6,0x32cdc,0x33244,
              0x333ba,0x10470,0x104aa,0x36420,0x36434,d.ACTION,d.SCAN}
    for pc in checks:
        more = paths(graph,STARTS,skip-{pc})
        assert BYTE in more or (r[SPAN]&more)-{0xd430},hex(pc)
    return dict(pcs=len(pending),controls=len(checks),onlyCaller='0xd430',otherBytes=0)


def bound(line):
    if type(line) is not int or line!=0 and not 15<=line<=273:
        raise ValueError('Expected a staged profile line')
    s = len(y.gap.reply(line))
    a = clock.ack(s,0)
    assert a['maxRetired']==s-1 and a['passes']
    return s,a['ageMs']


def lengths(img,ins,irq):
    from pwm_sample_state import edge_cycles
    @cache
    def cycles(p,q):
        return edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
    tested = 0
    tx = y.tx
    for line in (0,*range(15,274)):
        size,age = bound(line)
        for fits in (False,True):
            # One slot short or exact fit, wrapping the last publication.
            cpu = y.start(img)
            tail = size-1+fits
            cpu.put(tx.B,0xb8)
            cpu.put(tx.HEAD,63)
            cpu.put(tx.TAIL,tail)
            cpu.put(y.room.PUBLISHED,63,2)
            cpu.put(y.ACK-4,line,4)
            cpu.put(y.ACK,1)
            cpu.put(0x4df,(-age)&0xffffffff,4)
            cpu.put(y.NOW,0,4)
            cpu.call(y.SERVICE,cycles)
            assert cpu.get(y.ACK)==int(not fits) and cpu.get(y.PHASE)==0
            assert cpu.get(tx.HEAD)==(63+fits*size)&63 and cpu.get(tx.TAIL)==tail
            assert cpu.get(y.room.PUBLISHED,2)==63+fits*size
            if fits:
                assert bytes(cpu.get(tx.RING+((63+i)&63)) for i in range(size))==y.gap.reply(line)
            assert (0x2a02a in {p for p,t,f in cpu.trace})==fits
            tested += 1
    assert tested==520
    return tested


def run(root,archive,sources=None):
    if not __debug__:
        raise ValueError('Enable assertions')
    files = d.job.sense.sources(sources or root)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = y.tx.w.cold_boot.linked.Image(archive,y.tx.w.image.BOARD)
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = fault.prepare(archive,root)
    graph = None,g,r,c
    for check in (d.anchors,h.anchors,y.anchors,clock.anchors,anchors):
        check(ins)
    fault.reject_changes(anchors,ins,{0xf062:'r18, 0x15',0x28342:'r20, 0x01',
        0x9eea:'r28, 0x01',0x10498:'0xf258',0xf41c:'r18, r2',0x30d80:'r24, 0x168e',
        0x1d57e:'r24, 0x02',0x1ec1a:'z, r24',0xe884:'.+38',0xe8ba:'r24, 0x0a6b',0x3325e:'0x17a62',0x1a110:'r24, 0x00',
        0x17a82:'r25, 0x00',0x24584:'r24, 0x01',0xef14:'r24, 1',0x2b4f0:'r28, 0x00',
        0x1f128:'.+50',0x2ba16:'r24, 0x08be',0x2c272:'r24, r2',0x29ff0:'r18, 0x1f'})
    d.clean(ins,graph)
    d.occupied(code)
    d.diagnostic(code,ins,graph)
    d.transport(graph,ins)
    assert d.profile(ins,graph,files)['longCallers']==['0x711a']
    h.pump(ins,code,graph)
    y.first(code,ins,graph)
    clock.check()
    normal = owners(code,ins,graph)
    pending = continuations(ins,graph,normal)
    result = publications(ins,graph)
    ages = dict(bound(n) for n in (0,*range(15,274)))
    assert max(ages.values())==1803 and not clock.ack(8,1)['passes']
    return dict(archive=fault.m.ARCHIVE,pair=['0xe802','0x27812'],caller='0x711a',
                normalPCs=len(normal),pendingPCs=len(pending),pauseStores=pause(code,ins,graph,normal),
                confirmSites=thermal(ins,graph,normal),traffic=result,lengthCases=lengths(img,ins,irq),
                ageMs=ages,conditional=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_ACTIVEACK',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
