"""X44 #2995. Which full foreground stops can follow an inner X at 0xe802?

Use the queued-slot, object, IRQ and clock premises of wait_activecut.
The V2 profile additionally restricts dispatch, panel and scan activity.
"""
from functools import partial
import json
from pathlib import Path
import struct
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import heatwait_marker as marker, wait_activecut as cut, wait_activewire as wire
from joint import wait_job as job

fault,duty,chain = marker.fault,marker.duty,marker.chain
reach = fault.ticket.reachable
HEAD,WORK,DIAG,CLI = 0x36304,0x36408,0x363fa,0x27812
ACTION,SCAN,MACHINE = 0x15700,0x321fa,0xaf78
PUBLISH = duty.heatwait.PUBLISH
ENTRY = {104:0xb040,105:0xbe10,110:0xaffa,114:0xb0ae,400:0xb346}
ZERO_BED = {0x277ee,0x27df0,0x32e40,0x33198}
CALLERS = {0x711a,0x115f0,DIAG,0xbf26,0xbfac}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(p,*ops):
        for item in ops:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(0x27834,'cpi r25, 0x07','breq .+48','call 0x2b444')
    row(0x27870,'lds r24, 0x0aa2','subi r24, 0x01','cpi r24, 0x06','brcs .-18',
        'ldi r24, 0x05','rjmp .-78')
    row(0x1705a,'lds r25, 0x0aa2','cpse r25, r1','rjmp .+40')
    row(0x32642,'lds r25, 0x0aa2','subi r25, 0x08','cpi r25, 0x02','brcc .+6')
    row(0x32866,'lds r24, 0x0aa2','cpi r24, 0x08','breq .+2')
    row(0x3307c,'ldi r24, 0x08','sts 0x0aa2, r24')
    row(0x27406,'sts 0x168f, r1')
    row(0x711e,'lds r25, 0x0aa2','subi r25, 0x01','ldi r24, 0x01','cpi r25, 0x06',
        'brcs .+2','ldi r24, 0x00','pop r28')
    row(HEAD,'call 0x70ea','lds r25, 0x1700','cpi r25, 0x02','brcc .+36',
        'lds r18, 0x04bf','and r18, r18','brne .+2','rjmp .+156',
        'and r24, r24','brne .+2','rjmp .+232')
    row(0x363b6,'cpse r25, r1','rjmp .-160','lds r25, 0x178e','and r25, r25',
        'brne .+2','rjmp .-170','ldi r18, 0x01','sts 0x04bf, r18')
    row(0x363dc,'and r24, r24','breq .+24')
    row(0x8bb0,'lds r24, 0x0aa2','subi r24, 0x01','cpi r24, 0x06','brcc .+68')
    row(0x8c0e,'lds r24, 0x168f','cpse r24, r1','rjmp .+34')
    row(0xf16a,'lds r25, 0x0aa2','subi r25, 0x01','cpi r25, 0x06','brcc .+12')
    row(0x115d4,'mov r28, r24','call 0x1f5e2','cpse r28, r1','rjmp .+22',
        'call 0xf152','and r24, r24','breq .+14','call 0x115a0','and r24, r24','breq .+6')
    row(0x115a0,'lds r24, 0x07c3','and r24, r24','breq .+10','lds r25, 0x0aa2',
        'ldi r24, 0x01','cpse r25, r1','ldi r24, 0x00')
    row(0xafb0,'movw r26, r24','adiw r26, 0x06','ld r14, x+','ld r15, x')
    row(0x33320,'ldi r20, 0x01','call 0xaaae')
    row(0x2bd1a,'movw r24, r16','call 0x2b314')
    row(0x2bd2c,'movw r24, r16','call 0x2b338')
    row(0xf092,'ori r24, 0x02','sts 0x06b9, r24')
    row(0x321f2,'call 0x24572','and r24, r24','breq .+76')
    row(0xab16,'ldi r24, 0xbe','ldi r25, 0x02','call 0x2b168')
    for p in ZERO_BED:
        row(p-6,'ldi r22, 0x00','ldi r23, 0x00','movw r24, r22','call 0xabde')


def occupied(code):
    """Distinguish a productive X from other visits to the same CLI."""
    irq = marker.objects.irq
    edges = {}
    irq.audit(code,17,edges=edges)
    rules = cut.active.RULES
    assert rules[0xebea]==0xebec and rules[0xebf0]==0xebf2
    todo,seen = [((irq.VECTORS[17],()),False,False,False,False)],set()
    while todo:
        state = todo.pop()
        if state in seen:
            continue
        seen.add(state)
        u,count,pulse,retired,hit = state
        count |= u[0]==0xebf0
        pulse |= u[0]==cut.active.X
        retired |= u[0] in (0x27406,0x28480)
        hit |= u[0]==cut.END
        todo.extend((v,count,pulse,retired,hit) for v in edges[u]
                    if rules.get(u[0],v[0])==v[0])
    assert {(count,retired) for u,count,pulse,retired,_ in seen
            if u[0]==cut.END and pulse}=={(True,False)}
    assert {(pulse,count,retired) for u,count,pulse,retired,hit in seen
            if hit and not edges[u]}=={(True,True,False),(False,True,True),(False,True,False)}


def clean(ins,graph):
    """Active queue and a full cut require a zero terminal before admission."""
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    assert r[0x2780a]==CALLERS and cut.CLI==CLI
    # marker.owners and heatwait.accepted recheck the complete set of
    # nonzero terminal writes. Settings (7) is already disposed.
    assert marker.writes(op,ins,0xaa2)=={0x7132,0x116a0,0x246e6,0x246f2,0x27754,
        0x27782,0x27830,0x3264e,0x32872,0x3307e}
    assert [op(p) for p in (0x7130,0x1169e,0x246e4,0x246f0,0x27752,0x27780,
                             0x2782e,0x2787a,0x27888,0x3264c,0x32870,0x3307c)]==[
        ('ldi',f'r{reg}, 0x{v:02x}') for reg,v in
        ((24,2),(24,7),(24,2),(24,1),(24,4),(24,4),(24,3),(24,5),(24,6),(25,10),(24,9),(24,8))]
    chain(r,0x1705a,0x1705e,0x17062)
    assert PUBLISH not in reach(graph,0x17056,{0x17062})
    # Mechanical state 8 discards the queue on the same foreground path,
    # before any new foreground stop. States 9 and 10 require 8 or 9.
    chain(r,0x32642,0x32646,0x32648,0x3264a,0x3264c,0x3264e)
    chain(r,0x32866,0x3286a,0x3286c,0x32870,0x32872)
    assert c[0x3309c]==0x273fe
    marker.until(g,0x3307e,{0x3309c})
    marker.until(g,0x273fe,{0x27406})
    assert not (CALLERS|{PUBLISH})&reach(graph,0x3307e,{0x3309c})
    assert not (CALLERS|{PUBLISH})&reach(graph,0x273fe,{0x27406})
    assert g[0x27836]=={0x27838,0x27868} and g[0x27878]=={0x2787a,0x27868}
    assert g[0x2782c]=={0x2782e,0x27868} and g[0x27854]=={0x27856,0x27858}
    assert [x for x in range(8) if ((x-1)&255)>=6 and x!=7]==[0]


def diagnostic(code,ins,graph):
    """A normal visit cannot turn into a diagnostic failure while queued."""
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    # First normal visit containing the last publication. Prior dispatch
    # is indispensable even with arbitrarily many active-unit iterations.
    assert PUBLISH not in reach(graph,fault.fg.MAIN,{HEAD})
    assert PUBLISH not in reach(graph,HEAD,{WORK,0x363e0,0x363f8})
    assert not {PUBLISH,WORK,DIAG}&reach(graph,0x36334,{HEAD})
    assert PUBLISH in reach(graph,WORK,{HEAD})
    # At zero terminal serviceTransportFailure returns false. Its result
    # survives to the tests for terminal-only work at 3631c and 363de.
    assert {p for p in marker.local(g,[0x70ea]) if not g[p]}=={0x712e}
    chain(r,0x711e,0x7122,0x7124,0x7126,0x7128,0x712a)
    assert r[0x712c]=={0x7128,0x712a} and r[0x712e]=={0x712c}
    assert g[0x712a]=={0x712c} and op(0x712e)==('ret','')
    assert r[0x363e0]=={0x36320,0x363de,0x36406}
    assert r[0x36320]=={0x3631c}
    chain(r,DIAG,0x363fe,0x36402,0x36404,0x36406)
    assert r[WORK]=={0x3631e,0x36406} and g[0x3631e]=={WORK}
    # Map a one-shot check to its exits. A pending phase 1 is allowed,
    # even with writer failure. A first failure sets the reported byte
    # before either the call or the continuation.
    seen = {0x36304,0x36334,0x363e0,0x363f8,WORK,0x363c6}
    start = 0x36308
    assert g[HEAD]=={start} and g[0x363de]=={0x363e0,0x363f8}
    assert r[DIAG]=={0x363f8} and r[0x363f8]=={0x363de}
    assert r[0x363dc]=={0x363d8}
    front = marker.local(g|{p:set() for p in seen-{0x363c6}},[start])
    assert front&c.keys()=={WORK} and {p for p in front-seen if op(p)[1].startswith('r24,')}=={0x3631a,0x363dc}
    assert marker.writes(op,ins,0x4bf)=={0x363c6}
    chain(r,0x363c4,0x363c6)
    for phase in (0,1,2,255):
        for reported in (0,1):
            for failed in (0,1):
                gates = {0x3630e:0x36334 if phase>=2 else 0x36310,
                         0x36316:0x3631a if reported else 0x36318,
                         0x363b6:0x363b8 if phase else 0x363ba,
                         0x363c0:0x363c4 if failed else 0x363c2,0x3631c:0x3631e}
                path = marker.local(g|{p:set() for p in seen},[start],gates)
                expected = 0x36334 if phase>=2 else (
                    0x363c6 if not (reported or phase) and failed else WORK)
                assert path&seen=={expected}
    # A publication can only precede, never follow, that iteration's
    # closing diagnostic service. With queue positive it does no work.
    assert r[0x8b6c]=={0x363f2} and g[0x363f2]=={0x363f6} and g[0x363f6]=={HEAD}
    assert PUBLISH not in reach(graph,0x8b6c,set())
    chain(r,0x8bb0,0x8bb4,0x8bb6,0x8bb8,0x8bfe)
    chain(r,0x8c0e,0x8c12,0x8c16)
    assert g[0x8c14]=={0x8c38} and not g[0x8c38]
    gated = None,g|{0x8bb8:{0x8bfe},0x8c12:{0x8c14}},r,c
    watched = {0x1700,0x178e,0x4bf}
    assert not any(watched&s for s in marker.objects.expected().values())
    def writes(path):
        return set().union(*(marker.writes(op,path,a) for a in watched))
    after = reach(gated,WORK,{HEAD})|reach(graph,0x70ea,set())
    assert not writes(after) and not {0x19004,0x17a88}&after
    assert {0x19004,0x17a88,0x30a9a}<=reach(graph,WORK,{HEAD})
    for v in marker.objects.irq.VECTORS:
        assert not writes(marker.objects.irq.audit(code,v)[1])
    return dict(guardCases=16,activeUnitPublishes=False,queuedFullCut=False)


def transport(graph,ins):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    # Both callers must observe transportFailed(). At zero terminal
    # its fourth test, emergency plus replay, cannot produce true.
    chain(r,0x7110,0x7114,0x7116,0x7118,0x711a)
    chain(r,0x115da,0x115de,0x115e2,0x115e4,0x115e6,0x115ea,0x115ec,0x115ee,0x115f0)
    assert c[0x7110]==c[0x115de]==0xf152
    gates = {0xf156:0xf15a,0xf160:0xf162,0xf168:0xf16a,0xf172:0xf180}
    path = marker.local(g,[0xf152],gates)
    assert {p for p in path if not g[p]}=={0xf180}
    assert not {0xf174,0xf17e,0xf158}&path and 0xf152 in path
    assert {p for p in path if op(p)[1].startswith('r24,')}=={0xf152,0xf156}
    for p in gates.keys()-{0xf172}:
        assert {0xf158,0xf17e}&marker.local(g,[0xf152],{k:v for k,v in gates.items() if k!=p})
    assert all(r[p]=={p-2} for p in r[0x115d2])
    frames = {p:op(p-2) for p in r[0x115d2]}
    assert frames.pop(0xadc2)==('ldi','r24, 0x01')
    assert len(frames)==7 and set(frames.values())=={('ldi','r24, 0x00')}
    return dict(meshIdleEntries=len(frames),frameExcluded='0xadc2',
                requiredAny=['blocking TX failure','low seven loss bits nonzero','fatal replay'])


def heatwait(graph):
    """Necessary events inside the last periodic visit of a losing M116."""
    # heatwait.accepted, heatwait.multiple and heatwait_duty.inhibit
    # rule out terminal stores, a blocked print phase, empty queue,
    # pressure discard and both sensor/legacy inhibit bits.
    blocked = {0x7132,0x27754,0x27782,0x27830,0x116a0,0x277cc,
               0x32bb6,0x3309c,0x2b500,0xf094}
    events = {ACTION,SCAN,0x33322,0x2bd1c,0x2bd2e}
    def pump(extra):
        return reach(graph,marker.PUMP,blocked|extra)
    targets = duty.heatwait.TARGETS
    core = pump(events)
    assert not core&(targets|{0x2b4ca,0x277e4,PUBLISH})
    assert {0x15da2,0x321f2,0x32cdc,0x33320}<=core
    for p in events:
        assert targets&pump(events-{p})
    return dict(queuedCaller='0xbfac',requiredAny=list(map(hex,sorted(events))),
                f1ByLoss=[cut.direct.fees()[k][2] for k in ('hotendZero','bedZero','bothZero')])


def dispatch(op,g,m):
    """Follow the linked 16-bit binary search until the first handler."""
    if type(m) is not int or m not in ENTRY.keys()|{109,116,140,190}:
        raise ValueError('Unreviewed M code')
    regs = {'r1':0,'r14':m&255,'r15':m>>8}
    pc = 0xafb8
    for _ in range(70):
        if pc in set(ENTRY.values())|{0xbe6a,0xbf44,0xb0e6,0xbfca}:
            return pc
        name,args = op(pc)
        if name in ('ldi','cp','cpc'):
            a,b = args.split(', ')
            if name=='ldi':
                assert int(a[1:])>=16
                regs[a] = int(b,16)
            else:
                value = regs[a]-regs[b]-(carry if name=='cpc' else 0)
                carry = value<0
                equal = (value&255)==0 and (name=='cp' or equal)
            assert g[pc]=={pc+2}
            pc += 2
        elif name in ('jmp','rjmp'):
            pc, = g[pc]
        else:
            assert len(g[pc])==2 and pc+2 in g[pc]
            taken = {'brcs':carry,'brcc':not carry,'breq':equal,'brne':not equal}[name]
            pc = next(iter(g[pc]-{pc+2})) if taken else pc+2
    raise AssertionError('Dispatcher did not reach a reviewed entry')


def suffix(packets):
    if len(packets)!=259:
        raise ValueError('Expected all V2 packets')
    for frame,values in zip(packets[-3:],[(0x1083,0,271,400),(0x1083,0,272,114),
                                           (0x1483,0,273,104,0)],strict=True):
        body = struct.pack('<HHHH'+('i' if len(values)==5 else ''),*values)
        check = sum(body)%255,sum(i*b for i,b in enumerate(reversed(body),1))%255
        if frame!=body+bytes(check):
            raise ValueError('Unexpected command after the 256 moves')


def profile(ins,graph,files):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    # Check the two ASCII batches, first 256 packets and all trailing
    # packets, without treating transmission as proof of correct dispatch.
    assert len(job.moves())==257
    with patch.object(job.binary.solo_route.Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
        host = job.binary.Stream(None,None,None)
    suffix(host.packets)
    assert r[MACHINE]=={0x34a96} and c[0x34a96]==MACHINE
    assert marker.local(g|{0xafb8:set()},[MACHINE])==set(range(MACHINE,0xafba,2))
    assert {m:dispatch(op,g,m) for m in ENTRY}==ENTRY
    # Keep the complete outer loop, including arbitrary G handlers and
    # the continuation of dispatchMachine. Add the selected bodies.
    starts = {HEAD,*ENTRY.values()}
    def paths(stops):
        return set().union(*(reach(graph,p,stops) for p in starts))
    skip = {MACHINE,ACTION,SCAN}
    body = paths(skip)
    assert c[0x321f2]==0x24572 and g[0x321f8]=={SCAN,0x32246}
    assert {PUBLISH,0x15da2,0x321f2,0x34a96,duty.PID}<=body
    assert body&CALLERS=={0x711a,DIAG}
    assert cut.SET not in body and 0x115d2 not in body
    assert body&r[0x2b168]=={0xab1a,0xacca,0xacda}
    assert body&r[0xabde]==ZERO_BED and r[0xabde]-body=={0x14262,0x14c7e,0x15564,0xb10e,0xc01c}
    assert r[duty.DUTY]&body==set(duty.OFF)|{duty.PID}
    assert duty.ARM not in paths(skip|{duty.DUTY}) and 0x38e14 not in body
    chain(r,0xab16,0xab18,0xab1a)
    for p in ZERO_BED:
        chain(r,p-6,p-4,p-2,p)
    # Source-level rule for the zero argument, with the actual image's
    # controller identity, passive stores and positive PID gate in duty.
    ordered = job.mesh.ordered
    ordered(files,'Extruder.cpp','void Extruder::setHeatedBedTemperature(float temperatureInCelsius)',
        'const float limit = heatedBedController.maximumTargetC();','if (temperatureInCelsius > limit)',
        'if (temperatureInCelsius < 0)','temperatureInCelsius = 0;',
        'if (Printer::heatingInhibited()', 'temperatureInCelsius = 0;',
        'heatedBedController.setTargetTemperature(temperatureInCelsius);','return;',
        'heatedBedController.setTargetTemperature(temperatureInCelsius);')
    ordered(files,'TemperatureControl.cpp','bool TemperatureController::setTargetTemperature(',
        'target = 0;', 'if (!isHeatingTarget(target))', 'clearTargetTemperatureState();',
        'targetTemperatureC = target;')
    # Opening either omitted class restores a route to the mesh service,
    # even with the same M commands. A graph route is not a trace.
    for p in (ACTION,SCAN):
        assert 0x115f0 in paths(skip-{p})
    for m,pc in ((109,0xbf26),(190,0xbf26),(116,0xbfac),(140,0xb10e)):
        assert pc in reach(graph,dispatch(op,g,m),skip)
    return dict(machineCodes=sorted(ENTRY),v2Packets=len(host.packets),longCallers=['0x711a'],
                settingsCLIReachable=False,bedZero=True,f1=cut.direct.fees()['bedZero'][0])


def deadline(tail):
    """Reprice after completed transport shutdown, allowing T after RX1."""
    if tail not in (483,487,501) or type(tail) is not int:
        raise ValueError('Unreviewed old Timer1 cost')
    m = 84+tail+cut.direct.fees()['bedZero'][0]
    row = wire.direct(CLI,m)
    t = row['lateTimer']
    assert t==m+1 and row['second']<1532 and row['end']<2560
    assert row['second']==m+149+82+2 and row['end']==m+12+149+740+4*82
    counter = 2996-t
    assert cut.resume.bound(cut.END,t,counter)==dict(top=3000,minOrder=3000,maxAge=3002)
    assert counter+3002+84+501+4<cut.resume.d.ticks(0)==6002
    return dict(timer=t,counter=counter,agePlusCounter=counter+3002,
                third=row['lateThird'],second=row['second'],end=row['end'])


def timing(profile):
    assert (cut.END,cut.CLI,cut.READ,cut.FRAME)==(0xe802,CLI,33,640)
    assert cut.direct.fees()['any']==[718,719,795]
    assert profile['longCallers']==['0x711a'] and profile['bedZero'] and profile['f1']==677
    # First three RX services under the clock and unsplit order premises.
    steps = cut.continuous(84,cut.TAILS['unsplit'],profile['f1'],CLI)
    assert steps==[1244,1327,1410] and steps[0]+cut.READ==1277
    assert cut.continuous(84,cut.TAILS['clock'],profile['f1'],CLI) is None
    assert cut.continuous(84,cut.TAILS['unsplit'],718,CLI) is None
    assert cut.continuous(74,cut.TAILS['unsplit'],730,CLI) is None
    short = cut.before(84)['shortWithOneA'][hex(CLI)]
    assert short<=1094
    relaxed = {k:deadline(cut.TAILS[k]) for k in ('unsplit','clock','full')}
    assert [v['third'] for v in relaxed.values()]==[1280,1282,1296]
    return dict(relaxed=relaxed,firstRead=steps[0]+cut.READ,thirdReturn=steps[-1]+cut.R,
                shortReturn=short,clock=cut.clock(84),tail=cut.TAILS['unsplit'],tx=84)


def run(root,archive,sources=None):
    if not __debug__:
        raise ValueError('Enable assertions')
    files = job.sense.sources(sources or root)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    graph = fault.fg.graph(code)
    rows = []
    def inspect(g,start,ins,irq,*args):
        anchors(ins)
        fault.reject_changes(anchors,ins,{0x27834:'r25, 0x06',0x1705a:'r25, 0x0aa1',
            0x32646:'r25, 0x07',0x3286a:'r24, 0x07',0x27406:'0x168f, r24',0x3630c:'r25, 0x01',
            0x363b6:'r25, r2',0x363c6:'0x04bf, r1',0x8c0e:'r24, 0x168e',0x8bb8:'.+66',
            0xf172:'.+10',0x115da:'r28, r2',0x115de:'0x115a0',0xafb2:'r26, 0x04',
            0x33320:'r20, 0x00',0x2bd1c:'0x2b338',0xf092:'r24, 0x01',
            0x321f8:'.+74',0xab16:'r24, 0x58',0x277e8:'r22, 0x01',0x33196:'r24, r20'})
        clean(ins,graph)
        diag = diagnostic(code,ins,graph)
        tx = transport(graph,ins)
        v2 = profile(ins,graph,files)
        assert cut.linked(root,archive,g,start,ins,irq,*args)==cut.TAILS
        occupied(code)
        rows.append(dict(diagnostic=diag,transport=tx,heatWait=heatwait(graph),
                         profile=v2,timing=timing(v2)))
    cut.resume.d.solo_tx_phase.run(root,archive,follow=inspect)
    result, = rows
    return dict(**result,archive=fault.m.ARCHIVE,pair=['0xe802','0x27812'],
                conditional=True,firstGapOnly=True,runHistory=False,
                unconditionalPairReduction=0,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv) not in (3,4):
        raise SystemExit('wait_activedirect.py SOURCE ARDUINO_2995_ZIP [SKETCH_ROOT]')
    print('WAIT_ACTIVEDIRECT',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
