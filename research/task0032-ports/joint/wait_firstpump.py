"""X44. Conditional TX carry from the last ASCII command into ACK15."""
from concurrent.futures import ProcessPoolExecutor
from contextlib import redirect_stdout
from functools import lru_cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

import networkx as nx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import later_quiet as quiet, wait_clear as clear, wait_directrx as directrx

live,gap = clear.live,directrx.gap
tx = gap.tx
binary = live.job.binary
RESET,OK = b'N14 M110*22\n',b'ok\r\n'
HOLD = 240000


def host():
    """Exercise the real host gates without running an AVR or the mesh snapshot."""
    route = binary.solo_route
    with patch.object(route.Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
        h = binary.Stream(None,None,None)
    assert h.batches[0]==b'G28\n' and h.batches[1]==(
        b'M104 S210\nM105\nG1 Z0.2 F300\nG1 X9.4 F5880\nM400\nM114\n'+RESET)
    assert len(b''.join(h.batches[:2]))==68 and h.next_disp[:2]==[1,7]
    assert h.packets==gap.PACKETS
    h.snapshot = lambda:None
    h.started,h.skip,h.idx,h.tag,h.at_loop = True,False,2,2,1
    h.moment,h.old,h.output,h.mem,h.xyz = 0,0,b'',bytearray(2048),[]
    start = 1000000
    with patch.object(route.start.Trial,'boundary',return_value=False),redirect_stdout(sys.stderr):
        for commands,wire,fifo in ((6,0,0),(7,1,0),(7,0,1),(7,0,0)):
            h.cy = start
            h.commands,h.host,h.fifo = [0]*commands,[0]*wire,[0]*fifo
            h.boundary(h.at_loop)
            assert h.moment==(start if commands==7 and not wire+fifo else 0)
        h.cy += HOLD
        h.boundary(h.at_loop)
        assert not h.sent and h.idx==2
        h.cy += 1
        h.boundary(h.at_loop)
    begin = start+HOLD+1+10000
    assert h.sent==[(15+i,begin+i*22*640,begin+(i+1)*22*640) for i in range(5)]
    assert h.host==[(begin+(i+1)*640,b) for i,b in enumerate(b''.join(h.packets[:5]))]
    return dict(wait=HOLD,begin=begin-start,first=h.host[0][0]-start,last=h.sent[0][2]-start)


def anchors(root):
    ordered = live.job.mesh.ordered
    files = live.job.sense.sources(root)
    ordered(files,'Commands.cpp','void Commands::commandLoop()',
            'if (!blocked && (hostScan || GCodeInput::dispatchDeferred()))',
            'return;', 'Commands::executeGCode(code);', 'GCodeInput::popCurrentCommand();')
    ordered(files,'GCodeCommands.cpp','case 114: return reportPosition();')
    ordered(files,'GCodeSystem.cpp','void reportPosition()', 'Commands::printCurrentPosition();')
    ordered(files,'Commands.cpp','void Commands::printCurrentPosition()',
            'Com::printF(Com::tXColon, x, 2);', 'Com::printF(Com::tSpaceYColon, y, 2);',
            'Com::printF(Com::tSpaceZColon, z, 2);', 'Com::printFLN(Com::tSpaceEColon,')
    ordered(files,'GCodeInput.cpp','if (command.M == GCodeCommands::ResetLineNumber)',
            'checkedStream=ReplayMode::None;', 'serialReceive.lastLineNumber = serialReceive.currentLineNumber;',
            'Com::printFLN(Com::tOk);','return;', 'void GCodeInput::readFrame()',
            'commandQueue.empty() && idleTime > 1000','Com::printFLN(Com::tWait);',
            'bool GCodeInput::dispatchDeferred()',
            'return pendingAck.pending ||', 'void GCodeInput::readFromSerial()',
            'serviceTransportTx();', 'if(!pendingAck.pending &&','readFrame();','serviceTransportTx();')
    ordered(files,'UsbSerial.h','transmitBufferSize = 64;', 'transmitCapacity = transmitBufferSize - 1;')
    ordered(files,'UsbSerial.cpp','void UsbSerial::write(uint8_t byte)', 'tx_.head = next;',
            'armTransmit(tx_.tail, next);','void UsbSerial::transmitInterrupt()',
            'UDR0=tx_.bytes[tail];','tx_.tail=next;')


def graph(g,start,ins,irq):
    from pwm_sample_state import edge_cycles
    cost = partial(edge_cycles,ins,irq['cost'],irq['target'])
    blocked = irq['admission_blocked_states'](g,ins)
    gate = directrx.gate(g,start,ins,irq)
    clear.verify(g,start,ins,irq)
    choices = clear.idle.FRESH|{0xe610:0xe61e}|clear.SETTLED|quiet.QUIET
    view = nx.subgraph_view(g,filter_edge=lambda u,v:choices.get(u[0],v[0])==v[0])
    times = clear.path(g,start,None,choices,cost,8)
    h = view.subgraph(times)
    quiet.equality(h,ins,irq,blocked)
    last, = (u for u in times if not h[u])
    assert not g[last] and last[0]==0xe6a2 and ins[last[0]][1]=='reti'
    assert len(times)==562 and times[last]+5==693
    first, = (u for u in times if u[0]==0xe7a4)
    assert times[first]==202 and first not in blocked and gate['first']==first[0]
    assert last not in nx.descendants(nx.restricted_view(h,[first],[]),start)
    return dict(states=len(times),timer=times[last]+5,opening=times[first])


def linked(args):
    result = []
    def visit(g,start,ins,irq):
        result.append(graph(g,start,ins,irq))
        return clear.ORIGINAL(g,start,ins,irq)
    with patch.object(live.entry,'linked',visit):
        _,pcs = live.linked(*args)
    own, = result
    return own,pcs


def drain(timer,delay=557,old=63,horizon=HOLD):
    """Bound elapsed work if any older byte remains in the software ring."""
    if any(type(n) is not int or n<=0 for n in (timer,delay,old,horizon)) or old>63:
        raise ValueError('Expected positive clocks and 1 to 63 earlier bytes')
    t,b,o = (2+horizon//p for p in (3001,4096,16384))
    # While ready, a complete foreground-to-ISR excursion consumes at least
    # one TX, B or O, even if it starts with Timer1. Allow one cut excursion.
    windows = old+b+o+1
    work = t*timer+b*850+o*85+old*(gap.column.FRAME+gap.column.TX)+windows*delay
    return dict(timer=t,pwm=b,overflow=o,windows=windows,work=work,margin=horizon-work)


def direct(img,cycles):
    """Leave every output byte in the software ring between the two pumps."""
    c = gap.Visit(img)
    c.setup(15,0,22,count=0)
    for addr,n in ((gap.MODE,1),(gap.SERIAL,4),(gap.SERIAL+4,4),(gap.SERIAL+17,1),
                   (gap.FRAME+1,2),(tx.HEAD,1),(0x524,2)):
        c.put(addr,0,n)
    c.put(tx.B,0x98)
    c.mem[gap.RX+56:gap.RX+68] = RESET
    c.put(gap.RX_TAIL,56)
    c.execute(cycles)
    assert c.get(gap.RX_TAIL)==68 and c.get(gap.QUEUE+92)==0
    assert c.get(gap.SERIAL,4)==14 and c.get(gap.SERIAL+17)==c.get(gap.MODE)==0
    assert c.get(tx.B)==0xb8 and c.get(tx.HEAD)==4
    first = c.cy
    c.execute(cycles)
    assert c.get(gap.RX_TAIL)==90 and c.get(gap.QUEUE+92)==1
    assert c.get(gap.SERIAL,4)==15 and c.get(gap.SERIAL+17)==1 and c.get(gap.MODE)==2
    assert c.get(tx.B)==0xb8 and c.get(tx.HEAD)==11
    assert bytes(c.mem[tx.RING:tx.RING+11])==OK+gap.reply(15)
    writes = [(v,p,t) for a,v,p,t in c.events if a==tx.HEAD]
    assert [(v,p) for v,p,t in writes]==[(v,0x2a09e) for v in range(1,5)]+[(11,gap.HEAD)]
    return dict(reset=first,binary=c.cy-first,writes=[t for v,p,t in writes])


def fragment(img,cycles,i,j,slot=0,ring=0,tail=0,deadline='same',marker=0):
    c = gap.Visit(img)
    c.setup(15,i,j,count=0,slot=slot,ring=ring,tail=tail,deadline=deadline,marker=marker)
    c.put(gap.MODE,0)
    c.put(gap.SERIAL+17,0)
    if not i:
        c.put(gap.FRAME+1,0,2)
    c.put(tx.HEAD,(ring+4)&63)
    c.put(0x524,ring+4,2)
    c.put(0x4e3+4,ring+tail+int(deadline=='new'),2)
    for k,b in enumerate(OK):
        c.put(tx.RING+((ring+k)&63),b)
    c.execute(cycles)
    assert [(v,p) for a,v,p,t in c.events if a==gap.RX_TAIL]==[
        (69+k,gap.STORE) for k in range(i,j)]
    assert c.get(gap.RX_TAIL)==c.get(gap.RX_HEAD)==68+j
    assert bytes(c.mem[gap.FRAME+5:gap.FRAME+5+j])==gap.PACKETS[0][:j]
    assert c.get(gap.SERIAL,4)==14+(j==22) and c.get(gap.SERIAL+17)==(j==22)
    assert c.get(gap.MODE)==2*(j==22) and c.get(gap.QUEUE+92)==(j==22)
    assert not c.get(0x4f0) and not c.get(tx.FLAGS)
    writes = [(v,p,t) for a,v,p,t in c.events if a==tx.HEAD]
    if j==22:
        assert c.get(gap.FRAME)==0 and c.get(gap.QUEUE+91)==1-slot
        assert c.get(gap.QUEUE+45*slot+4,4)==15 and c.get(gap.QUEUE+45*slot+8,2)==1
        assert bytes(c.get(tx.RING+((ring+4+k)&63)) for k in range(7))==gap.reply(15)
        end = next(t for p,t,f in c.trace if p==gap.HEAD+4)
        assert writes==[((ring+11)&63,gap.HEAD,end)]
    else:
        assert not writes and c.get(gap.FRAME)==j and c.get(gap.FRAME+2)==1
        assert c.get(gap.FRAME+1)==(22 if j>=4 else 0)
        end = c.cy
    return [(p,t,f) for p,t,f in c.trace if t<end],end


def evaluate(root,inputs):
    _,img,ins,irq,edge = inputs
    @lru_cache(None)
    def cycles(p,q):
        return edge(ins,irq['cost'],irq['target'],(p,),(q,))
    gap.column.vectors(img,ins,irq,edge)
    costs = {}
    with patch.object(gap,'LINES',range(15,22)):
        both = direct(img,cycles)
        for j in range(1,23):
            for i in range(j):
                trace,end = fragment(img,cycles,i,j)
                pts,low = gap.project(img,trace,end,j==22)
                costs[i,j] = gap.required(pts,end+2*(j-i)+(j==22))+(low,)
                if (i,j) in ((0,1),(4,5),(0,22),(21,22)):
                    for deadline,delta in (('idle',12),('new',6),('same',0)):
                        alt,t = fragment(img,cycles,i,j,1,59,3,deadline,j-i)
                        assert t==end-delta+2*(j-i)+(j==22)
                        assert (gap.READ,332-delta,1) in alt
    minima = [gap.minimum({p:row[k] for p,row in costs.items()})
              for k in range(len(gap.PRICES)+1)]
    floor,path = minima.pop()
    assert (floor,path)==(4874,(22,)) and [v for v,_ in minima]==[7]*4
    assert both==dict(reset=5002,binary=5069,writes=[4433,4496,4567,4613,9888])
    return dict(direct=both,fragments=len(costs),splits=2**21,profiles=gap.PRICES,
                work=floor,required=minima)


def check(root,*paths,jobs=4):
    if not __debug__ or len(paths)!=4 or type(jobs) is not int or not 1<=jobs<=4:
        raise ValueError('Expected assertions, four images and one to four workers')
    root,*paths = (Path(p).resolve() for p in (root,*paths))
    anchors(root)
    route = host()
    rows = gap.pair.collect(root,*paths,jobs=jobs,evaluate=evaluate)
    assert len(rows)==4 and all(r==rows[0] for r in rows)
    per,pcs = rows[0]
    assert {gap.PUMP,gap.READ,gap.HEAD,gap.STORE,0x2a09e}<=set(pcs)
    with ProcessPoolExecutor(jobs) as pool:
        results = list(pool.map(linked,[(root,paths[0],i,p) for i,p in enumerate(paths)]))
    gap.pair.bind(paths)
    assert len(results)==4 and all(r==results[0] for r in results)
    timer,sites = results[0]
    bound = drain(timer['timer'])
    assert bound['margin']==8545 and drain(timer['timer'],618)['margin']>0
    assert drain(timer['timer'],619)['margin']<0
    return dict(builds=list(gap.pair.ORDER),graphAddresses=len(sites),replayAddresses=len(pcs),
                route=route,graph=timer,drain=bound,perImage=per,conditional=True,runHistory=False,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    print(json.dumps(check(*sys.argv[1:]),sort_keys=True))
