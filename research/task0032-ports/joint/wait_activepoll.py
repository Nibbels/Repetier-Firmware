"""X44 #2995. Count Timer5 renewals between adjacent TX service polls."""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activereplay as replay

direct,marker,fault = replay.direct,replay.marker,replay.fault
reach,chain = direct.reach,direct.chain
TICK,MANAGE,FEED,RENEW = 0x70d2,0x2b740,0xef1c,0xefce
CHECK,POLL,SAMPLE,RESET = 0x70ea,0xf258,0xd3de,0xf27c
CMP,WAIT,EXTRA = 0x1fed0,0x24784,0x1fee0
ORDINARY = {0x8fee,0x9ed4,0x3635c}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(p,*ops):
        for item in ops:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(TICK,'push r28','lds r28, 0x04d0','and r28, r28','breq .+8','sts 0x04d0, r1',
        'call 0x2b740','mov r24, r28','pop r28','ret ','push r28','call 0xf258')
    row(0x2ba12,'call 0xef1c')
    row(0x3b158,'call 0xef1c')
    row(0xefca,'sts 0x0129, r21','sts 0x0128, r20')
    row(POLL,'call 0xf152','cpse r24, r1','rjmp .+32','lds r24, 0x0aa2',
        'subi r24, 0x01','cpi r24, 0x06','brcs .+22','lds r24, 0x04f0','cpse r24, r1',
        'jmp 0xd3c2','call 0x2a04a','cpi r24, 0x3f','brne .-12','sts 0x04e9, r1','ret ')
    row(SAMPLE,'call 0x8b54')
    row(0x5614,'jmp 0x1fed0')
    row(CMP,'call 0xd850','call 0x24784','and r24, r24','breq .+34',
        'call 0xf182','call 0x70d2')
    row(0x1fef8,'call 0x8aee','rjmp .-42','ret ')
    row(0xd884,'sts 0x0488, r1','sts 0x046a, r1','sts 0x046b, r1',
        'sts 0x046c, r1','sts 0x046d, r1')
    row(WAIT,'push r28','in r28, 0x3f','cli ','lds r24, 0x0aa2','cpse r24, r1',
        'rjmp .+32','lds r24, 0x0486','cpse r24, r1','rjmp .+24','lds r24, 0x0673',
        'sbrc r24, 2','rjmp .+6','lds r24, 0x0487','cpse r24, r1','call 0x1fe8a',
        'out 0x3f, r28','pop r28','ret ','ldi r24, 0x00','rjmp .-10')
    row(0x1fe8a,'lds r20, 0x046a','lds r21, 0x046b','lds r22, 0x046c','lds r23, 0x046d',
        'lds r24, 0x046e','lds r25, 0x046f','lds r26, 0x0470','lds r27, 0x0471',
        'sub r20, r24','sbc r21, r25','sbc r22, r26','sbc r23, r27','breq .+24')
    row(0x1fecc,'ldi r24, 0x00','ret ')


def before(r,site,guards):
    """Stop only at an actual guarding call. Do not ignore a second entry."""
    seen,todo = set(),[site]
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        if p not in guards:
            assert r[p]
            todo.extend(r[p])
    assert seen&guards
    return seen


def ticks(graph):
    _,g,r,c = graph
    starts = {direct.HEAD,*direct.ENTRY.values()}
    skip = {direct.ACTION,direct.SCAN,direct.MACHINE}
    def body(extra):
        return set().union(*(reach(graph,p,skip|extra) for p in starts))
    allpcs = body(set())
    assert r[FEED]=={0x2ba12,0x3b158} and r[MANAGE]=={0x70e0}
    assert r[TICK]==ORDINARY|{EXTRA,0x1f5ee}
    assert allpcs&r[TICK]==ORDINARY|{EXTRA} and allpcs&r[FEED]=={0x2ba12}
    assert RENEW in allpcs and RENEW not in body({TICK})
    # One call of serviceTemperatureTick can renew at most once.
    for start,pc in ((TICK,0x70e0),(MANAGE,0x2ba12),(FEED,RENEW)):
        assert pc in marker.local(g,[start]) and g[pc]=={pc+4}
        assert RENEW not in reach(graph,start,{pc})
        assert RENEW not in reach(graph,pc+4,set())
    # Reverse all entries, including the tail jump to serviceThermalEmergency.
    guards = {p for p in r[CHECK] if c.get(p)==CHECK}
    assert r[0x8fdc]=={0x9e1c,0x36338,0x36356}
    assert c[0x36338]==c[0x36356]==0x8fdc and g[0x9e1c]=={0x8fdc}
    assert RENEW not in reach(graph,CHECK,set())
    sizes = {}
    for site in sorted(ORDINARY):
        seen = before(r,site,guards)
        assert not (seen-guards)&starts
        calls = (seen&c.keys())-guards-{site}
        assert calls==({0x8fdc,0x8fe0,0x36338,0x36356} if site==0x8fee else set())
        # Two calls enter the emergency path itself, the two other
        # callees run before the tick and cannot renew.
        for p in calls-{0x36338,0x36356}:
            assert RENEW not in reach(graph,c[p],set())
        sizes[hex(site)] = [len(seen),len(seen&guards)]
    assert list(sizes.values())==[[53,11],[3,1],[4,1]]
    return sizes


def service(graph):
    _,g,r,c = graph
    assert g[CHECK]=={0x70ec} and c[0x70ec]==POLL and r[0xd3c2]=={0xf270}
    assert RENEW not in reach(graph,POLL,set())
    assert r[POLL]=={0x70ec,0x103e0,0x10494,0x104fc}
    # Healthy transport, terminal zero. No skipped poll on an empty
    # ring without a pending ACK: it clears the progress deadline.
    stops = {SAMPLE,RESET}
    gates = {0xf25c:0xf260,0xf268:0xf26a}
    marker.until(g,POLL,stops,gates)
    for p in gates:
        assert 0xf280 in marker.local(g|{k:set() for k in stops},[POLL],
                                       {k:v for k,v in gates.items() if k!=p})
    assert SAMPLE not in reach(graph,direct.HEAD,{POLL})
    assert RENEW not in reach(graph,SAMPLE,set())


def compensation(graph):
    _,g,r,c = graph
    starts = {direct.HEAD,*direct.ENTRY.values()}
    skip = {direct.ACTION,direct.SCAN,direct.MACHINE}
    allpcs = set().union(*(reach(graph,p,skip) for p in starts))
    assert r[CMP]&allpcs=={0x5614}
    assert r[0x557e]&allpcs=={0x7c0a,0x7cd8,0x7dc0,0x203f8,0x205c6,0x23b12}
    assert 0x5614 not in set().union(*(reach(graph,p,skip|{0x557e}) for p in starts))
    assert r[0x1fed4]=={CMP,0x1fefc}
    chain(r,0x1fed4,0x1fed8,0x1feda,0x1fedc,EXTRA)
    assert c[0x1fed4]==WAIT and g[0x1feda]=={0x1fedc,0x1fefe}
    assert g[0x1fefc]=={0x1fed4} and g[0x1fece]==set()
    assert c[0x247a8]==0x1fe8a and g[0x1feb2]=={0x1feb4,0x1fecc}
    assert 0x1fecc in marker.local(g,[0x1fe8a],{0x1feb2:0x1fecc})
    loop = reach(graph,CMP,set())
    assert {RENEW,EXTRA,0x1fefc}<=loop and POLL not in loop
    assert EXTRA in reach(graph,0x1fee4,set())
    assert RENEW not in reach(graph,CMP,{EXTRA})


def intervals(extra):
    """Thermal intervals intersecting a gap with extra CMP renewals."""
    if type(extra) is not int or extra<0:
        raise ValueError('Expected nonnegative CMP renewal count')
    return 2+extra


def controls(img,cycles):
    for pending in (0,1):
        for n in range(64):
            cpu = replay.start(img)
            cpu.put(replay.ACTIVE,1)
            cpu.put(replay.tx.HEAD,n)
            cpu.put(replay.room.PUBLISHED,n,2)
            cpu.put(replay.ACK,pending)
            cpu.put(replay.ACK-4,17,4)
            assert not cpu.call(CHECK,cycles)
            pcs = {p for p,t,f in cpu.trace}
            assert POLL in pcs and pcs&{RESET,SAMPLE}==({SAMPLE} if pending or n else {RESET})
            assert cpu.get(replay.ACTIVE)==int(bool(pending or n))
    for applied in (0,1):
        cpu = replay.start(img)
        cpu.put(0x487,1)
        cpu.put(0x45e,1234,4)
        cpu.put(0x46e,applied,4)
        assert cpu.call(WAIT,cycles)==applied


def run(root,archive,sources=None):
    if not __debug__:
        raise ValueError('Enable assertions')
    files = direct.job.sense.sources(sources or root)
    img = replay.tx.w.cold_boot.linked.Image(archive,replay.tx.w.image.BOARD)
    def inspect(ins,irq,g,r,c):
        from pwm_sample_state import edge_cycles
        @cache
        def cycles(p,q):
            return edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
        graph = None,g,r,c
        direct.anchors(ins)
        assert direct.profile(ins,graph,files)['longCallers']==['0x711a']
        anchors(ins)
        fault.reject_changes(anchors,ins,{0x70ec:'0xf152',0x2ba12:'0xef1e',0xefce:'0x0129, r20',
            0xf268:'.+20',0xf27c:'0x04e9, r24',0x1feda:'.+32',0x1feb2:'.+22',
            0x1fefc:'.-44',0x1fe9a:'r24, 0x046a',0x247a8:'0x1fe8c'})
        sizes = ticks(graph)
        service(graph)
        compensation(graph)
        controls(img,cycles)
        return dict(guarded=sizes,serviceCases=128,extraCaller=hex(EXTRA),
                    noExtraIntervals=intervals(0),archive=fault.m.ARCHIVE,
                    conditional=True,runHistory=False,unconditionalPairReduction=0,
                    physicalAcceptance=False,releaseProof=False)
    with patch.object(fault,'check_graph',inspect):
        return fault.prepare(archive,root)


if __name__=='__main__':
    if len(sys.argv) not in (3,4):
        raise SystemExit('wait_activepoll.py SOURCE ARDUINO_2995_ZIP [SKETCH_ROOT]')
    print('WAIT_ACTIVEPOLL',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
