"""X44 #2995. First departure from healthy replay before 0x711a.

Use the foreground, object and terminal assumptions of wait_activedirect.
Neither the independent blocking writer nor the loss bits are excluded.
"""
from functools import cache, partial
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from joint import wait_activedirect as direct, wait_replyspace as room

marker,fault,reach,chain = direct.marker,direct.fault,direct.reach,direct.chain
tx,gap = room.tx,room.gap
PHASE,ACK,ACTIVE,NOW = 0x720,room.PENDING,0x4e9,0x4a9
REQUEST,STAGE,SERVICE,FAILED = 0xf282,0x36e34,0xf258,0xf152
STALL,BAD,RETRY,DOUBLE = 0xd51c,0xf34e,0xf39a,0x36e46
WRITES = {STALL:4,BAD:4,RETRY:1,0x10038:4,0x100b6:0,0x10440:3,0x104f2:4,
          0x10504:4,0x10596:4,0x105a2:1,0x106be:2,DOUBLE:4}


def anchors(ins):
    op = partial(fault.dms.axes.op,ins)
    def row(p,*ops):
        for item in ops:
            assert op(p)==tuple(item.split(' ',1)),(hex(p),op(p),item)
            p += ins[p][0]
    row(0x70ec,'call 0xf258')
    row(0xf162,'lds r18, 0x0720','cpi r18, 0x04','breq .+20')
    row(0x103ac,'lds r24, 0x0aa2','subi r24, 0x01','cpi r24, 0x06','brcc .+42')
    row(0x103ec,'lds r24, 0x0720','cpi r24, 0x02','brne .+116')
    row(0xff5e,'lds r24, 0x0720','cpi r24, 0x03','breq .+2')
    row(0x104a0,'lds r24, 0x0720','and r24, r24','brne .+2')
    row(0x10468,'lds r24, 0x04f0','cpse r24, r1','rjmp .+16','lds r24, 0x0720',
        'and r24, r24','breq .+4','cpi r24, 0x03','brne .+4','call 0xf4ac')
    row(STAGE,'lds r18, 0x04f0','and r18, r18','breq .+22')
    row(0x36e62,'ldi r24, 0x01','sts 0x04f0, r24','call 0x8b54','sts 0x04df, r22',
        'sts 0x04e0, r23','sts 0x04e1, r24','sts 0x04e2, r25')
    row(0xf5a4,'cpi r24, 0xc9','cpc r25, r1','cpc r26, r1','cpc r27, r1','brcc .+2',
        'rjmp .+232','ldi r24, 0x00','call 0xf282')
    row(0xf348,'cpse r17, r1','rjmp .+30','ldi r24, 0x04','sts 0x0720, r24',
        'ldi r24, 0x01','sts 0x0721, r24')
    row(0xd3de,'call 0x8b54','movw r12, r22','movw r14, r24','lds r24, 0x04f0')
    row(0xd430,'call 0x29fd2','cpse r24, r1','sts 0x04f0, r1','lds r24, 0x04f0',
        'and r24, r24','breq .+78','lds r24, 0x04df','lds r25, 0x04e0','lds r26, 0x04e1',
        'lds r27, 0x04e2','movw r20, r14','movw r18, r12','sub r18, r24','sbc r19, r25',
        'sbc r20, r26','sbc r21, r27','movw r26, r20','movw r24, r18','cpi r24, 0xd0',
        'sbci r25, 0x07','cpc r26, r1','cpc r27, r1','brcs .+36')
    row(0x29f40,'subi r24, 0xff','andi r24, 0x3f','sts 0x066b, r24')
    row(0x2a00a,'lds r24, 0x066a','mov r18, r25','sub r18, r24','andi r18, 0x3f',
        'lds r20, 0x0524','lds r21, 0x0525','add r18, r20','mov r19, r21','adc r19, r1',
        'sts 0x0525, r19','sts 0x0524, r18','sts 0x066a, r25')
    row(0x2a09e,'sts 0x066a, r25','lds r18, 0x0524','lds r19, 0x0525','subi r18, 0xff',
        'sbci r19, 0xff','sts 0x0525, r19','sts 0x0524, r18')
    row(0x2a04a,'lds r24, 0x066b','lds r25, 0x066a','subi r24, 0x01','sub r24, r25',
        'andi r24, 0x3f','ret ')
    row(0xd490,'call 0x2a04a','lds r25, 0x066a','lds r18, 0x066b','cpi r24, 0x3f',
        'brne .+6','sts 0x04e9, r1','rjmp .-48','sub r25, r18','andi r25, 0x3f',
        'lds r18, 0x0524','lds r19, 0x0525','movw r20, r18','sub r20, r25','sbc r21, r1',
        'movw r24, r20','lds r18, 0x04e9','and r18, r18','breq .+14','lds r18, 0x04e7',
        'lds r19, 0x04e8','cp r20, r18','cpc r21, r19','breq .+32','ldi r18, 0x01',
        'sts 0x04e9, r18','sts 0x04e8, r25','sts 0x04e7, r24','sts 0x04e3, r12',
        'sts 0x04e4, r13','sts 0x04e5, r14','sts 0x04e6, r15','rjmp .-122',
        'lds r24, 0x04e3','lds r25, 0x04e4','lds r26, 0x04e5','lds r27, 0x04e6',
        'sub r12, r24','sbc r13, r25','sbc r14, r26','sbc r15, r27',
        'ldi r21, 0xd0','cp r12, r21','ldi r21, 0x07','cpc r13, r21',
        'cpc r14, r1','cpc r15, r1','brcs .+2','rjmp .-172')
    row(0xd51a,'ldi r24, 0x04','sts 0x0720, r24','ldi r24, 0x02','sts 0x0721, r24')


def first(code,ins,graph):
    _,g,r,c = graph
    op = partial(fault.dms.axes.op,ins)
    assert marker.writes(op,ins,PHASE)==set(WRITES)
    for p,value in WRITES.items():
        reg = op(p)[1].split(', ')[1]
        if value:
            assert r[p]=={p-2} and op(p-2)==('ldi',f'{reg}, 0x{value:02x}')
        else:
            assert reg=='r1'
    assert marker.writes(op,ins,ACK)=={0xd436,0x36e64}
    assert marker.writes(op,ins,ACTIVE)=={0xd4a0,0xd4d2,0xf27c}
    assert marker.writes(op,ins,tx.TAIL)=={0x29f44,0x2a0f0}
    assert marker.writes(op,ins,tx.HEAD)=={0x2a02a,0x2a09e,0x2a0f4}
    assert marker.writes(op,ins,0x524)=={0x2a026,0x2a0b2,0x2a0fc}
    assert marker.writes(op,ins,0x525)=={0x2a022,0x2a0ae,0x2a0f8}
    assert not {0x2a0f0,0x2a0f4,0x2a0fc,0x2a0f8}&reach(graph,direct.HEAD,set())
    stores = [0x36e6c,0x36e70,0x36e74,0x36e78,0xd4de,0xd4e2,0xd4e6,0xd4ea,0xd4da,0xd4d6]
    for a,p in enumerate(stores,0x4df):
        assert marker.writes(op,ins,a)=={p}
    watched = {PHASE,*range(0x4df,ACK+1),0x524,0x525}
    irq = marker.objects.irq
    assert not any(watched&targets for targets in marker.objects.expected().values())
    for v in irq.VECTORS:
        pcs = irq.audit(code,v)[1]
        assert not any(marker.writes(op,pcs,a) for a in watched)
    # Enter the first service with terminal and replay both zero. Check all
    # incoming edges at the four cuts, including transitive helper calls.
    chain(r,0x103ac,0x103b0,0x103b2,0x103b4,0x103b6)
    chain(r,0x103ec,0x103f0,0x103f2,0x103f4)
    chain(r,0xff5e,0xff62,0xff64,0xff68)
    chain(r,0x104a0,0x104a4,0x104a6,0x104aa)
    gated = {0x103b6,0x103f4,0xff68,0x104aa}
    def writers(stops):
        return reach(graph,direct.HEAD,stops)&WRITES.keys()
    assert writers(set())==set(WRITES)
    assert writers(gated)=={BAD,RETRY,STALL,DOUBLE}
    assert r[REQUEST]=={0xf5b2,0xf9a2,0xfa3e,0x1033c,0x10358}
    assert writers(gated|{REQUEST})=={STALL,DOUBLE}
    # Each nonterminal entry starts with pending clear. The first stage
    # is also the last until return. No helper can reenter this pump.
    assert r[gap.READ]=={0x103b6,0x1047c} and r[STAGE]=={0x100d2,0x102e0}
    assert {STAGE,REQUEST}.isdisjoint(reach(graph,direct.HEAD,{gap.READ}))
    chain(r,0x10468,0x1046c,0x10470,0x10474,0x10476,0x10478,0x1047a)
    assert r[0x1047c]=={0x10476,0x1047a}
    assert not {gap.PUMP,0x36e64}&reach(graph,gap.READ,{STAGE})
    assert STAGE in reach(graph,gap.READ,set())
    local = marker.local(g,[gap.READ])
    assert r[STAGE]<=local
    for p in local&c.keys()-r[STAGE]:
        assert not {gap.READ,gap.PUMP,STAGE,0x36e64}&reach(graph,c[p],set())
    for p in r[STAGE]:
        assert c[p]==STAGE and g[p]=={p+4} and STAGE not in reach(graph,p+4,set())
    chain(r,STAGE,0x36e38,0x36e3a,0x36e3c,0x36e40,0x36e42,0x36e44,DOUBLE)
    assert DOUBLE not in reach(graph,0x36e52,set())
    # Same-call fault possible, but only through the two age tests.
    assert c[0x70ec]==SERVICE and c[0x7110]==FAILED
    assert reach(graph,0x70ea,set())&WRITES.keys()=={STALL}
    assert r[0xd46c]=={0xd46a,0xd516} and r[0xd4f0]=={0xd4ce}
    assert not writers(gated|{REQUEST,STAGE,0xd46a,0xd516})
    assert writers(gated|{REQUEST,STAGE,0xd46a})=={STALL}
    assert writers(gated|{REQUEST,STAGE,0xd516})=={STALL}
    return dict(phaseStores=len(WRITES),requestSites=len(r[REQUEST]),first=[hex(p)
                for p in (BAD,RETRY,STALL)],doubleStage=False,sameService=hex(STALL))


def limits(other,quiet,interval,retired):
    """Sufficient independent ACK and progress conditions, all times in ms."""
    if any(type(n) is not int or n<0 for n in (other,quiet,interval,retired)):
        raise ValueError('Expected nonnegative byte and millisecond bounds')
    # Failed 8-byte write needs >=56 occupied. If fewer than 56 other
    # bytes arrived it was never empty. At most 7+other retirements.
    ack = (8+other)*quiet if other<56 else None
    # First active snapshot may actually be empty. By the second, its
    # earlier free-space test is inside the retirement-free interval.
    progress = 2*interval+quiet if retired<65536 else None
    return dict(ackMs=ack,progressMs=progress,ack=ack is not None and ack<2000,
                progress=progress is not None and progress<2000)


def bounds():
    credit = room.credit()
    assert limits(0,249,875,65535)==dict(ackMs=1992,progressMs=1999,ack=True,progress=True)
    assert limits(0,250,875,65535)==dict(ackMs=2000,progressMs=2000,ack=False,progress=False)
    assert credit['maximum']==40 and credit['remaining']==23
    assert room.CAP==63 and max(map(len,room.flow.ACK.values()))==8
    for other in range(56):
        # Exhaustive endpoint check, arbitrary initial occupancy. A
        # previous empty state could leave at most 'other' bytes now.
        finals = [before+other-after for before in range(64) for after in range(64)
                  if before+other>=after and 63-after<8]
        assert max(finals)==7+other and other<56
    # Between the two tail reads, the ISR may retire any prefix without
    # a new publication. Count all nonempty tests followed by empty rings.
    races = 0
    for n in range(1,64):
        for drained in range(n+1):
            depth = (n-drained)&63
            assert (((n-depth)&65535)==drained)
            races += depth==0
    assert races==63
    return dict(v2=credit,asciiOther=63-7*len(gap.reply(0)),emptyRaces=races,
                maxOther=55,maxRetirements=65535)


def start(img):
    cpu = room.Trial(img)
    cpu.trace,cpu.events = [],[]
    cpu.put(tx.B,0x98)
    return cpu


def feed(cpu,cycles,data):
    base = cpu.get(gap.RX_HEAD)
    assert base==cpu.get(gap.RX_TAIL) and len(data)<256
    for i,b in enumerate(data):
        cpu.put(gap.RX+((base+i)&255),b)
    cpu.put(gap.RX_HEAD,(base+len(data))&255)
    head = cpu.get(tx.HEAD)
    cpu.call(gap.PUMP,cycles)
    assert cpu.get(gap.RX_HEAD)==cpu.get(gap.RX_TAIL)
    return bytes(cpu.get(tx.RING+((head+i)&63)) for i in range((cpu.get(tx.HEAD)-head)&63))


def consume(cpu,cycles):
    if cpu.get(gap.QUEUE+92):
        cpu.call(0xf3c4,cycles)
    cpu.put(tx.TAIL,cpu.get(tx.HEAD))
    cpu.put(tx.B,0x98)


def reference(img,cycles):
    assert len(direct.job.moves())==257
    binary = direct.job.binary
    with patch.object(binary.solo_route.Route,'__init__',lambda cpu,*args:setattr(cpu,'rows',{})):
        host = binary.Stream(None,None,None)
    direct.suffix(host.packets)
    frames = b''.join(host.batches[:2]).splitlines(keepends=True)+host.packets
    results = []
    for size in (127,1):
        cpu = start(img)
        visits = 0
        for n,data in enumerate(frames):
            for k in range(0,len(data),size):
                out = feed(cpu,cycles,data[k:k+size])
                assert not cpu.get(PHASE) and not cpu.get(ACK)
                assert not {REQUEST,*WRITES}&{p for p,t,f in cpu.trace}
                visits += 1
                if k+size<len(data):
                    assert not out and not cpu.get(gap.QUEUE+92)
            line = 0 if n<7 else n+7
            assert cpu.get(gap.SERIAL,4)==line and cpu.get(gap.SERIAL+16)==255
            assert out==(b'ok\r\n' if n==7 else gap.reply(line))
            assert cpu.get(gap.QUEUE+92)==int(n!=7)
            consume(cpu,cycles)
        results.append(visits)
    assert results==[267,5734]
    return dict(visits=results,lastLine=line,phase=0)


def receive_controls(img,cycles):
    def prefix():
        cpu = start(img)
        assert feed(cpu,cycles,b'N14 M110*22\n')==b'ok\r\n'
        consume(cpu,cycles)
        return cpu
    a,b,c = gap.PACKETS[:3]
    for age in (200,201):
        cpu = prefix()
        assert not feed(cpu,cycles,a[:1])
        cpu.put(NOW,age,4)
        assert not feed(cpu,cycles,b'')
        assert (cpu.get(PHASE),cpu.get(PHASE+1))==((4,1) if age>200 else (0,0))
        if age==200:
            assert feed(cpu,cycles,a[1:])==gap.reply(15)
        else:
            assert {0xf5b2,BAD}<={p for p,t,f in cpu.trace}
    def corrupt(frame):
        return frame[:-1]+bytes([frame[-1]^1])
    err = b'Error:Wrong checksum\r\n'
    resend = b'\r\nResend:16\r\nok\r\n'
    for good,data,reply,phase in ((False,corrupt(a),err,4),(True,corrupt(b),err+resend,2),
                                  (True,c,resend,2),(True,a,b'skip 15\r\nok\r\n',0)):
        cpu = prefix()
        if good:
            assert feed(cpu,cycles,a)==gap.reply(15)
            consume(cpu,cycles)
        out = feed(cpu,cycles,data)
        assert out==reply and cpu.get(PHASE)==phase
        assert cpu.get(PHASE+1)==int(phase==4) and cpu.get(gap.SERIAL,4)==14+good
        sites = WRITES.keys()&{p for p,t,f in cpu.trace}
        assert sites=={0:set(),2:{RETRY,0x106be},4:{BAD}}[phase]
    return dict(timeoutMs=201,badN15=4,badN16=2,gapN17=2,duplicateN15=0)


def transmit_controls(img,cycles):
    tests = 0
    for since in (0,0xfffffff0):
        for age in (1999,2000):
            for pending,n,progress in ((True,57,1),(True,56,1),(False,57,0),(False,57,1)):
                cpu = start(img)
                cpu.put(tx.TAIL,progress)
                cpu.put(tx.HEAD,n+progress)
                cpu.put(tx.B,0xb8)
                cpu.put(room.PUBLISHED,n+progress,2)
                cpu.put(ACTIVE,1)
                cpu.put(0x4e3,since,4)
                if pending:
                    cpu.put(ACK-4,17,4)
                    cpu.put(ACK,1)
                    cpu.put(0x4df,since,4)
                cpu.put(NOW,(since+age)&0xffffffff,4)
                cpu.call(SERVICE,cycles)
                fatal = age==2000 and (pending and n==57 or not progress)
                assert cpu.get(ACK)==(pending and n==57)
                assert (cpu.get(PHASE),cpu.get(PHASE+1))==((4,2) if fatal else (0,0))
                assert (STALL in {p for p,t,f in cpu.trace})==fatal
                assert cpu.call(FAILED,cycles)==fatal
                tests += 1
    # Inject one retirement between the two reads. The second sample
    # arms the deadline even though the ring has become empty.
    class Race(room.Trial):
        def boundary(self,pc):
            if pc==0xd494 and not self.get(ACTIVE):
                self.put(tx.TAIL,1)
                self.put(tx.B,0x98)
            super().boundary(pc)
    cpu = Race(img)
    cpu.trace,cpu.events = [],[]
    cpu.put(tx.B,0xb8)
    cpu.put(tx.HEAD,1)
    cpu.put(room.PUBLISHED,1,2)
    cpu.call(SERVICE,cycles)
    assert cpu.get(tx.HEAD)==cpu.get(tx.TAIL)==cpu.get(ACTIVE)==cpu.get(ACTIVE-2,2)==1
    cpu.put(NOW,2000,4)
    cpu.put(tx.B,0xb8)
    cpu.put(tx.HEAD,2)
    cpu.put(room.PUBLISHED,2,2)
    cpu.call(SERVICE,cycles)
    assert (cpu.get(PHASE),cpu.get(PHASE+1))==(4,2)
    return dict(deadlineCases=tests,emptyRacePhase=4)


def run(root,archive,sources=None):
    if not __debug__:
        raise ValueError('Enable assertions')
    files = direct.job.sense.sources(sources or root)
    build = fault.builds.inspect(archive)
    code = build.flash[:build.text_size]
    img = tx.w.cold_boot.linked.Image(archive,tx.w.image.BOARD)
    def inspect(ins,irq,g,r,c):
        from pwm_sample_state import edge_cycles
        @cache
        def cycles(p,q):
            return edge_cycles(ins,irq['cost'],irq['target'],(p,),(q,))
        graph = None,g,r,c
        direct.anchors(ins)
        direct.clean(ins,graph)
        direct.transport(graph,ins)
        assert direct.profile(ins,graph,files)['longCallers']==['0x711a']
        anchors(ins)
        fault.reject_changes(anchors,ins,{0x103b4:'.+40',0x103f0:'r24, 0x01',0xff62:'r24, 0x00',
            0x104a4:'r24, r1',0x1046c:'r24, r2',0x36e3a:'.+20',0xf5a4:'r24, 0xc8',
            0xd462:'r24, 0xd1',0xd498:'r18, 0x066a',0xd49c:'r24, 0x3e',0xd4ce:'.+30',
            0xd508:'r21, 0xcf',0xd516:'.-170',0xf166:'r18, 0x03',0x2a0aa:'r18, 0xfe',
            0x2a012:'r18, 0x1f',0x29f42:'r24, 0x1f'})
        return dict(first=first(code,ins,graph),bounds=bounds(),rx=receive_controls(img,cycles),
                    tx=transmit_controls(img,cycles),reference=reference(img,cycles))
    with patch.object(fault,'check_graph',inspect):
        result = fault.prepare(archive,root)
    return dict(**result,archive=fault.m.ARCHIVE,pair=['0xe802','0x27812'],caller='0x711a',
                conditional=True,runHistory=False,unconditionalPairReduction=0,
                physicalAcceptance=False,releaseProof=False)


if __name__=='__main__':
    if len(sys.argv) not in (3,4):
        raise SystemExit('wait_activereplay.py SOURCE ARDUINO_2995_ZIP [SKETCH_ROOT]')
    print('WAIT_ACTIVEREPLAY',json.dumps(run(*(Path(p).resolve() for p in sys.argv[1:])),sort_keys=True))
