"""X44 #2995. Timer1 openings and returns during the second ASCII batch."""
from functools import partial
from itertools import accumulate,product
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_rxascii as batch

work,fault,job = batch.work,batch.fault,batch.slots.job
START,END = work.START,(0xe6a2,())
ADMIT,RETI,N = 8,5,7
CASES = ('resume','idle','retry','retire')
# Keep the entire 1943-node prefix except the E check, known empty
# active pointer and the second queue size check on the nonempty path.
BASE = batch.GATES|{0xe7ae:0xe7b0,0x30e80:0x30eac,0x30f26:0x30f4a,0x313e0:0x313e2}
READY = {0x310c4:0x310c8,0xec3c:0xec3e,0x30fc4:0x30fc8,0xe7e8:0xe7ea}
POSITIVE = {0x311a8:0x311ac,0x311be:0x311c2,0x311ce:0x311d2,0x311dc:0x311e0,
            0xeca2:0xeca4,0xecce:0xecd2,0x30ffc:0x31000,0x1fdfe:0x1fe00,0x28432:0x28436}
SMALL = {0xec8a:0xec8c,0xecc0:0xecc2}
ORIGIN = BASE|READY|POSITIVE|SMALL
STABLE = ORIGIN|{0x311d4:0x311e8}


def closure(target):
    """Fixed nominal origin. Allow publication, stall or one correction."""
    if type(target) is not int or not 1<=target<=320:
        raise ValueError('Outside the positive queue tolerance')
    seen,pending = set(),[(0,0)]
    while pending:
        t,a = pending.pop()
        assert 0<=a<=t<=target
        if (t,a) in seen:
            continue
        seen.add((t,a))
        pending.append((target,a))
        if a<t:
            pending.append((t,a+1))
    return seen


def profile(files):
    batch.profile(files)
    job.mesh.anchors(files)
    order = partial(job.mesh.ordered,files)
    order('Homing.cpp','zOffset.clearSenseOffset(','senseOffsetControl.revokeObservationLocked();',
          'zMotion.clearScanAndCorrection();','!zStepperEnabled() || !Printer::isZMinEndstopHit()',
          'zMotion.setMotorReference(homeSteps);','zMotion.setHomed(true);')
    order('MotorWake.h','awake_ |= newly;','ready_ = awake_;','ready_ &= ~channels;',
          'awake_ &= ~channels;','return (requested & ready_) == requested;',
          'ready_ = awake_ = 0;')
    order('Printer.h','static void disableZStepper()','zMotion.clearScanAndCorrection();',
          'setHomed(-1, -1, false);','motorWake.beforeDisable(4);')
    order('Printer.h','bool zStepperEnabled() { return motorWake.readyFor(4); }')
    order('PressureFeatures.cpp','bool senseContextLocked(','&& StepExecutor::queuedMotionMoving()',
          'const bool eligible = ready && senseContextLocked();','senseContextLocked(true, before.positiveSteps)')
    order('StepExecutor.cpp','bool StepExecutor::queuedMotionMoving()',
          'return PrintLine::queue.active() && directionOwner==DirectionOwner::Queued && queuedRate;')
    order('BedMesh.cpp','x=Printer::xyMotion.nominalStepsLocked(X_AXIS);',
          'y=Printer::xyMotion.nominalStepsLocked(Y_AXIS);','z=Printer::zMotion.nominalStepsLocked();',
          'BedCompensation::calculate(','result.zCorrectionSteps += offsetSteps;',
          'Printer::zMotion.requestCorrection(result.zCorrectionSteps);')
    order('ZMotion.cpp','const uint16_t waitSteps = uint16_t(stepsPerMm) >> 2;',
          'queueWaitSteps_ = waitSteps;','bool ZMotion::correctionDelaysQueue() const',
          'RMath::absolute(pending) <= queueWaitSteps_','int32_t ZMotion::stepCorrection()',
          'if (!pending)','if (correctionLimited(pending > 0))',
          'const int8_t direction = pending > 0 ? 1 : -1;','appliedCorrection_ += direction;')
    p = job.profile()
    assert p.x[0]==2285 and p.y[0]==4571 and p.depths[0][0]==p.reference==p.manual==0
    z = job.local.targets(p,(0,0),(0,0),(0,0),live=(0,0))
    assert z==(13,13) and (5*job.Z)>>2==320
    return closure(z[0])


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0x239a2,'lds r24, 0x0673','sbrs r24, 2','rjmp .+158','sbic 0x06, 6','rjmp .+154')
    row(0x23a0e,'ldi r25, 0x01','sts 0x0487, r25')
    row(0x30d14,'lds r18, 0x0672','mov r19, r18','com r19','and r28, r19','breq .-100',
        'or r18, r28','sts 0x0672, r18')
    row(0x30d3c,'lds r18, 0x0672','lds r19, 0x0673','cp r18, r19','breq .+38')
    row(0x30d6a,'sts 0x0673, r18')
    row(0x35f6a,'sts 0x0672, r1','sts 0x0673, r1')
    for p,mask in ((0x7bec,0xfe),(0x7cba,0xfd),(0x7dd2,0xfb),(0xa71c,0xe7)):
        for addr in (0x673,0x672):
            row(p,f'lds r24, 0x{addr:04x}',f'andi r24, 0x{mask:02x}',f'sts 0x{addr:04x}, r24')
            p += 10
    row(0xe70e,'cp r12, r1','cpc r13, r1','cpc r14, r1','cpc r15, r1','breq .+104')
    row(0xe7aa,'lds r0, 0x006e','sbrs r0, 1','rjmp .+10')
    row(0x30e76,'lds r24, 0x168b','lds r25, 0x168c','or r24, r25','breq .+42')
    row(0x30f0a,'movw r30, r24')
    row(0x30f24,'sbiw r30, 0x00','breq .+34')
    row(0x313dc,'lds r24, 0x168f','cpse r24, r1','rjmp .+16')
    row(0x31420,'ldd r24, y+1','sbrs r24, 7','rjmp .+44','sts 0x168c, r1','sts 0x168b, r1')
    row(0x28472,'sts 0x168c, r1','sts 0x168b, r1')
    row(0xebec,'lds r24, 0x168f','cpse r24, r1','rjmp .+244','call 0x30e76')
    row(0xecda,'ldi r19, 0xb8','mov r12, r19','ldi r19, 0x0b','mov r13, r19',
        'mov r14, r1','mov r15, r1','rjmp .-1254')
    row(0xe80c,'cp r12, r1','ldi r17, 0xff','cpc r13, r17','cpc r14, r1','cpc r15, r1','brcs .+10')
    row(0xe8e8,'ldi r20, 0xb8','cp r12, r20','ldi r20, 0x0b','cpc r13, r20',
        'cpc r14, r1','cpc r15, r1','brcs .+2')
    for pc in READY:
        row(pc-4,'lds r24, 0x0673',('sbrc' if pc<0x10000 else 'sbrs')+' r24, 2')
    row(0xec48,'lds r18, 0x0488')
    row(0xec88,'and r18, r18','breq .+56')
    row(0xec96,'lds r24, 0x0484','lds r25, 0x0485','movw r12, r14','movw r14, r16','sbrs r23, 7')
    row(0xecb4,'ldi r27, 0x00','ldi r26, 0x00','cp r24, r12','cpc r25, r13',
        'cpc r26, r14','cpc r27, r15','brlt .+2','rjmp .-216')
    for pc,reg in ((0x30fc8,4),(0x310c8,8)):
        row(pc,*(f'lds r{reg+j}, 0x{0x46a+j:04x}' for j in range(4)),
            *(f'lds r{24+j}, 0x{0x46e+j:04x}' for j in range(4)),
            f'sub r{reg}, r24',*(f'sbc r{reg+j}, r{24+j}' for j in range(1,4)))
    for pc,reg in ((0xecc4,20),(0x30ff2,4),(0x3119e,8),(0x311b4,8)):
        row(pc,'ldi r24, 0x01',f'cp r1, r{reg}',*(f'cpc r1, r{reg+j}' for j in range(1,4)),'brlt .+2')
    row(0x1fdfe,'cpse r24, r1','rjmp .+84')
    row(0x3105c,'movw r24, r6','movw r22, r4','call 0x283e6')
    row(0x31172,'movw r24, r10','movw r22, r8','call 0x283e6')
    row(0x28432,'sbrc r25, 7','neg r18')
    row(0x311c2,'lds r25, 0x0109','lsr r25','andi r25, 0x01','ldi r18, 0x01',
        'cp r1, r24','brlt .+2','ldi r18, 0x00','cp r25, r18','breq .+18',
        'lds r25, 0x010b','cpi r24, 0x01','breq .+2','rjmp .+196',
        'ori r25, 0x02','sts 0x010b, r25','rjmp .+0','sbi 0x11, 3')
    row(0x31272,'add r24, r20','adc r25, r21','adc r26, r22','adc r27, r23',
        *(f'sts 0x{0x46e+j:04x}, r{24+j}' for j in range(4)))
    row(0xe6a2,'reti ')


def wake(ins,img):
    op = partial(fault.dms.axes.op,ins)
    assert img.addr('motorWake')==0x66e
    assert batch.marker.writes(op,ins,0x673)=={0x7bf2,0x7cc0,0x7dd8,0xa722,0x30d6a,0x35f6e}
    assert batch.marker.writes(op,ins,0x672)=={0x7bfc,0x7cca,0x7de2,0xa72c,0x30d22,0x35f6a}
    assert all(not {0x672,0x673}&s for s in batch.marker.objects.expected().values())
    for p in (0x7bec,0x7cba,0x7dd2,0xa71c):
        for mask in range(32):
            cpu = batch.Piece(img)
            cpu.put(0x672,mask|4)
            cpu.put(0x673,mask|4)
            cpu.part(p,p+20)
            assert all(bool(cpu.get(addr)&4)==(p!=0x7dd2) for addr in (0x672,0x673))


def pieces(img,states):
    """Linked counterexamples include a first edge with DIR initially low."""
    n = 0
    for (t,a),direction,ready,limit in product(sorted(states),(0,2),(0,100000),(0,2)):
        cpu = batch.Piece(img)
        for addr,val in ((0x673,4),(0x488,1),(0x100,limit),(0x109,direction)):
            cpu.put(addr,val)
        cpu.put(0x484,320,2)
        for addr,val in ((0x46a,t),(0x46e,a),(0x45e,a),(0x47e,1234567),(0x208,ready)):
            cpu.put(addr,val,4)
        cpu.pushreturn(0xec1a)
        cpu.part(0x3109e,0xec1a)
        step = int(bool(t>a and ready and limit))
        assert cpu.get(0x46e,4)==cpu.get(0x45e,4)==a+step
        assert cpu.steps.count(0x311e8)==cpu.steps.count(0x31298)==step
        assert (0x311d6 in cpu.steps)==bool(step and not direction)
        cpu.part(0xec28,0xebec,0xecda)
        assert cpu.pc==0xebec
        cpu.pushreturn(0xe808)
        cpu.part(0x30f4e,0xe808)
        assert (0x1fe00 in cpu.steps)==(t>a+step)
        n += 1
    return n


def restrict(h,rules,key):
    """Split by retained wait and the outcome of the warmup service."""
    if key not in CASES:
        raise ValueError('Unknown Timer1 path')
    gates = rules.copy()
    through = None
    if key=='resume':
        gates.update({0xe716:0xe718,0xe7c4:0xe7c8})
    else:
        gates.update({0xe716:0xe780,0xe7c4:0xe7c6})
        if key=='idle':
            gates.update({0xebf0:0xebf4,0xe816:0xe822})
        elif key=='retry':
            through = 0x313ca
            gates.update({0xebf0:0xebf2,0x31462:0x31426,0xe8f4:0xe8f8})
        else:
            through = 0x31464
            gates.update({0xebf0:0xebf2,0xe8f4:0xe8f6,0xe816:0xe818})
    view = nx.subgraph_view(h,filter_edge=lambda u,v:gates.get(u[0],v[0])==v[0])
    g = view.subgraph(nx.descendants(view,START)|{START}).copy()
    if through is not None:
        pivot, = (u for u in g if u[0]==through)
        g = g.subgraph(nx.ancestors(g,pivot)|{pivot}|nx.descendants(g,pivot)).copy()
    assert {u for u in g if not g[u]}=={END}
    assert {u for u in g if not g.pred[u]}=={START}
    assert 0x311e8 in {u[0] for u in g}
    assert (0x31464 in {u[0] for u in g})==(key=='retire')
    return g


def guaranteed(g,order,op):
    """Count only guaranteed open boundaries, delaying every SEI."""
    after,openings = {},set()
    for u in order:
        prior = g.pred[u]
        on = bool(prior) and all(after[v] for v in prior)
        if on and all(op(v[0])[0]!='sei' for v in prior):
            openings.add(u)
        name,arg = op(u[0])
        assert name not in ('bclr','bset') and not (name=='sts' and arg.startswith('0x005f,'))
        if name=='sei':
            on = True
        if name=='cli' or (name=='out' and arg.startswith('0x3f,')):
            on = False
        after[u] = on
    return openings


def backward(g,order,openings,cost,n):
    """+j is selection j. -(k+1) is RETI after k counted selections."""
    if type(n) is not int or n<1:
        raise ValueError('Positive number of selections required')
    prices = {}
    for u in reversed(order):
        if not g[u]:
            prices[u] = {-1:RETI}
            continue
        row = {}
        for v in g[u]:
            t = cost(u,v)
            if v in openings:
                row[1] = max(row.get(1,0),t)
            for k,rest in prices[v].items():
                j = k+(1 if k>0 else -1)*int(v in openings)
                if abs(j)<=n:
                    row[j] = max(row.get(j,0),t+rest)
        prices[u] = row
    return prices


def curves(g,op,cost):
    order = list(nx.topological_sort(g))
    openings = guaranteed(g,order,op)
    prices = backward(g,order,openings,cost,N)
    minimum = nx.shortest_path_length(g,START,END,weight=lambda u,v,d:int(v in openings))
    assert minimum>=N and set(prices[START])==set(range(1,N+1))
    # A fresh entry includes admission plus vector JMP. This also covers
    # a cut during admission when taking a maximum over old episodes.
    fresh = [prices[START][j]+ADMIT for j in range(1,N+1)]
    old = [max(fresh[j-1],max(row.get(j,0) for row in prices.values())) for j in range(1,N+1)]
    ret = [max(row.get(-j,0) for row in prices.values()) for j in range(1,N+1)]
    nx.set_edge_attributes(g,{(u,v):cost(u,v) for u,v in g.edges},'weight')
    full = nx.dag_longest_path_length(g)+ADMIT+RETI
    return dict(nodes=len(g),minimum=minimum,full=full,
                old=list(accumulate(old,max)),ret=list(accumulate(ret,max)),
                fresh=list(accumulate(fresh,max)))


def bound(h,ins,irq,rules):
    from pwm_sample_state import edge_cycles
    op = partial(fault.dms.axes.op,ins)
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    table = {k:curves(restrict(h,rules,k),op,cost) for k in CASES}
    assert [row['minimum'] for row in table.values()]==[10,10,10,17]
    return table


def run(root,archive,sources):
    if not __debug__:
        raise ValueError('Assertions required')
    states = profile(job.sense.sources(sources))
    assert len(states)==15
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,*_ = fault.prepare(archive,root)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = batch.a.tx.w.cold_boot.linked.Image(archive,batch.a.tx.w.image.BOARD)
    batch.anchors(ins)
    anchors(ins)
    wake(ins,img)
    fault.reject_changes(anchors,ins,{0x7bf0:'r24, 0xfb',0x239a6:'r24, 1',0x30d20:'r18, r25',
        0xe7ae:'r0, 0',0x31422:'r24, 6',0x31426:'0x168c, r2',
        0x30f24:'r30, 0x01',0x310c4:'r24, 1',0x310e8:'r8, r23',0x311c2:'r25, 0x010b',
        0x311e0:'r25, 0x01',0x31272:'r24, r21',0xec96:'r24, 0x0485',0xe8e8:'r20, 0xb9'})
    assert batch.timer(code,ins,irq)['prefix']==1943
    assert irq['cost']('reti')==RETI
    h,_ = work.phase.irq_graph(code,17)
    assert STABLE.items()<={(u[0],v[0]) for u,v in h.edges}
    wide,origin,stable = [bound(h,ins,irq,rules) for rules in (BASE,ORIGIN,STABLE)]
    for k in CASES:
        for field in ('old','ret','fresh'):
            assert all(a<=b<=c for a,b,c in zip(stable[k][field],origin[k][field],wide[k][field],strict=True))
    assert [row['full'] for row in origin.values()]==[1153,1232,938,1356]
    assert [row['ret'][0] for row in origin.values()]==[497,601,294,552]
    assert [row['old'][0] for row in origin.values()]==[433,393,393,393]
    return dict(archive=fault.m.ARCHIVE,admission=ADMIT,reti=RETI,prefix=1943,
                correctionStates=len(states),pieces=pieces(img,states),wide=wide,origin=origin,
                stable=stable,conditional=True,rxDeadlineProof=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXWARM',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
