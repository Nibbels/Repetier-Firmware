"""X44 #2995. Costs of a blocked queue front and an E0 wake still awaiting settlement."""
from functools import partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxwarm as w, wait_rxv2 as v

COMMON = w.BASE|w.READY|v.ZERO|{0xe716:0xe780,0xe7c4:0xe7c6,0xebf0:0xebf2,
                               0xe8f4:0xe8f8,0x31456:0x31458}
HOST = {0x31422:0x31424,0x31362:0x31366,0x3136a:0x3136e,0x31370:0x31372,
        0x31396:0x3139e,0x30cba:0x30cd0,0x30cd8:0x30cdc,0x313a4:0x31398,0x31478:0x3147c}
GATES = {'blocked':{0x31422:0x31426},
         'wake':HOST|{0x30ce6:0x30ce8,0x30cf2:0x30cf6,0x30cf6:0x30cfa,0x30cfa:0x30cfc,
                      0x30d0c:0x30d0e,0x30d1e:0x30d20},
         'retry':HOST|{0x30ce6:0x30d38,0x30d46:0x30d48,0x30d68:0x30d6e,0x30d76:0x30d78}}


def restrict(h,key):
    if key not in GATES:
        raise ValueError('Expected blocked queue or cold/pending E0')
    gates = COMMON|GATES[key]
    view = nx.subgraph_view(h,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    g = view.subgraph(nx.descendants(view,w.START)|{w.START}).copy()
    assert {u for u in g if not g[u]}=={w.END}
    assert {u for u in g if not g.pred[u]}=={w.START}
    assert GATES[key].items()<={(u[0],v[0]) for u,v in g.edges}
    assert not {0x30d6a,0x311e8,0x3127a,0x31464,0x31480,0x31490,w.work.ARM}&{u[0] for u in g}
    for pc in (0x313ca,0x31426,0x3142e,0xe8f8):
        u, = (u for u in g if u[0]==pc)
        assert w.END not in nx.descendants(nx.restricted_view(g,[u],[]),w.START)
    return g


def anchors(ins):
    op = partial(w.fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0xe5be,'in r0, 0x3f','push r0')
    row(0xe69a,'pop r0','out 0x3f, r0')
    row(0x31420,'ldd r24, y+1','sbrs r24, 7','rjmp .+44',
        'sts 0x168c, r1','sts 0x168b, r1','ldi r22, 0xd0','ldi r23, 0x07',
        'ldi r24, 0x00','ldi r25, 0x00','rjmp .-74')
    row(0x31452,'sei ','ldd r24, y+1','sbrs r24, 0','rjmp .+24')
    row(0x31472,'movw r24, r28','call 0x31354','cpse r24, r1','rjmp .+4','cli ','rjmp .-90')
    row(0x31358,'ldd r18, z+3','bst r18, 4','eor r24, r24','bld r24, 0',
        'ldi r25, 0x00','sbrc r18, 5','ldi r25, 0x02','or r25, r24','ldi r24, 0x00',
        'sbrc r18, 6','ldi r24, 0x04','or r24, r25','sbrc r18, 7','rjmp .+18')
    row(0x31386,'lds r30, 0x089a','lds r31, 0x089b','ld r25, z','ori r24, 0x08',
        'ldi r28, 0x01','and r25, r25','breq .+6','ldi r24, 0x00','pop r28','ret ',
        'call 0x30ca2','and r24, r24','breq .-14')
    row(0x30cb0,'in r17, 0x3f','cli ','lds r25, 0x0aa2','and r25, r25','breq .+20',
        'ldi r24, 0x00','out 0x3f, r17')
    row(0x30cd0,'lds r25, 0x0673','and r25, r24','cp r24, r25','brne .+2',
        'rjmp .+160','mov r29, r24','lds r28, 0x0672','com r28','and r28, r24','breq .+80')
    row(0x30cf2,'sbrc r28, 0','sbi 0x0b, 7','sbrc r28, 1','sbi 0x11, 2','sbrs r28, 2','rjmp .+10')
    row(0x30d08,'mov r24, r28','andi r24, 0x18','breq .+2','sbi 0x02, 2','call 0x8b54')
    row(0x30d26,*(f'sts 0x{0x66e+i:04x}, r{22+i}' for i in range(4)),'rjmp .-124','call 0x8b54')
    row(0x30d46,'breq .+38',*(f'lds r{12+i}, 0x{0x66e+i:04x}' for i in range(4)),
        'sub r22, r12','sbc r23, r13','sbc r24, r14','sbc r25, r15','cpi r22, 0x1b',
        'cpc r23, r1','cpc r24, r1','cpc r25, r1','brcs .+4','sts 0x0673, r18',
        'lds r25, 0x0673','and r25, r29','ldi r24, 0x01','cpse r25, r29','rjmp .-190')
    row(0x8b54,'in r18, 0x3f','cli ',*(f'lds r{22+i}, 0x{0x4a9+i:04x}' for i in range(4)),
        'out 0x3f, r18','ret ')
    row(0xe8f4,'brcs .+2','rjmp .-246','cli ','lds r24, 0x0084','lds r25, 0x0085',
        'subi r24, 0x60','sbci r25, 0xff','cp r24, r12','cpc r25, r13','brcc .+2',
        'movw r24, r12','sts 0x0089, r25','sts 0x0088, r24')


def windows(g,op):
    """I after the 0x30cbe restore is known, even though w.guaranteed drops it."""
    order = list(nx.topological_sort(g))
    outputs = {u[0] for u in g if op(u[0])[0]=='out' and op(u[0])[1].startswith('0x3f,')}
    active = any(u[0]==0x31452 for u in g)
    assert outputs==({0xe69c,0x8b68,0x30cbe} if active else {0xe69c})
    seen,on,upper = {},{},set()
    for u in order:
        prior = g.pred[u]
        states = {on[t] for t in prior} if prior else {False}
        assert len(states)==1
        enabled, = states
        if enabled and all(op(t[0])[0]!='sei' for t in prior):
            upper.add(u)
        pc = u[0]
        if pc in (0x8b54,0x30cb0):
            assert enabled==(pc==0x30cb0)
            seen[pc] = enabled
        name = op(pc)[0]
        if pc in (0x8b68,0x30cbe):
            load,reg = (0x8b54,18) if pc==0x8b68 else (0x30cb0,17)
            start, = (v for v in g if v[0]==load)
            assert u not in nx.descendants(nx.restricted_view(g,[start],[]),w.START)
            region = nx.ancestors(g,u)&nx.descendants(g,start)
            assert all(f'r{reg}' not in op(t[0])[1] and not (
                op(t[0])[0]=='movw' and op(t[0])[1].startswith(f'r{reg&~1},')) for t in region)
            enabled = seen[load]
        if pc==0xe69c or name=='cli':
            enabled = False
        if name=='sei':
            enabled = True
        on[u] = enabled
    # Ignore the very first boundary after restoring SREG even if available.
    lower = {u for u in upper if u[0]!=0x30cc0}
    assert w.guaranteed(g,order,op)<=lower
    return lower,upper


def measure(g,op,cost,key):
    lower,upper = windows(g,op)
    with patch.object(w,'guaranteed',return_value=lower):
        curve = w.curves(g,op,cost)
    nx.set_edge_attributes(g,{(u,z):int(z in upper) for u,z in g.edges},'admissions')
    slots = nx.dag_longest_path_length(g,weight='admissions')
    def node(pc):
        u, = (u for u in g if u[0]==pc)
        assert w.END not in nx.descendants(nx.restricted_view(g,[u],[]),w.START)
        return u
    def prefix(pc):
        u = node(pc)
        return w.ADMIT+nx.dag_longest_path_length(g.subgraph(nx.ancestors(g,u)|{u}))
    last = 0xec26 if key=='blocked' else 0x3147c
    assert node(last) in lower and not nx.descendants(g,node(last))&upper
    assert node(0xe8fa) in nx.descendants(g,node(last))
    assert node(0xe912) in nx.descendants(g,node(0xe8fa))
    return dict(**curve,slots=slots,head=prefix(0xe792)+2,probe=prefix(0xe8fa),
                write=prefix(0xe912)+2,last=prefix(last),
                millis=None if key=='blocked' else prefix(0x8b58))


def execute(img,index,mode,now,age):
    """Call the queued executor with a ready XYZ set and a sleeping or pending E0."""
    q = w.batch
    cpu = q.Piece(img)
    base = q.QUEUE+65*index
    first = mode=='wake'
    stamp = (now-age)&0xffffffff
    for a,b,n in ((q.COUNT,1,1),(q.READ,index,1),(q.WRITE,(index+1)%40,1),
                  (base+1,128 if mode=='blocked' else 0,1),(base+3,0x9e,1),
                  (0x672,7 if first else 15,1),(0x673,7,1),
                  (0x66e,stamp,4),(0x4a9,now,4),(0x89a,0x2a1,2),(0x2a1,0,1)):
        cpu.put(a,b,n)
    assert not cpu.get(q.FRONT,2) and not cpu.get(base+64) and not cpu.get(0xaa2)
    cpu.sreg = 0
    cpu.pushreturn(0xe8d0)
    cpu.part(0x313ca,0xe8f8,0x31480)
    success = mode=='retry' and age>=27
    assert (cpu.pc==0x31480)==success
    assert cpu.get(q.FRONT,2)==base*success and cpu.get(q.COUNT)==1 and cpu.get(q.READ)==index
    assert cpu.get(0x673)==(15 if success else 7) and cpu.get(0x672)==15
    assert cpu.get(0x66e,4)==(now if first else stamp)
    assert (0x30d0e in cpu.steps)==first and (0x30d38 in cpu.steps)==(mode=='retry')
    assert (0x30d6a in cpu.steps)==success
    assert (0x8b58 in cpu.steps)==(mode!='blocked')
    if not success:
        assert int.from_bytes(cpu.r[12:16],'little')==2000 and 0x31426 in cpu.steps
    return cpu.steps


def linked(root,archive,sources):
    if not __debug__:
        raise ValueError('Assertions required')
    files = w.job.sense.sources(sources)
    order = partial(w.job.mesh.ordered,files)
    order('MotorWake.h','settleTicks = 27;','return requested & physical & ~awake_;',
          'awake_ |= newly;','ready_ = awake_;')
    order('StepExecutor.cpp','if (motorWake.readyFor(requested))',
          'const uint8_t newly = motorWake.newChannels(requested);',
          'motorWake.afterAsserted(newly, HAL::timeInMilliseconds());',
          'motorWake.service(HAL::timeInMilliseconds());','if (!ensureMotorsReady(requested))',
          'if (move->isBlocked())','if (move->isWarmUp())','if (!enableSteppers(*move))',
          'queue.releaseFront();','return 2000;','initializeQueuedPath(*move);')
    with patch.object(w.fault,'check_graph',lambda *args:args):
        ins,irq,*_ = w.fault.prepare(archive,root)
    from pwm_sample_state import edge_cycles
    op = partial(w.fault.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    build = w.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = w.batch.a.tx.w.cold_boot.linked.Image(archive,w.batch.a.tx.w.image.BOARD)
    w.anchors(ins)
    w.batch.anchors(ins)
    w.wake(ins,img)
    anchors(ins)
    w.fault.reject_changes(anchors,ins,{0x30d60:'r22, 0x1a',0x31478:'r24, r2',
        0x30cbe:'0x3f, r16',0xe8fa:'r24, 0x0085'})
    assert w.batch.timer(code,ins,irq)['prefix']==1943
    h,_ = w.work.phase.irq_graph(code,17)
    paths = {}
    for key in GATES:
        g = restrict(h,key)
        paths[key] = measure(g,op,cost,key)
        edges = {(u[0],z[0]) for u,z in g.edges}
        for index in range(40):
            for now,age in ((0,0),(0,26),(0xffffffff,26),(26,27)):
                steps = execute(img,index,key,now,age)
                if key=='retry' and age==27:
                    assert 0x30d6a in steps
                else:
                    assert set(zip(steps,steps[1:]))<=edges
    assert [paths[k]['nodes'] for k in ('blocked','wake','retry')]==[360,460,459]
    return paths


def run(root,archive,sources):
    return dict(build=2995,paths=linked(root,archive,sources),cases=480,
                conditional=True,releaseProof=False,physicalAcceptance=False)


if __name__=='__main__':
    print('WAIT_RXWAKEPATH',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
