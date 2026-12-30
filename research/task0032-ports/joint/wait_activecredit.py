"""X44 #2995. From a staged V2 ACK to the reference Stream host.

Ordering only. Use intact firmware text and numeric output, no injected bytes.
No service deadline or inference about a physical host.
"""
import ast
from collections import Counter
from functools import cache, partial
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activeparse as parse, wait_activestamp as stamp, wait_notices as notices

d = parse.d
gap,tx,binary = d.gap,d.tx,d.direct.job.binary
SPAN,SINGLE,UDR = 0x29fd2,0x2a05a,0xc6
BATCH,ONE = 0x2a02a,0x2a09e
ACK = notices.flow.ACK


def closure(tokens):
    """Longest suffix matching a proper prefix of 'ok ' across fragments."""
    inputs = set(tokens)|{bytes([i]) for i in range(256) if i!=ord('k')}
    seen,todo = {b''},[b'']
    while todo:
        prefix = todo.pop()
        for token in inputs:
            part = prefix+token
            if b'ok ' in part:
                raise ValueError('Numbered prefix from auxiliary text')
            end = next(s for s in (b'ok',b'o',b'') if part.endswith(s))
            if end not in seen:
                seen.add(end)
                todo.append(end)
    return seen


def text(files):
    # Literal inventory of the pinned sketch. Include both arms of
    # conditionals, NUL-separated tables and non-output literals too.
    rx = re.compile(r'''//[^\n]*|/\*.*?\*/|"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*' ''',re.S|re.X)
    tokens,excluded,ks = [],Counter(),Counter()
    total = 0
    for name,body in files.items():
        for match in rx.finditer(body):
            item = match[0]
            if item.startswith("'"):
                if ast.literal_eval(item)=='k':
                    ks[name] += 1
            if not item.startswith('"'):
                continue
            total += 1
            for value in ast.literal_eval(item).split('\0'):
                if value.endswith('ok') or 'ok ' in value:
                    excluded[name,value] += 1
                else:
                    tokens.append(value.encode())
    assert total==1875 and ks=={'GCodeInput.cpp':2,'ResendPolicy.h':1}
    assert excluded=={('Communication.cpp','ok'):1,('GCodeInput.cpp','ok'):1,
           ('GCodeInput.cpp','\r\nok'):2,('GCodeInput.cpp','Error: THERMAL EMERGENCY\r\nok '):1}
    assert not any(t.startswith(b'k') for t in tokens)
    assert closure(tokens+[b'ok\r\n'])=={b'',b'o'}
    ordered = d.direct.job.mesh.ordered
    ordered(files,'GCodeInput.cpp',"reply[0]='o'; reply[1]='k'; reply[2]=' ';",
            'Com::printFLN(Com::tOk);','Com::printFLN(Com::tOk);',"case 'K': case 'k':")
    ordered(files,'Communication.cpp','FSTRINGVALUE(Com::tOk, "ok")','void Com::printNumber(',
            'DecimalDigits::append(buffer, buffer + 10, n);','print(buffer);',
            'print(DecimalDigits::nextFractionDigit(remainder));')
    ordered(files,'ThermalEmergencyReport.h','void text(const char* s)','if(!c)break;',
            'character(c);','DecimalDigits::append(', 'bool finish()')
    return total


@cache
def slots(head,n):
    return tuple((head+i)&63 for i in range(n))


def fifo():
    """Split an arbitrary number of old retirements around publication."""
    success = trials = 0
    for head in range(64):
        assert (head-0xf9d6)&65535==tx.RING+head<tx.HEAD
        for used in range(64):
            tail = (head-used)&63
            old = slots(tail,used)
            free = (tail-1-head)&63
            assert free==63-used and (head==tail)==(used==0)
            assert (((head+1)&63)==tail)==(used==63)
            for n in range(1,64):
                if n>free:
                    continue
                new = slots(head,n)
                assert not set(old).intersection(new)
                success += 1
                for sent in range(used+1):
                    cursor = (tail+sent)&63
                    size = (head+n-cursor)&63
                    assert size==used-sent+n
                    assert slots(cursor,size)==old[sent:]+new
                    trials += 1
    return dict(fit=success,interleavings=trials)


def host():
    # Omit printer setup, keep the full Stream.write -> UDR -> output
    # chain, the real sender and both of its credit checks.
    with patch.object(binary.solo_route.Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
        h = binary.Stream(None,None,None)
    h.idx,h.cy,h.host,h.fifo = 2,0,[],[]
    h.snapshot = lambda:None
    h.img = SimpleNamespace(step_pins={})
    h.mem = bytearray(0x2200)
    h.mem[tx.B] = 0x98
    h.tx_end,h.tx_empty = 0,0
    h.mode,h.ready,h.output = 'mesh',True,bytearray()
    h.send()
    assert h.packets==gap.PACKETS and [n for n,_,_ in h.sent]==list(range(15,20))
    return h


def emit(h,data):
    for b in data:
        h.cy = max(h.cy+74,h.tx_empty)
        h.mem[0xc0] = 32
        prev = h.tx_end
        h.write(UDR,b)
        assert h.tx_end==max(h.cy,prev)+640 and h.output[-1]==b


def exercise(img,ins,irq):
    from pwm_sample_state import edge_cycles
    @cache
    def cycles(p,q):
        return edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
    h = host()
    for n,reply in ACK.items():
        h.cy = max(h.cy,h.sent[n-15][2])
        # One byte short, then exactly enough. Cross both cursor
        # boundaries. Leave other lines and leading CRs in the FIFO.
        old = (b'ok\r\n'+notices.room.NOTICE+notices.WAIT).ljust(64-len(reply),b'\r')
        start = n&63
        head = (start+len(old))&63
        cpu = d.start(img)
        cpu.put(tx.B,0xb8)
        cpu.put(tx.TAIL,start)
        cpu.put(tx.HEAD,head)
        cpu.put(d.room.PUBLISHED,start+len(old),2)
        cpu.put(d.ACK,1)
        cpu.put(d.ACK-4,n,4)
        for i,b in enumerate(old):
            cpu.put(tx.RING+((start+i)&63),b)
        before = bytes(cpu.mem[tx.RING:tx.HEAD])
        cpu.call(d.SERVICE,cycles)
        assert cpu.get(d.ACK) and cpu.get(d.ACK-4,4)==n
        assert bytes(cpu.mem[tx.RING:tx.HEAD])==before and not cpu.events
        def retire(i,b):
            cpu.retire(cycles,(start+i)&63,b)
            emit(h,bytes([cpu.output[0][1]]))
        retire(0,old[0])
        for _ in range(2):
            cpu.call(d.SERVICE,cycles)
            assert not cpu.get(d.ACK) and not cpu.get(d.PHASE)
            assert [(a,v,p) for a,v,p,t in cpu.events]==[(tx.HEAD,start,BATCH)]
        assert cpu.get(tx.HEAD)==start and cpu.get(d.room.PUBLISHED,2)==start+64
        for i,b in enumerate((old+reply)[1:],1):
            assert len(h.acked)==n-15
            retire(i,b)
        assert h.acked[-1]==(n,h.tx_end) and len(h.acked)==n-14
        assert len(h.sent)==min(259,5+len(h.acked))
        if n<=268:
            assert h.sent[-1][0]==n+5
            assert h.sent[-1][1]==max(h.sent[-2][2],h.tx_end+640)
        assert cpu.get(tx.TAIL)==cpu.get(tx.HEAD)
    assert h.host==[(t+i*640,v) for n,t,_ in h.sent for i,v in enumerate(h.packets[n-15],1)]
    return dict(acks=len(h.acked),credits=len(h.sent)-5,udr=len(h.output),lastCredit=268)


def anchors(ins):
    op = partial(d.fault.dms.axes.op,ins)
    def row(p,*items):
        for item in items:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(0xd3e6,'lds r24, 0x04f0','and r24, r24','breq .+76',
        'ldi r24, 0x6f','std y+1, r24','ldi r24, 0x6b','std y+2, r24',
        'ldi r24, 0x20','std y+3, r24','lds r18, 0x04ec','lds r19, 0x04ed',
        'lds r20, 0x04ee','lds r21, 0x04ef','movw r22, r28','subi r22, 0xf2',
        'sbci r23, 0xff','movw r24, r28','adiw r24, 0x04','call 0x6ddc',
        'ldi r18, 0x0d','movw r30, r24','st z, r18','ldi r18, 0x0a',
        'std z+1, r18','movw r22, r24','subi r22, 0xfe','sbci r23, 0xff',
        'movw r24, r28','adiw r24, 0x01','sub r22, r24','sbc r23, r25',
        'call 0x29fd2','cpse r24, r1','sts 0x04f0, r1')
    row(d.STAGE+30,'sts 0x04ec, r22','sts 0x04ed, r23','sts 0x04ee, r24','sts 0x04ef, r25')
    row(SPAN,'movw r30, r24','cpse r22, r1','rjmp .+4','ldi r24, 0x01','ret ',
        'or r24, r25','breq .+102','cpi r22, 0x40','brcc .+98',
        'lds r25, 0x066a','lds r18, 0x066b','subi r18, 0x01','sub r18, r25',
        'andi r18, 0x3f','cp r18, r22','brcs .+80','ld r24, z+','mov r26, r25',
        'ldi r27, 0x00','subi r26, 0xd6','sbci r27, 0xf9','st x, r24',
        'subi r25, 0xff','andi r25, 0x3f','subi r22, 0x01','brne .-20')
    row(BATCH,'sts 0x066a, r25','lds r24, 0x00c1','sbrc r24, 5','rjmp .-94',
        'lds r18, 0x066b','cp r25, r18','breq .-102','ori r24, 0x20',
        'sts 0x00c1, r24','rjmp .-110','ldi r24, 0x00','ret ')
    row(0x29f06,'lds r24, 0x066b','lds r25, 0x066a','cpse r24, r25','rjmp .+32')
    row(0x29f32,'mov r30, r24','ldi r31, 0x00','subi r30, 0xd6','sbci r31, 0xf9',
        'ld r25, z','sts 0x00c6, r25','subi r24, 0xff','andi r24, 0x3f','sts 0x066b, r24')
    row(0x34cc0,'movw r30, r12','ld r24, z','ldd r25, z+1','sbrs r25, 7','rjmp .+8',
        'ldd r24, z+42','ldd r25, z+43','call 0x6da8')
    row(0x6ec2,'call 0x6ddc','movw r30, r24','st z, r1','movw r24, r28',
        'adiw r24, 0x01','call 0x6da8')
    row(0x6fce,'ldi r24, 0x2e','call 0x2a05a')
    row(0x700c,'ldi r24, 0x30','add r24, r29','rjmp .-66')
    for p in (0x10126,0x10226):
        row(p,'ldi r24, 0xf4','ldi r25, 0x17','call 0x815e')


def publishers(img,code,ins,g,r,c):
    op = partial(d.fault.dms.axes.op,ins)
    graph = None,g,r,c
    direct = d.direct
    d.anchors(ins)
    d.first(code,ins,graph)
    stamp.match(img.flash)
    assert d.marker.writes(op,ins,UDR)=={0x29f3c}
    for i in range(4):
        assert d.marker.writes(op,ins,d.ACK-4+i)=={0x36e52+4*i}
    assert r[0xd436]=={0xd434} and c[0xd430]==SPAN
    assert not {p for p in ins if ins[p][1]=='sts' and tx.RING<=int(op(p)[1].split(',')[0],16)<tx.HEAD}
    watched = {*range(d.ACK-4,d.ACK+1),*range(tx.RING,tx.HEAD+1)}
    assert not any(watched&targets for targets in d.marker.objects.expected().values())
    irq = d.marker.objects.irq
    for v in irq.VECTORS:
        pcs = irq.audit(code,v)[1]
        assert not {ONE,BATCH,0x36e52,0x36e56,0x36e5a,0x36e5e}&set(pcs)
        assert (0x29f3c in pcs)==(v==26)
    # Inspect the rest of the foreground outside the byte proof. Add
    # keepAlive and wait explicitly, including the empty-pump case.
    omit = {direct.MACHINE,direct.ACTION,direct.SCAN,gap.READ,0x103b6,0x103f4,0xff68,0x104aa}
    starts = {direct.HEAD,*direct.ENTRY.values(),d.room.KEEP,0xf6ea}
    # Include the wait call to 0x815e but stop at its continuation.
    paths = set().union(*(d.reach(graph,p,omit|{0xf6f2}) for p in starts))
    assert r[SPAN]&paths=={0x68b4,0xd430,0x1868e,0x18cf0,0x2b0e0,0x2ba64,0x2c3f0,0x2c432,0x2c620}
    assert r[SPAN]-paths=={0x106a8,0x33960}
    const = {0x6f70:45,0x7062:45,0x7a3a:13,0x7a40:10,0x34b12:78,0x34b26:32,
             0x34b34:77,0x34b48:32,0x34b56:71,0x34b6a:32,0x34b7a:84,0x34b8e:32,0x34c84:32}
    for pc,value in const.items():
        assert r[pc]=={pc-2} and op(pc-2)==('ldi',f'r24, 0x{value:02x}')
    assert r[SINGLE]&paths==set(const)|{0x6db4,0x6dd0,0x6fd0,0x34c92}
    assert r[0x6fd0]=={0x6fce,0x7010}
    assert r[0x6da8]&paths=={0x6ece,0x34cce}
    d.chain(r,0x34cc0,0x34cc2,0x34cc4,0x34cc6,0x34cca,0x34ccc,0x34cce)
    assert all(not data[1]&128 and data[2:4]==bytes(2) for data in gap.PACKETS)
    assert img.flash[0x2cb2:0x2cbe]==b'IJRDCHABKLO\0'
    assert img.symbols['Com::tOk']==0x17f4 and img.flash[0x17f4:0x17f7]==b'ok\0'
    assert img.symbols['(anonymous namespace)::emergencyOk(bool)::__c']==0x508e
    assert [m.start() for m in re.finditer(b'ok',img.flash)]==[0x17e1,0x17f4,0x1811,0x1817,0x508e]
    assert [m.start() for m in re.finditer(b'ok ',img.flash)]==[0x1811]
    return dict(single=len(r[SINGLE]&paths),batch=len(r[SPAN]&paths))


def run(root,archive,sources=None):
    if not __debug__:
        raise ValueError('Enable assertions')
    from hashlib import sha256
    import inspect
    methods = [binary.Stream.send,binary.Stream.queue,
               *[cls.write for cls in binary.Stream.__mro__ if 'write' in cls.__dict__]]
    digest = sha256('\n'.join(map(inspect.getsource,methods)).encode()).hexdigest()
    assert digest=='9cd80b852619f94863101a0b9e6e4dc3e6225f759160185666663da27a4ac62e'
    files = d.direct.job.sense.sources(sources or root)
    build = d.fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = tx.w.cold_boot.linked.Image(archive,tx.w.image.BOARD)
    with patch.object(d.fault,'check_graph',lambda *args:args):
        ins,irq,g,r,c = d.fault.prepare(archive,root)
    anchors(ins)
    d.fault.reject_changes(anchors,ins,{0xd3f2:'r24, 0x6c',0xd41e:'r18, 0x0d',0xd436:'0x04ef, r1',
        0x29ff4:'.+78',0x2a008:'.-18',0x2a02a:'0x066a, r24',0x29f3c:'0x00c6, r24',
        0x34cc6:'r25, 6',0x10128:'r25, 0x18'})
    assert parse.loss.credit(list(map(len,gap.PACKETS)),5)==110
    return dict(archive=d.fault.m.ARCHIVE,pair=['0xe802','0x27812'],strings=text(files),
                publishers=publishers(img,code,ins,g,r,c),fifo=fifo(),host=exercise(img,ins,irq),
                rxPeak=parse.loss.credit(list(map(len,gap.PACKETS)),5),
                conditional=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv) not in (3,4):
        raise SystemExit('wait_activecredit.py SOURCE ARDUINO_2995_ZIP [SKETCH_ROOT]')
    print('WAIT_ACTIVECREDIT',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
