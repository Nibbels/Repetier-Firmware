"""X44. Bound the first V2 credit in units of physically emitted X steps."""
from pathlib import Path
import json
import sys
from unittest.mock import patch
from zipfile import ZipFile

import networkx as nx

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE))
from joint import wait_grant_pair as pair, wait_job as job

BOARD = 'RF2000-X44'
X,CLI = 0x2d65e,0x2d688
FRAME = 640
COSTS = (262,1567,87)


def anchors(files):
    ordered = job.mesh.ordered
    ordered(files,'GCodeInput.cpp','struct PendingAck', 'if(!pending)return true;',
            'if(!UsbSerial::tryWriteSpan(reply,uint8_t(end-reply)))return false;',
            'pending=false;return true;', 'static void stageAck(uint32_t line)',
            'if(!pendingAck.stage(line)){recovery.failTx();return;}',
            'if(admitted)commandQueue.publish();','stageAck(serialReceive.currentLineNumber);',
            'bool GCodeInput::dispatchDeferred()', 'return pendingAck.pending ||')
    ordered(files,'Commands.cpp','void Commands::commandLoop()',
            'if (!blocked && (hostScan || GCodeInput::dispatchDeferred()))','return;',
            'GCode* code = GCodeInput::peekCurrentCommand();','if (!blocked)',
            'Commands::executeGCode(code);', 'const bool queueAndZSettled = !PrintLine::hasLines()',
            'settled = advance.drain();')
    ordered(files,'UsbSerial.h','transmitBufferSize = 64;', 'transmitCapacity = transmitBufferSize - 1;')
    ordered(files,'UsbSerial.cpp','if (!(mask & _BV(UDRIE0)) && tail != publishedHead)',
            'UCSR0B = mask | _BV(UDRIE0);', 'bool UsbSerial::tryWriteSpan(',
            'tx_.head = head;', 'armTransmit(tx_.tail, head);',
            'inline void UsbSerial::transmitInterrupt()', 'if(tx_.head==tail)',
            'UCSR0B &= ~_BV(UDRIE0);','UDR0=tx_.bytes[tail];', 'tx_.tail=next;')
    ordered(files,'MoveQueue.h','PrintLine* active() { return active_; }',
            'PrintLine* activateFront()', 'active_ = &slot(readIndex_);',
            'void releaseFront() { active_ = nullptr; }','void retireFront()', 'active_ = nullptr;',
            'inline bool PrintLine::hasActiveQueuedMove() { return queue.active() != nullptr; }')
    ordered(files,'StepExecutor.cpp','move = queue.activateFront();','if (move->isBlocked())',
            'queue.releaseFront();','if (move->isWarmUp())','queue.releaseFront();',
            'queue.retireFront();','if (!enableSteppers(*move))','queue.releaseFront();',
            'initializeQueuedPath(*move);','return startQueuedEnergy(*move);',
            'return performMove<FOR_QUEUE>(move);','return initializeQueuedEnergy(move,0);',
            'updateAdvanceSteps(move,entry);','const fast8_t max_loops = 1;',
            'Printer::extrusionOutput.addSteps(dir);','Printer::startXStep(dir);')
    ordered(files,'ExtrusionOutput.h','bool drain()', 'setLeadSteps(0);',
            'const int16_t pending = pendingSteps_;', 'return pending == 0;')
    ordered(files,'HAL.cpp','if (!PrintLine::hasActiveQueuedMove())',
            'StepExecutor::stepSlowedZCompensation();','cmpWait = StepExecutor::needCmpWait();',
            'ISR(PWM_TIMER_VECTOR)', 'PWM_OCR += 64;')


def host(ack15,ack16):
    """Run the actual five-credit host, with ACK wire completion times supplied."""
    with patch.object(job.binary.solo_route.Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
        h = job.binary.Stream(None,None,None)
    h.idx,h.cy,h.host,h.fifo = 2,0,[],[]
    h.snapshot = lambda:None
    h.send()
    assert [n for n,_,_ in h.sent]==list(range(15,20))
    with patch.object(job.binary.Print,'write',lambda *args:None):
        for n,t in ((15,ack15),(16,ack16)):
            h.output,h.tx_end = b'ok %d\r\n'%n,t
            h.write(0xc6,10)
    assert h.sent[0][1]==10000
    assert all(end-begin==22*FRAME for n,begin,end in h.sent)
    assert all(h.sent[i][1]==h.sent[i-1][2] for i in range(1,5))
    assert h.sent[5][1]==max(h.sent[4][2],ack15+FRAME)
    assert h.sent[6][1]==max(h.sent[5][2],ack16+FRAME)
    return h.sent


def lower(ins,u,v):
    """A lower price, including the cheap side of merged branch edges."""
    p,q = u[0],v[0]
    width,op,_ = ins[p]
    if op in ('push','pop','ld','ldd','lds','st','std','sts','rjmp','sbi','cbi','adiw','sbiw','mul'):
        return 2
    if op in ('call','ret'):
        return 4
    if op in ('jmp','rcall','lpm'):
        return 3
    if op.startswith('br'):
        return 1+(q!=p+width)
    if op in ('cpse','sbrc','sbrs','sbic','sbis'):
        assert width==2 and q in (p+2,p+2+ins[p+2][0])
        return (q-p)//2
    return 1


def motion(g,start,ins,irq):
    def op(pc):
        return ins[pc][1],ins[pc][2].split(';')[0].strip().lower()
    assert len(g)==38254 and start[0]==0xe5ba
    end, = (u for u in g if not g[u])
    assert op(4*17)[0]=='jmp' and irq['target'](ins[4*17][2])==start[0]
    assert end[0]==0xe6a2 and op(end[0])[0]=='reti'
    assert [op(p) for p in (0xebe0,0xebe4,0xebe8,0xebea,0xec26)]==[
        ('lds','r24, 0x168b'),('lds','r25, 0x168c'),('or','r24, r25'),('breq','.+34'),('cli','')]
    assert irq['target'](ins[0xebea][2])==0xec0e
    for p,q in ((0xebe0,0xebe4),(0xebe4,0xebe8),(0xebe8,0xebea)):
        assert {u[0] for v in g if v[0]==q for u in g.pred[v]}=={p}
    # Without the taken branch for a null queue.active(), no context
    # reaches the relevant CLI. Do not equate this pointer with queue.count.
    view = nx.subgraph_view(g,filter_edge=lambda u,v:(u[0],v[0])!=(0xebea,0xec0e))
    assert any(u[0]==0xec26 for u in g)
    assert all(u[0]!=0xec26 for u in nx.descendants(view,start))
    blocked = irq['admission_blocked_states'](g,ins)
    rises = {u for u in g if u[0]==X}
    assert len(rises)==3 and op(X)==('sbi','0x11, 0')
    ledger = ['sbi']+['lds']*4+['add']+['adc']*3+['sts']*4+['cli']
    for rise in rises:
        assert not nx.descendants(g,rise)&rises
        u = rise
        for expected in ledger:
            assert u not in blocked and op(u[0])[0]==expected
            if expected=='cli':
                assert u[0]==CLI
                break
            v, = g[u]
            assert v[0]==u[0]+ins[u[0]][0]
            u = v
    for u,v in g.edges:
        g[u][v]['floor'] = lower(ins,u,v)
    head = nx.single_source_dijkstra_path_length(g,start,weight='floor')
    tail = nx.single_source_dijkstra_path_length(g.reverse(copy=False),end,weight='floor')
    first,last = min(head[u] for u in rises),min(tail[u] for u in rises)
    # Charge four for RETI and three for the next JMP, omit entry.
    gap = first+last+4+3
    span = sum(irq['cost'](o) for o in ledger[:-1])
    assert (first,last,gap,span)==(378,281,666,22)
    assert gap-span>FRAME
    return dict(pre=first,tail=last,gap=gap,openings=len(ledger),span=span)


def fillers(count,span,prices=COSTS):
    """All Timer0-only counts capable of consuming these consecutive openings."""
    for a in range(count+1):
        for b in range(count-a+1):
            o = count-a-b
            t = span+a*prices[0]+b*prices[1]+o*prices[2]
            # Allow the first A and an extra short residual. No rearm
            # from a movement booking is possible within the ledger.
            if a<=2+t//2300 and b<=3+t//4096 and o<=2+t//16384:
                yield a,b,o,t


def horizon(edges,gap,span=22):
    """X numbers start at one. Only the gap AFTER the sixth packet is free."""
    if (type(gap) is not int or type(span) is not int or span<0 or gap-span<=FRAME
            or type(edges) is not int or edges<1):
        raise ValueError('Expected positive X count and separated gates')
    rx = (5-1)*22
    # Assume LF15 not yet in UDR. At most 62 preceding software
    # bytes and one initial UDR can explain distinct ledger windows.
    last_window = rx+62+1+1
    anchor = last_window+1
    # The LF must have been written before this anchor if it is reached.
    previous = rx*FRAME-(anchor-1)*gap
    n20 = max(previous,3*FRAME)+22*FRAME
    n21 = n20+22*FRAME
    return dict(anchor=anchor,earlierRx=rx,n20Latest=n20,contiguousN21Latest=n21,
                minimumEdges=anchor+n21//gap+1,hostGapMax=(edges-anchor)*gap-n21-1)


def linked(root,archive):
    _,ref,_,irq,_ = pair.g.tx.inputs(root,archive)
    with patch.object(sys,'path',[str(HERE/'advance'),str(root/'tools/task0034'),
                                  str(root/'tools/task0032')]+sys.path):
        from advance import spacing
        a = list(spacing.gaps(*spacing.prefixes(ref.flash)))
        assert min(row[2] for row in a)==2470
        result,pcs = [],{4*v for v in irq['VECTORS']}
        def observe(g,entry,ins):
            result.append(motion(g,entry,ins,irq))
            return irq['timer1_exclusion'](g,entry,ins)
        def record(g,ins):
            pcs.update(u[0] for u in g)
            return irq['admission_blocked_states'](g,ins)
        with ZipFile(archive) as z, patch.dict(irq['inventory'].__globals__,
                timer1_exclusion=observe,admission_blocked_states=record):
            rows = irq['inventory'](z,BOARD,constant_pwm=True)
            original = json.loads(z.read('task0032/irq-cpu.json'))['boards'][BOARD]
            assert rows[17]['selfMask']==original['17']['selfMask']
            assert all(not rows[v]['interruptOpenSites'] for v in rows if v!=17)
            assert tuple(rows[v]['ownCpuBodyCycles']+10 for v in (21,22,23))==COSTS
    timing, = result
    assert {X,CLI,0xec26,0xebe0,0xd990,0xdeec,0x29f3c}.issubset(pcs)
    return ref,timing,pcs


def check(root,*paths):
    if not __debug__:
        raise ValueError('Active assertions required')
    root,*paths = (Path(p).resolve() for p in (root,*paths))
    anchors(job.sense.sources(root))
    pair.bind(paths)
    ref,timing,pcs = linked(root,paths[0])
    for i,path in enumerate(paths):
        image = pair.read(path,i,ref)
        assert image.addr('PrintLine::queue')+0xa28==0x168b
        instructions = pair.Instructions(image,ref)
        for pc in pcs:
            instructions[pc]
        assert instructions.used==pcs
    pair.bind(paths)
    assert not list(fillers(timing['openings'],timing['span']))
    assert list(fillers(timing['openings']-1,timing['span']))
    for stamps in ((62000,70000),(62000,130000),(150000,160000),(150000,200000)):
        host(*stamps)
    xs = job.moves()
    edges = xs[0]-xs[1]
    result = horizon(edges,timing['gap'],timing['span'])
    assert edges==1402 and result['minimumEdges']==199 and result['hostGapMax']==801753
    return dict(builds=list(pair.ORDER),irqAddresses=len(pcs),timing=timing,n15Edges=edges,credit=result,
                conditional=True,runHistory=False,physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv)!=6 or not __debug__:
        raise SystemExit('wait_job_e.py SOURCE 2995.zip 1431.zip 3000.zip 1436.zip')
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
