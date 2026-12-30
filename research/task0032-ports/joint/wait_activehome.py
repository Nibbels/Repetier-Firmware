"""X44 #2995. Earlier CMP waits cannot precede an open Z at the V2 stop.

One admitted G28 at most, intact FIFO and foreground, terminal zero up
to the stop. Use the clock premises of wait_activeclock separately.
"""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import solo_qual_startup
from joint import wait_activeclock as clock

poll,replay = clock.poll,clock.replay
direct,marker,fault = poll.direct,poll.marker,poll.fault
chain,reach = poll.chain,poll.reach
EXTRA,OFF,SET,HOME,ARM = poll.EXTRA,0x7b70,0x557e,0x347f0,0x347fa
ENABLED,TARGET,ACTUAL = 0x488,0x46a,0x46e
ON,PUBLISH,STOP = 0x247f8,0x7900,0x711a
FRONT,POP = 0xf3ec,0xf3c4
# Compare base, branch if unequal, first store to the applied value.
GUARDS = ((0x29364,0x2938c,0x293e4),(0x2d870,0x2d8ac,0x2d8f8),(0x310c8,0x310f0,0x3127a))
EXPECTED = [(4,28),(2,104),(2,105),(4,1),(4,1),(2,400),(2,114)]+[(4,1)]*256+[
    (2,400),(2,114),(2,104)]


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(p,*items):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
        return p
    row(0x36452,'call 0xf3ec','movw r16, r24','or r24, r25','brne .+2')
    row(0x364c0,'movw r24, r16','call 0x341e8','call 0xf3c4')
    row(0x34218,'movw r12, r24')
    row(0x34290,'movw r30, r12','ld r18, z','ldd r19, z+1','cpse r24, r1',
        'rjmp .+70','sbrc r18, 2','rjmp .+56','sbrs r18, 1')
    row(0x342e0,'sbrs r18, 2','rjmp .+1964','movw r26, r12','adiw r26, 0x08',
        'ld r24, x+','ld r25, x','sbiw r26, 0x09','cpi r24, 0x1c','cpc r25, r1',
        'brne .+2','rjmp .+1122')
    row(HOME,'call 0x2382c','and r24, r24','brne .+2','rjmp .-1436','call 0x247b6')
    row(0x247f6,'ldi r24, 0x01','sts 0x0488, r24')
    row(0x78e8,'in r18, 0x3f','cli ','lds r19, 0x0488','and r19, r19','breq .+84')
    row(0x16ad0,'lds r25, 0x0aa2','ldi r24, 0x01','and r25, r25','breq .+8')
    row(0x16ae2,'ret ')
    row(0x7d7a,'in r28, 0x3f','cli ','call 0x16ad0','and r24, r24','brne .+2',
        'rjmp .+302',*(f'sts 0x{a:04x}, r1' for a in (*range(0x47a,0x47e),
        *range(TARGET,ACTUAL+4))),'out 0x3f, r28')
    for base,test,store in GUARDS:
        reg = 8 if base==0x310c8 else 20
        pc = row(base,*(f'lds r{reg+i}, 0x{TARGET+i:04x}' for i in range(4)),
                 *(f'lds r{24+i}, 0x{ACTUAL+i:04x}' for i in range(4)),
                 *(f'{"sbc" if i else "sub"} r{reg+i}, r{24+i}' for i in range(4)))
        if base==0x2d870:
            pc = row(pc,'mov r8, r15','mov r0, r15','add r0, r0','sbc r9, r9',
                     'sbc r10, r10','sbc r11, r11','cp r20, r1','cpc r21, r1',
                     'cpc r22, r1','cpc r23, r1')
        assert pc==test
        row(test,'brne .+54' if base==0x310c8 else 'brne .+2')
        row(store,*(f'sts 0x{ACTUAL+i:04x}, r{24+i}' for i in range(4)))


def irq_zero(code,op):
    """No first change away from zero in any Timer1 context."""
    irq = marker.objects.irq
    watched = {ENABLED,*range(TARGET,ACTUAL+4),*range(0x1690,0x16ed)}
    assert not any(watched&targets for targets in marker.objects.expected().values())
    stores = {base+i*4 for _,_,base in GUARDS for i in range(4)}
    edges = {}
    for v in irq.VECTORS:
        pcs = irq.audit(code,v,edges=edges if v==17 else {})[1]
        hits = {p for p in pcs if op(p)[0]=='sts' and int(op(p)[1].split(',')[0],16) in watched}
        assert hits==(stores if v==17 else set())
    prev = {}
    for u,children in edges.items():
        for v in children:
            prev.setdefault(v[0],set()).add(u[0])
    for base,test,_ in GUARDS:
        chain(prev,*sorted(p for p in prev if base<=p<=test))
    def reached(opened=None):
        gates = {p:p+2 for _,p,_ in GUARDS if p!=opened}
        seen,todo = set(),[(irq.VECTORS[17],())]
        while todo:
            u = todo.pop()
            if u in seen:
                continue
            seen.add(u)
            todo.extend(v for v in edges[u] if gates.get(u[0],v[0])==v[0])
        return {u[0] for u in seen}
    zero = reached()
    assert not stores&zero
    for _,test,base in GUARDS:
        assert {test,test+2}<=zero
        assert stores&reached(test)=={base+4*i for i in range(4)}


def owners(code,img,ins,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    solo_qual_startup.startup(code,graph)
    assert img.addr('Printer::zMotion')+12==TARGET
    assert not any(img.initial[TARGET:ACTUAL+4]) and not img.initial[ENABLED]
    assert marker.writes(op,ins,ENABLED)=={0xd884,ON}
    for i in range(4):
        zero = {base+4*i for base in (0x7d98,0xd888,0x23c26)}
        assert marker.writes(op,ins,TARGET+i)==zero|{PUBLISH+4*i}
        assert marker.writes(op,ins,ACTUAL+i)=={0x7da8+4*i,0x23c36+4*i,
                                                *(base+4*i for _,_,base in GUARDS)}
        assert all(op(pc)[1].endswith(', r1') for pc in zero|{0x7da8+4*i,0x23c36+4*i})
    irq_zero(code,op)
    # The sole foreground nonzero target publication checks the enable
    # byte under CLI again, even if an earlier sample was stale.
    chain(r,0x78e8,0x78ea,0x78ec,0x78f0,*range(0x78f2,0x7900,2),
          *range(0x7900,0x7910,4))
    assert g[0x78f2]=={0x78f4,0x7948}
    startup = reach(graph,fault.fg.MAIN,{direct.HEAD})
    assert not {ON,0x1009c,0x1029c,*(base for _,_,base in GUARDS)}&startup
    assert PUBLISH in startup and PUBLISH not in reach(graph,fault.fg.MAIN,{direct.HEAD,0x78f4})


def command(code,ins,graph):
    """Only FIFO fronts marked G with the full 16-bit value 28 can home."""
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    assert r[0x341e8]=={0x364c2} and g[0x364c2]=={0x364c6}
    chain(r,0x36452,0x36456)
    chain(r,0x364c0,0x364c2)
    for i in (0,1):
        for pc,reg,origin in ((0x364c0,16,0x36456),(0x342e4,12,0x34218),(0x34290,12,0x34218)):
            assert marker.duty.origins(code,graph,pc,reg+i)=={origin}
    segment = marker.region(graph,0x34290,0x342e0)
    assert not segment&c.keys()
    assert {p for p in segment if op(p)[1].startswith('r18,')}=={0x34292,0x3429a,0x3429e,0x342e0}
    assert g[0x342e0]=={0x342e2,0x342e4} and g[0x342f2]=={0x342f4,0x342f6}
    chain(r,0x342e0,*range(0x342e4,0x342f6,2),0x34758)
    assert 0x34758 in marker.region(graph,0x342f4,HOME)
    chain(r,HOME,0x347f4,0x347f6,ARM)
    # A nested receive can append, never retire or redispatch a front.
    assert marker.writes(op,ins,0x16ea)=={0xf3d6,0xf3e6,0x3b384}
    assert marker.writes(op,ins,0x16ec)=={0xf3e0,0x1009c,0x1029c,0x3b38c}
    assert r[POP]=={0x36340,0x363ec,0x364c6}
    for p in marker.region(graph,0x36456,0x364c0)&c.keys():
        assert not {POP,0x341e8}&reach(graph,c[p],set())


def profile(graph):
    _,g,r,c = graph
    starts = {direct.HEAD,*direct.ENTRY.values()}
    skip = {direct.ACTION,direct.SCAN,direct.MACHINE}
    def body(extra):
        return set().union(*(reach(graph,p,skip|extra) for p in starts))
    allpcs = body(set())
    assert r[0x247b6]&allpcs=={ARM} and r[0x2382c]&allpcs=={HOME}
    assert r[OFF]&allpcs=={0x28072,0x32dfc,0x33184}
    assert ON in allpcs and EXTRA in allpcs
    assert {ON,HOME,ARM}.isdisjoint(body({0x342f4}))
    assert not {HOME,ARM,POP,0x341e8}&reach(graph,0x2382c,skip)
    assert not {HOME,ARM,POP,0x341e8}&reach(graph,0x347fe,skip)
    assert not {SET,EXTRA,ON}&body({HOME,OFF})
    assert not {0x341e8,POP}&reach(graph,0x34218,skip)
    for p in direct.ENTRY.values():
        assert not {HOME,ARM,0x341e8,POP}&reach(graph,p,skip)
    assert ON not in body({ARM}) and ON in reach(graph,c[ARM],set())
    assert {0x203f8,0x205c6,0x23b12}<=reach(graph,c[HOME],skip)
    assert not {0x203f8,0x205c6,0x23b12}&body({HOME})
    assert EXTRA in reach(graph,OFF,set()) and EXTRA in reach(graph,c[HOME],skip)


def unwind(graph):
    """Keep arbitrary CMP iterations, including a nonreturning wait."""
    _,g,r,c = graph
    path = reach(graph,OFF,set())
    assert not {STOP,direct.CLI,poll.POLL,ON,PUBLISH}&path
    assert EXTRA not in reach(graph,OFF,{0x7c0a,0x7cd8,0x7dc0})
    assert EXTRA not in reach(graph,SET,{0x5614})
    assert c[0x1fed0]==0xd850 and 0xd884 in marker.until(g,0xd850,{0xd884})
    assert not {PUBLISH,ON,EXTRA}&reach(graph,0xd850,set())
    assert EXTRA not in marker.local(g,[poll.CMP],{0x1feda:0x1fefe})
    # Terminal zero forces mayDisableMotors true at the Z lock. No
    # earlier exit after either X or Y has returned from setHomed.
    chain(r,0x16ad0,0x16ad4,0x16ad6,0x16ad8)
    assert g[0x16ad8]=={0x16ada,0x16ae2}
    chain(r,0x7d7a,0x7d7c,0x7d7e,0x7d82,0x7d84,*range(0x7d88,0x7dbc,4),
          0x7dba,0x7dbc,0x7dbe,0x7dc0)
    for pc in (0x7c0a,0x7cd8):
        assert c[pc]==SET and g[pc]=={pc+4}
        assert 0x7d84 in marker.until(g,pc+4,{0x7db8},{0x7d84:0x7d88})
        assert 0x7f22 in marker.local(g|{0x7db8:set()},[pc+4],{0x7d84:0x7d86})
    assert c[0x7dc0]==SET and EXTRA not in reach(graph,0x7dc4,set())
    assert not {ON,PUBLISH,EXTRA}&reach(graph,0x2780a,{direct.CLI})


def witness(homes,*,clean=True,clears=True):
    """Conservative event graph. A witness is a model path, not a print."""
    if type(homes) is not int or not 0<=homes<=2 or type(clean) is not bool or type(clears) is not bool:
        raise ValueError('Expected zero to two G28 commands and Boolean premises')
    todo,seen = [((homes,False,not clean,False),[])],set()
    while todo:
        state,path = todo.pop()
        if state in seen:
            continue
        seen.add(state)
        left,enabled,nonzero,extra = state
        if extra and nonzero:
            return path
        if left:
            todo.append(((left-1,True,nonzero,extra),path+['enable']))
        if enabled:
            todo.append(((left,True,True,extra),path+['publish']))
        if nonzero:
            todo.append(((left,False,not clears,True),path+['extra']))
    return None


def fifo(img,cycles):
    binary = direct.job.binary
    with patch.object(binary.solo_route.Route,'__init__',lambda obj,*args:setattr(obj,'rows',{})):
        host = binary.Stream(None,None,None)
    direct.suffix(host.packets)
    frames = b''.join(host.batches[:2]).splitlines(keepends=True)+host.packets
    assert len(frames)==267
    for depth in (1,2):
        cpu = replay.start(img)
        commands = []
        def pop():
            cpu.call(FRONT,cycles)
            slot = cpu.r[24]+cpu.r[25]*256
            assert slot==replay.gap.QUEUE+45*cpu.get(0x16ea)
            flags = cpu.get(slot)
            commands.append((flags&6,cpu.get(slot+(8 if flags&4 else 6),2)))
            count = cpu.get(0x16ec)
            cpu.call(POP,cycles)
            assert count==cpu.get(0x16ec)+1
        for frame in frames:
            if cpu.get(0x16ec)>=depth:
                pop()
            replay.feed(cpu,cycles,frame)
            assert not cpu.get(replay.PHASE) and not cpu.get(replay.ACK)
            cpu.put(replay.tx.TAIL,cpu.get(replay.tx.HEAD))
            cpu.put(replay.tx.B,0x98)
        while cpu.get(0x16ec):
            pop()
        assert commands==EXPECTED and commands.count((4,28))==1
    return dict(frames=len(frames),commands=len(commands),depths=[1,2],home=1)


def equal(img,cycles):
    # At zero target and actual value the Z comparison returns false.
    # The earlier scan, wake and homing tests cannot turn it into true.
    for inputs in range(8):
        cpu = replay.start(img)
        for i,addr in enumerate((0x486,0x487,0x673)):
            cpu.put(addr,((inputs>>i)&1)*(4 if i==2 else 1))
        assert not cpu.call(poll.WAIT,cycles)
        pcs = {p for p,t,f in cpu.trace}
        enters = not inputs&1 and bool(inputs&6)
        assert (0x1fe8a in pcs)==enters and (0x1fecc in pcs)==enters
    cpu = replay.start(img)
    cpu.put(0x487,1)
    cpu.put(0x45e,1234,4)
    cpu.put(ACTUAL,1,4)
    assert cpu.call(poll.WAIT,cycles)==1


def prepared(img,cycles):
    """Inject visits and the last motor step, never a Timer5 renewal."""
    class Visit(replay.room.Trial):
        def boundary(self,pc):
            if pc==EXTRA:
                self.iterations += 1
                assert self.iterations<=7
            if pc==0x8b14:
                self.put(replay.NOW,self.get(replay.NOW,4)+1,4)
            if pc==0x1fefc and self.iterations==7:
                self.put(ACTUAL,0,4)
                self.put(0x45e,1233,4)
            assert len(self.trace)<70000
            super().boundary(pc)
    cases = []
    for applied,motor,visits in ((0,1234,0),(1,1234,7),(1,0,0)):
        cpu = Visit(img)
        cpu.events,cpu.trace,cpu.iterations = [],[],0
        cpu.put(replay.tx.B,0x98)
        cpu.put(ENABLED,1)
        cpu.put(0x487,1)
        cpu.put(0x45e,motor,4)
        cpu.put(0x482,0,2)
        cpu.put(TARGET,applied,4)
        cpu.put(ACTUAL,applied,4)
        cpu.call(OFF,cycles)
        pcs = {p for p,t,f in cpu.trace}
        assert cpu.iterations==visits and {0xd884,0x7d98,0x7da8,0x7db8}<=pcs
        assert not {STOP,poll.POLL,poll.RENEW}&pcs
        assert not cpu.get(ENABLED) and not cpu.get(TARGET,4) and not cpu.get(ACTUAL,4)
        cases.append(visits)
    return cases


def run(root,archive,sources=None):
    if not __debug__:
        raise ValueError('Enable assertions')
    files = direct.job.sense.sources(sources or root)
    img = replay.tx.w.cold_boot.linked.Image(archive,replay.tx.w.image.BOARD)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    def inspect(ins,irq,g,r,c):
        from pwm_sample_state import edge_cycles
        @cache
        def cycles(p,q):
            return edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
        graph = None,g,r,c
        direct.anchors(ins)
        direct.clean(ins,graph)
        assert direct.profile(ins,graph,files)['longCallers']==['0x711a']
        poll.anchors(ins)
        poll.ticks(graph)
        poll.service(graph)
        poll.compensation(graph)
        anchors(ins)
        fault.reject_changes(anchors,ins,{0x342e6:'r26, 0x06',0x342ee:'r24, 0x1d',
            0x364c6:'0xf3ec',0x347f6:'.+4',0x78f2:'.+82',0x16ad8:'.+6',0x7d84:'.+4',
            0x7da8:'0x046e, r24',0x2938c:'.+4',0x2d8ac:'.+4',0x310f0:'.+52'})
        owners(code,img,ins,graph)
        command(code,ins,graph)
        profile(graph)
        unwind(graph)
        equal(img,cycles)
        assert witness(1) is None and witness(2) and witness(1,clean=False) and witness(1,clears=False)
        timing = clock.progress(0)
        assert timing['ageMs']==804 and timing['passes']
        return dict(fifo=fifo(img,cycles),preparedLoops=prepared(img,cycles),irqSites=len(GUARDS),
                    extraBeforeOpenZ=0,progress=timing,archive=fault.m.ARCHIVE,
                    conditional=True,runHistory=False,unconditionalPairReduction=0,
                    physicalAcceptance=False,releaseProof=False)
    with patch.object(fault,'check_graph',inspect):
        return fault.prepare(archive,root)


if __name__=='__main__':
    if len(sys.argv) not in (3,4):
        raise SystemExit('wait_activehome.py SOURCE ARDUINO_2995_ZIP [SKETCH_ROOT]')
    print('WAIT_ACTIVEHOME',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
