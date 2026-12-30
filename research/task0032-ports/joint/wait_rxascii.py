"""X44 #2995. Motion owners during the 64-byte ASCII batch after homing."""
from functools import partial
from itertools import accumulate
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeascii as a, wait_activeascii_host as host
from joint import wait_activeamort as work, wait_activehome as home, wait_occupancy as slots

fault,marker,reach = home.fault,home.marker,home.reach
STEP,TAIL,LATE,WARM = 640,1279,47523,100000
QUEUE,FRONT,READ,WRITE,COUNT = 0xc63,0x168b,0x168d,0x168e,0x168f
RELAX,WAIT = 0xa39,0x4ff
GATES = work.REGULAR | {0xebea:0xec0e,0x313d8:0x313dc,0x31416:0x31418,
                        0x3141a:0x3141c,0x3141c:0x31420,0x31456:0x3145a,0xed04:0xecda}


def remaining(ticks,top,pending):
    """ticks includes the last count. Return zero only after a funded period."""
    if (type(ticks) is not int or not 1<=ticks<=WARM+1 or type(top) is not int or
            not 0<=top<=65535 or type(pending) is not bool):
        raise ValueError('Bad Timer1 transaction')
    return ticks if pending else max(0,ticks-(top+1))


def retirements(span):
    """First retirement may be immediate, later ones require distinct waits."""
    if type(span) is not int or span<0:
        raise ValueError('Nonnegative time after first possible G1')
    debt = remaining(WARM+1,65535,False)
    n = 1+span//debt
    if n>slots.WARM:
        raise ValueError('Nominal motion no longer excluded')
    return n


def window(ends,tail=TAIL):
    if (len(ends)!=64 or any(type(t) is not int for t in ends) or
            any(b-a!=STEP for a,b in zip(ends,ends[1:])) or type(tail) is not int or tail<0):
        raise ValueError('Expected the uninterrupted second batch')
    first = ends[27]
    left = remaining(WARM+1,65535,False)
    span = ends[-1]+tail-first
    if left<=span:
        raise ValueError('First wait no longer excludes another retirement')
    return dict(fromZ=span,debt=left,margin=left-span,maxTail=tail+left-span-1)


def profile(files):
    slots.anchors(files)
    order = slots.job.mesh.ordered
    order(files,'Homing.cpp','bool moveHomeAxis(',
          'return Printer::queueRelativeMMCoordinates(delta[X_AXIS], delta[Y_AXIS], delta[Z_AXIS], 0, speed, true, mode);')
    order(files,'Printer.cpp','bool Printer::queueRelativeMMCoordinates(',
          'prepareQueueMove(draft,mode,!waitEnd,','if (waitEnd && !Commands::waitForMotion(')
    order(files,'MoveQueue.h','warmupDelayTicks = 100000L;','void retireFront()',
          'queue.clear();','HAL::discardMotionWaitLocked();')
    order(files,'StepExecutor.cpp','if (move->isWarmUp())',
          'if (queue.count() <= move->getWaitForXLinesFilled())','queue.releaseFront();',
          'return 2000;', 'queue.retireFront();','return MoveQueue::warmupDelayTicks;')
    order(files,'HAL.cpp','if (!serviceContinuation && delay < 3000U)',
          'CompareDeadline::remaining(delay, actual,','uint32_t remaining = stepperWait;',
          'if (remaining) {','StepExecutor::serviceCorrectionBetweenSlots();',
          'delay = remaining - 1U;','setMotionTimer(delay, remaining != 0);')
    order(files,'CompareDeadline.h','if (pending)','return nominalTop + 1UL;',
          'return nominalTop > programmedTop ? nominalTop - programmedTop : 0;')
    order(files,'ExtrusionOutput.h','if (relaxTicks_)','--relaxTicks_;','else if (leadSteps_)',
          'setLeadSteps(0);','volatile uint8_t relaxTicks_ = 0;')
    order(files,'GCodeThermal.cpp','void setHotendTemperature(', 'if ((waitRequested || heaterOff)',
          'Extruder::setTemperatureForExtruder(target, selected);','void reportTemperature(')
    assert slots.job.moves()[0]==1432 and slots.job.Z==256
    host.methods()
    h,last = host.before_reset()
    first = h.states[-1]['at']
    batch = h.batches[1]
    assert h.batches[0]==b'G28\n' and first-h.states[-2]['at']>240000
    ends = [10000+i*STEP for i in range(len(batch))]
    assert last-first==ends[-1]==50320
    lf = [n-1 for n in accumulate(map(len,batch.splitlines(keepends=True)))]
    assert lf==[9,14,27,41,46,51,63] and batch[15:28]==b'G1 Z0.2 F300\n'
    assert [a.EXPECTED[i][2] for i in range(8)]==[28,104,105,1,1,400,114,110]
    late = ends[-1]+LATE-ends[27]
    assert host.FIRST_GAP>LATE and retirements(late)==3
    return batch,dict(lf=lf,cycles=[ends[i] for i in lf],**window(ends),
                      late=late,lateRetireMax=retirements(late))


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(pc,*items):
        for item in items:
            assert op(pc)==tuple(item.split(' ',1)),(hex(pc),op(pc),item)
            pc += ins[pc][0]
    row(0x13bf0,'ldi r20, 0x00','mov r22, r3','movw r24, r28','adiw r24, 0x01','call 0x22586')
    row(0x3460e,'ldi r20, 0x01','ldi r22, 0x00','movw r24, r28','adiw r24, 0x01','call 0x22586')
    row(0x2261a,'adiw r28, 0x1f','std y+63, r20','sbiw r28, 0x1f')
    row(0x22664,'lds r24, 0x168f','lds r16, 0x168e','cpse r24, r1','rjmp .+1448',
        'lds r24, 0x0a39','cpse r24, r1','rjmp .+1440','adiw r28, 0x1f','ldd r19, y+63',
        'sbiw r28, 0x1f','and r19, r19','brne .+2','rjmp .+1428','ldi r24, 0x04')
    row(0x22692,'ldi r20, 0x01','adiw r28, 0x18','std y+63, r20')
    row(0x22e9c,'adiw r28, 0x18','ldd r22, y+63','sbiw r28, 0x18','and r22, r22',
        'breq .+56','ldi r17, 0x04')
    row(0x22eca,'st x, r1','std z+1, r15','st z, r16','std z+3, r1','std z+2, r17',
        'ldi r24, 0x01','call 0x17056')
    row(0x23108,'adiw r28, 0x1f','ldd r21, y+63','sbiw r28, 0x1f','and r21, r21',
        'breq .+6','ldi r24, 0x46','sts 0x0a39, r24')
    row(0xebf8,'lds r24, 0x0a39','and r24, r24','brne .+2','rjmp .+248',
        'lds r24, 0x0a39','subi r24, 0x01','sts 0x0a39, r24')
    row(0xecfa,'lds r24, 0x0a37','lds r25, 0x0a38','or r24, r25','breq .-44')
    row(0x31412,'ld r24, z','cpi r24, 0x04','breq .+32','cpi r24, 0x05',
        'breq .+40','cpse r24, r1','rjmp .+44')
    row(0x31454,'ldd r24, y+1','sbrs r24, 0','rjmp .+24','lds r24, 0x168f',
        'ldd r25, y+2','cp r25, r24','brcc .-62','call 0x28454')
    row(0x31468,*(f'ldi r{22+k}, 0x{v:02x}' for k,v in enumerate(WARM.to_bytes(4,'little'))))
    row(0xe6fe,*(f'lds r{12+i}, 0x{WAIT+i:04x}' for i in range(4)))
    row(0xe7bc,'cp r12, r1','cpc r13, r1','cpc r14, r1','cpc r15, r1','brne .+2')
    row(0xe7f8,'ldi r18, 0x01','sub r12, r18','sbc r13, r1','sbc r14, r1',
        'sbc r15, r1','cli ','call 0x30f4e')
    row(0xe850,'sts 0x0089, r25','sts 0x0088, r24','sbis 0x16, 1','rjmp .+6',
        'ldi r18, 0x01','sts 0x020c, r18','sbis 0x16, 1','rjmp .+1194',
        'ldi r18, 0xff','sub r12, r18','sbc r13, r18','sbc r14, r18','sbc r15, r18','rjmp .+188')
    row(0xed10,'ldi r27, 0x00','ldi r26, 0x00','cp r24, r12','cpc r25, r13',
        'cpc r26, r14','cpc r27, r15','brcc .+10','sub r12, r24','sbc r13, r25',
        'sbc r14, r26','sbc r15, r27','rjmp .-1018','mov r12, r1','mov r13, r1',
        'movw r14, r12','rjmp .-1026')
    row(0xe92e,*(f'sts 0x{WAIT+i:04x}, r{12+i}' for i in range(4)))
    row(0xb346,'ldi r23, 0x00','ldi r22, 0x00','ldi r24, 0x01','ldi r25, 0x00','call 0x9f90')
    row(0x9fe6,'lds r24, 0x168f','cpse r24, r1','rjmp .+156')


def dispatch(code,img,ins,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    home.anchors(ins)
    home.command(code,ins,graph)
    home.profile(graph)
    assert a.cut(g,c)==46 and a.HEAD not in reach(graph,0x341e8,set())
    skip = {home.direct.MACHINE,home.direct.ACTION,home.direct.SCAN}
    calls = r[0x22586]|r[0x17056]
    assert calls=={0x13bf8,0x3187a,0x34616,0xb930,0x22ed6,0x23292}
    def entries(pc):
        return calls&reach(graph,pc,skip)
    assert entries(0x2382c)=={0x13bf8,0x22ed6,0x23292}
    assert entries(a.HEAD)==entries(0x2382c)|{0x34616}
    assert not calls&reach(graph,a.HEAD,skip|{0x342f4,0x34616})
    assert not any(entries(p) for p in home.direct.ENTRY.values())
    assert {m:home.direct.dispatch(op,g,m) for m in home.direct.ENTRY}==home.direct.ENTRY
    # Successful host motion must traverse the warmup test prior to
    # either publishing a real slot or attempting to repeat a slot.
    for p in (0x22664,0x22e9c,0x23108):
        assert not {0x23292,0x234d6}&marker.local(g|{p:set()},[0x22586],{0x229d8:0x229da})
    assert img.addr('PrintLine::queue')==QUEUE and img.addr('Printer::extrusionOutput')+4==RELAX
    assert img.addr('stepperWait')==WAIT and not img.initial[RELAX]
    assert marker.writes(op,ins,RELAX)=={0xec08,0x23114}
    assert marker.writes(op,ins,COUNT)=={0x17076,0x27406,0x28480,0x3b380}
    for i in range(4):
        assert marker.writes(op,ins,WAIT+i)=={p+4*i for p in (0xe646,0xe76a,0xe92e,0x2741c)}
    assert not any(set(range(WAIT,WAIT+4))&s for s in marker.objects.expected().values())
    home.chain(r,0x13bf0,0x13bf2,0x13bf4,0x13bf6,0x13bf8)
    home.chain(r,0x3460e,0x34610,0x34612,0x34614,0x34616)
    assert c[0xb34e]==0x9f90 and g[0x9fea]=={0x9fec,0x9fee}
    return sorted(map(hex,calls))


def timer(code,ins,irq):
    work.active.anchors(ins,irq)
    h,_ = work.phase.irq_graph(code,17)
    assert len(h)==22101 and GATES.items()<={(u[0],v[0]) for u,v in h.edges}
    def cut(rules):
        view = nx.subgraph_view(h,filter_edge=lambda u,v:rules.get(u[0],v[0])==v[0])
        return view.subgraph(nx.descendants(view,work.START)|{work.START}).copy()
    def pcs(g):
        return {u[0] for u in g}
    allpaths = cut(GATES)
    service = cut(GATES|{0xe7c4:0xe7c8})
    assert (len(allpaths),len(service))==(1943,1083)
    present = pcs(allpaths)
    assert {0x31464,0x28480,0x3142e,0xec00,0x3127a,0xe802}<=present
    assert {0x3127a,0xe802}<=pcs(service) and 0x313ca not in pcs(service)
    assert not {work.ARM,0xe646,0xe76a,0x31472,0x287e2,0x2d968,0x294b2}&present
    for g in (allpaths,service):
        assert {u for u in g if not g[u]}=={(0xe6a2,())}
    assert work.phase.count(allpaths,{0x28480})==1
    assert 0x31472 in pcs(cut(GATES|{0x31456:0x31458}))
    assert work.ARM in pcs(cut(GATES|{0xed04:0xed06}))
    # The unique return to the comparison is long. Keep the actual
    # sticky-bit choices and every correction deadline after that branch.
    start, = (u for u in allpaths if u[0]==0x31468)
    seq = [start[0]]
    while len(allpaths[start])==1:
        start, = allpaths[start]
        seq.append(start[0])
    assert seq==[*range(0x31468,0x31472,2),0x313ee,0x313f0,0x313f2,0xe8d0,
                 *range(0xe8e4,0xe8f6,2)]
    assert WARM>=3000 and 0xe8f6 in {u[0] for u in allpaths[start]}
    assert {v[0] for u in allpaths if u[0]==0xe8f6 for v in allpaths[u]}=={0xe802}
    return dict(graph=len(h),prefix=len(allpaths),continuation=len(service))


class Piece(a.gap.boot.boot_cpu()):
    """Execute slices of the linked ISR and warmup publisher without IRQs."""
    def boundary(self,pc):
        if pc in self.ends:
            raise a.gap.boot.Done
        self.steps.append(pc)

    def part(self,start,*end):
        self.steps,self.ends = [],end
        try:
            self.run(start)
        except a.gap.boot.Done:
            assert self.pc in end
        else:
            raise AssertionError('No slice end')

    def word(self,reg,n,width):
        self.r[reg:reg+width] = n.to_bytes(width,'little')


def publish(img):
    frame = 0x2000
    count = 0
    for k in range(40):
        for opt,relax,used in ((0,0,0),(1,70,0),(1,0,1),(1,0,0)):
            cpu = Piece(img)
            cpu.put(WRITE,k)
            cpu.put(READ,k)
            cpu.put(COUNT,used)
            cpu.put(RELAX,relax)
            cpu.word(28,frame,2)
            cpu.r[20] = opt
            cpu.part(0x2261a,0x22620)
            cpu.part(0x22664,0x2269a)
            due = bool(opt and not relax and not used)
            assert cpu.get(frame+87)==int(due)
            assert cpu.r[16]==(k+4*due)%40
            cpu.part(0x22e9c,0x22ede)
            assert cpu.get(COUNT)==used+4*due and cpu.get(WRITE)==(k+4*due)%40
            assert cpu.steps.count(0x22ed6)==4*due
            cpu.part(0x23108,0x23118)
            assert cpu.get(RELAX)==(70 if opt else relax)
            count += 1
        for i in range(4):
            addr = QUEUE+65*((k+i)%40)
            assert cpu.get(addr,4)==int.from_bytes(bytes([7,1,3-i,0]),'little')
            assert cpu.get(addr+64)==0
        # The first warmup can be served between two publication calls.
        # With one to three visible slots it is released, never retired.
        for n in range(1,5):
            cpu.put(COUNT,n)
            cpu.put(WRITE,(k+n)%40)
            cpu.pushreturn(0xe8d0)
            cpu.part(0x313ca,0xe802,0xe8f8)
            retire = n==4
            assert cpu.get(FRONT,2)==0 and cpu.get(COUNT)==n-retire
            assert cpu.get(READ)==(k+retire)%40 and (0x31464 in cpu.steps)==retire
            assert int.from_bytes(cpu.r[12:16],'little')==(WARM if retire else 2000)
            assert cpu.pc==(0xe802 if retire else 0xe8f8)
            count += 1
        # The remaining distinct waits are checked with the original
        # published bytes and no rewritten queue owner.
        for n in (3,2,1):
            cpu.pushreturn(0xe8d0)
            cpu.part(0x313ca,0xe802,0xe8f8)
            assert cpu.get(FRONT,2)==0 and cpu.get(COUNT)==n-1
            assert cpu.get(READ)==(k+5-n)%40 and 0x31464 in cpu.steps
            assert cpu.pc==0xe802 and int.from_bytes(cpu.r[12:16],'little')==WARM
            count += 1
    return count


def commits(img):
    cpu = Piece(img)
    probes = 0
    # Skip the choice and clamp of TOP by supplying the final 16-bit value.
    for ticks in (1,2,3000,32769,34465,65535,65536,65537,WARM+1):
        for top in (0,1,127,3000,32768,34464,65534,65535):
            for pending in (False,True):
                cpu.word(12,ticks,4)
                cpu.part(0xe7f8,0xe802)
                cpu.word(24,top,2)
                cpu.put(0x36,2*pending)
                cpu.part(0xe850,0xe93e)
                assert cpu.get(0x88,2)==top and cpu.get(WAIT,4)==remaining(ticks,top,pending)
                probes += 1
    return probes


def idle(graph,img,ins):
    skip = {home.direct.MACHINE,home.direct.ACTION,home.direct.SCAN,0x342f4}
    fg = set().union(*(reach(graph,p,skip) for p in (a.HEAD,*home.direct.ENTRY.values())))
    op = partial(fault.dms.axes.op,ins)
    assert 0xa998 not in fg and work.ARM in fg
    assert marker.writes(op,fg,0x6e)=={0x1ec6e,work.ARM,0x36e82}
    assert [op(p) for p in (0x1ec6c,0x1ec6e,0x36e82)]==[
        ('andi','r18, 0xfd'),('sts','0x006e, r18'),('sts','0x006e, r1')]
    assert [marker.writes(op,fg,j) for j in range(0xa35,0xa39)]==[
        {0x2eea0},{0x2ee9c},{0x2ee8c},{0x2ee88}]
    assert not any(work.ARM in reach(graph,p,skip|{0x2eeb0})
                   for p in (a.HEAD,*home.direct.ENTRY.values()))
    cpu = Piece(img)
    cpu.put(0x6e,5)
    cpu.put(0xa35,0,4)
    cpu.put(0xa43,1)
    cpu.part(0x2eeb0,0x2eeee)
    assert work.ARM not in cpu.steps and cpu.get(0x6e)==5 and not cpu.get(0xa35,4)
    assert not cpu.get(0xa43) and cpu.r[24]==1


def observed(traces,batch):
    cases = []
    for ms,(pin,_) in host.actual.PINS.items():
        d = host.actual.load(traces/f'pause-{ms}.json',pin)
        snapshot = d['states'][2]
        s = snapshot['at']
        assert snapshot['commands']==1 and snapshot['cmp']==1 and snapshot['z']==[2,0,0,13,2]
        assert not any(snapshot[p] for p in ('lines','queued','e','loss','terminal'))
        wire = [[s+10000+STEP*i,b] for i,b in enumerate(batch)]
        assert d['received'][4:68]==wire
        stop = wire[-1][0]+TAIL
        assert d['commands'][0]<s<d['commands'][1]<=stop<d['commands'][2]
        lag = [t-u for (u,t,v),row in zip(d['reads'][4:68],wire,strict=True) if [u,v]==row]
        assert len(lag)==64 and min(lag)>0
        z = [row[:5] for row in d['pulses'] if wire[0][0]<=row[0]<=stop]
        assert z==[[114674274,2,True,True,0x311ea],[114674358,2,True,False,0x3129a]]
        assert all(t>stop for t,*_ in d['extruder']+d['grants']+d['x4'])
        cases.append((s,wire[-1][0],d['commands'][1],d['grants'][0][0],max(lag)))
    assert cases==[(114628895,114679215,114659172,116062649,948)]*4
    return dict(runs=len(cases),events=cases[0],zRise=114674274)


def run(root,archive,sources,traces):
    if not __debug__:
        raise ValueError('Enable assertions')
    files = slots.job.sense.sources(sources)
    batch,timing = profile(files)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = a.tx.w.cold_boot.linked.Image(archive,a.tx.w.image.BOARD)
    with patch.object(fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = fault.prepare(archive,root)
    graph = None,g,r,c
    for line in batch.splitlines(keepends=True):
        for i in range(len(line)-1):
            a.Prefix(img).check(line,i)
    anchors(ins)
    fault.reject_changes(anchors,ins,{0x13bf0:'r20, 0x01',0x3460e:'r20, 0x00',
        0x22670:'r24, 0x0a38',0x22ea6:'r17, 0x03',0x31456:'r24, 1',0x31468:'r22, 0xa1',
        0xe7f8:'r18, 0x02',0xe862:'0x16, 0',0xed1e:'r12, r25',0x9fe6:'r24, 0x168e'})
    assert fault.dms.axes.op(ins,0x311e8)==('sbi','0x11, 3')
    assert fault.dms.axes.op(ins,0x31298)==('cbi','0x11, 3')
    calls = dispatch(code,img,ins,graph)
    idle(graph,img,ins)
    return dict(archive=fault.m.ARCHIVE,timing=timing,calls=calls,timer=timer(code,ins,irq),
                cases=publish(img),commits=commits(img),observed=observed(traces,batch),
                conditional=True,nominalSlots=0,warmRetireMax=1,physicalAcceptance=False,
                rxDeadlineProof=False,releaseProof=False)


if __name__=='__main__':
    print('WAIT_RXASCII',json.dumps(run(*(Path(s).resolve() for s in sys.argv[1:])),sort_keys=True))
