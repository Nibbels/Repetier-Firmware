"""Linked E balance and local RX timing on the four-probe X44 image.
Same arguments and entry assumptions as solo_guard_wake. Run without -O.
"""
from functools import cache
from pathlib import Path
import sys
import networkx as nx
import solo_guard_gap as gap

wake = gap.wake
axes = wake.axes


def costs(ins,irq):
    from pwm_sample_state import edge_cycles, SKIP

    # As in axes.advance, link the heater latch and count all fault paths.
    # Split the non-fault disarm by p == 0 and mark all pulse paths.
    @cache
    def walk(pc,latch):
        n,op,arg = ins[pc]
        nxt = pc+n
        if op == 'reti':
            return {frozenset():5}
        if pc == 0x25b46:
            return {k:t+24 for k,t in walk(pc+6,latch).items()}
        if op == 'rjmp':
            children = (irq['target'](arg),)
        elif op.startswith('br'):
            children = nxt,irq['target'](arg)
        elif op in SKIP:
            children = (nxt,) if latch and pc==0x25a30 else (nxt,nxt+ins[nxt][0])
        else:
            assert op not in ('jmp','ret','call','icall','rcall','ijmp','eijmp','sei')
            children = (nxt,)
        out = {}
        for v in children:
            cost = edge_cycles(ins,irq['cost'],irq['target'],(pc,),(v,))
            for visited,t in walk(v,latch or pc==0x259fc).items():
                key = visited | ({pc} & {0x25b20,0x25bf4,0x25b34,0x25bc8})
                out[key] = max(out.get(key,0),cost+t)
        return out

    prices = {k:t+8 for k,t in walk(irq['target'](ins[84][2]),False).items()}
    assert max(prices.values()) == 234
    disable = {k:t for k,t in prices.items() if 0x25bf4 in k}
    assert disable == {frozenset((0x25b20,0x25bf4)):145,frozenset((0x25bc8,0x25bf4)):168}
    quiet = max(t for k,t in prices.items() if 0x25b34 not in k)
    assert quiet == 186
    return quiet


def balance(h,mask,ins,irq):
    def op(pc):
        return axes.operation(ins,pc)
    def block(start,operations):
        for line in operations.split('|'):
            code,arg = line.split(' ',1)
            assert op(start)==(code,arg), (hex(start),op(start),line)
            start += ins[start][0]
    def branch(pc,code,to):
        assert ins[pc][1]==code and irq['target'](ins[pc][2])==to

    # wake.cooldown has already excluded the fault disarm, verified the
    # zero register, and checked that a restart sees the same good guards.
    block(0x25b14,'lds r24, 0x0a35|lds r25, 0x0a36|sbiw r24, 0x00')
    branch(0x25b1e,'brne',0x25b22)
    branch(0x25b20,'rjmp',0x25bee)
    block(0x25b22,'ldi r18, 0x01|cp r1, r24|cpc r1, r25')
    branch(0x25b28,'brlt',0x25b2c)
    block(0x25b2a,'ldi r18, 0xff|lds r19, 0x0a42|cpse r19, r18')
    branch(0x25b32,'rjmp',0x25bb4)
    block(0x25bb4,'lds r19, 0x0a44|and r19, r19')
    branch(0x25bba,'breq',0x25bca)
    block(0x25bbc,'adiw r24, 0x01|sbiw r24, 0x03')
    branch(0x25bc0,'brcc',0x25bca)
    block(0x25bc2,'lds r24, 0x0a43|and r24, r24')
    branch(0x25bc8,'breq',0x25bee)
    block(0x25bee,'lds r24, 0x006e|andi r24, 0xfd|sts 0x006e, r24')
    assert [p for p in range(-32768,32768) if p and ((p+1)&65535)<3] == [-1,1]

    # The only nonzero disarm is a single pending step against the
    # current direction. No disarming branch updates either field.
    for pc in range(0x259c8,0x25bfa,2):
        if pc not in ins:
            continue
        code,arg = op(pc)
        if code=='sts':
            assert int(arg.split(',')[0],0) not in (0x0a35,0x0a36,0x0a42) or pc==0x25bd0
        if code in ('st','std'):
            assert pc in (0x25b42,0x25b44)
    # Neither the pulse nor the direction-setting branch can disable A.
    pred = wake.predecessors(ins,irq)
    def chain(p,q):
        while p<q:
            nxt = p+ins[p][0]
            assert pred[nxt]=={p}, (hex(nxt),pred[nxt])
            p = nxt
    chain(0x25b14,0x25b20)
    chain(0x25b22,0x25b28)
    chain(0x25b2c,0x25b30)
    chain(0x25bb4,0x25bc8)
    chain(0x25bee,0x25bf4)
    assert pred[0x25bee]=={0x25b20,0x25bc8} and pred[0x25bb4]=={0x25b32}
    assert pred[0x25b34]=={0x25b30} and pred[0x25b2c]=={0x25b28,0x25b2a}
    assert pred[0x25b22]=={0x25b1e}

    # Base step g is +1 when r15 == 0x88, -1 otherwise. The possible
    # extra debit repeats exactly that sign. No earlier arm from this site.
    block(0x30e8a,'ldd r24, y+3|andi r24, 0x88|mov r15, r24|ldi r24, 0x88|'
                  'ldi r16, 0x01|cpse r15, r24|ldi r16, 0xff|mov r0, r16|'
                  'add r0, r0|sbc r17, r17')
    for pc in (0x30e9e,0x30f3e):
        block(pc,'lds r24, 0x0a35|lds r25, 0x0a36|add r24, r16|adc r25, r17|'
                 'sts 0x0a36, r25|sts 0x0a35, r24|lds r22, 0x006e|sbrs r22, 1|call 0x1e022')
        chain(pc,pc+26)
    block(0x30ebc,'ldi r18, 0x88|cpse r15, r18')
    block(0x30f6c,'ldi r18, 0x88|ldi r20, 0x00|ldi r21, 0x00|ldi r22, 0x80|'
                  'ldi r23, 0xff|cp r15, r18')
    branch(0x30f78,'breq',0x30f82)
    assert pred[0x30f3e]=={0x30f3a,0x30fc8}
    branch(0x30fc8,'rjmp',0x30f3e)
    assert pred[0x30fc8]=={0x30fc4}

    block(0x1e022,'mov r19, r22|sbiw r24, 0x00')
    branch(0x1e026,'brne',0x1e02a)
    branch(0x1e028,'rjmp',0x1e0ec)
    block(0x1e05c,'ldi r18, 0x01|cp r1, r24|cpc r1, r25')
    branch(0x1e062,'brlt',0x1e066)
    block(0x1e064,'ldi r18, 0xff|lds r20, 0x0a42|cp r20, r18')
    branch(0x1e06c,'breq',0x1e084)
    block(0x1e076,'adiw r24, 0x01|sbiw r24, 0x03')
    branch(0x1e07a,'brcc',0x1e084)
    for pc in ins:
        if 0x1e022<=pc<=0x1e0ec or 0x30e9e<=pc<=0x30fc8:
            code,arg = op(pc)
            assert not arg.startswith(('r15,','r16,','r17,')) or code in ('cp','cpse')
            assert code not in ('mul','muls','mulsu','icall','rcall')
            if code=='call':
                assert pc in (0x30eb8,0x30f58)
        if 0x1e02a<=pc<0x1e076:
            assert not op(pc)[1].startswith(('r24,','r25,'))

    # From the first A to any of the four remaining admission points.
    # An intervening RX only writes to its own buffer and flags.
    start, = (u for u in h if u[0]==0x30d8a)
    todo,seen = [(start,1)],set()
    skip = {0x2690a+i*14 for i in range(4)}
    while todo:
        u,k = todo.pop()
        if (u,k) in seen:
            continue
        seen.add((u,k))
        if k==5:
            continue
        pc = u[0]
        code,arg = op(pc)
        if code=='sts' and int(arg.split(',')[0],0) in (0x006e,0x0a35,0x0a36,0x0a42):
            assert k==1 and pc in (0x1e0e8,0x30eaa,0x30eae,0x30f4a,0x30f4e)
        if code in ('st','std','lac','las','xch','lat'):
            assert pc in (0x313a6,0x313b6,0x313b8,0x313ba,0x313bc)
        todo.extend((v,k+int(v not in mask)) for v in h[u] if v[0] not in skip)
    assert len(seen)==1149
    for pc in range(0x2ab00,0x2ab6e,2):
        if pc in ins and op(pc)[0]=='sts':
            assert int(op(pc)[1].split(',')[0],0) in (0x0626,0x0629)
    sub = h.subgraph({u for u,k in seen if k==1})
    assert nx.is_directed_acyclic_graph(sub)
    for pc in (0x30e8a,0x30eae,0x30eb6):
        node, = (u for u in sub if u[0]==pc)
        assert not any(u[0]==axes.ARM for u in nx.descendants(nx.restricted_view(sub,[node],[]),start))
    print('BALANCE',len(seen),'p in {-1,0,1}')


def linked(g,entry,ins,irq,price):
    h = axes.queue.queue(g,entry,ins,irq)
    mask = irq['admission_blocked_states'](g,ins)
    link = axes.arms(h,ins,irq)
    balance(h,mask,ins,irq)
    short = costs(ins,irq)
    # g is the base sign. Inside a pair A1 has stopped with valid guards.
    # A2 sees p+g or p+2g. If its sign disagrees with d the pulse is
    # impossible, even if a fresh fault makes A2 stop instead.
    # p == 0, d == g implies a successful first start, hence no second call.
    # p == g implies d != g and both arguments pass the +/-1 threshold.
    # p == -g forces the first call to return on zero. Only an extra
    # step can rearm. In the matched subcase keep the two signs separate.
    aligned = {0x1e06c:0x1e084}
    cases = (
        ('zero-match',145,234,False,aligned | {0x30f56:0x30f5c}),
        ('zero-other',145,short,False,{}),
        ('same',168,short,False,{0x1e07a:0x1e084}),
        ('cancel-other',168,short,True,{}),
        ('cancel-pos',168,234,True,aligned | {0x30ebe:0x30ec2,0x30f78:0x30f82,0x1e062:0x1e066}),
        ('cancel-neg',168,234,True,aligned | {0x30ebe:0x30ec0,0x30f78:0x30f7a,0x1e062:0x1e064}),
    )
    assert axes.operation(ins,0x36d34)==('cpse','r24, r1')
    assert irq['target'](ins[0x36d36][2])==0x36c76
    for mode,delay,expected in (
            ('noExtra',0,(1402,1268,1351,1435)),
            ('noPulse',0,(1366,1232,1315,1399)),
            ('all',70,(1483,1349,1432,1516))):
        results = []
        for label,a1,a2,cancel,conditions in cases:
            gates = wake.COLD | {0x1e0ac:0x1e0de} | conditions
            if mode=='noExtra':
                gates.update({0x30f3a:0x30f3c,0x30fc4:0x30fc6})
            if mode=='noPulse':
                gates[0x36d34] = 0x36d36
            def allowed(u,v):
                if cancel and u[0]==0x1e026 and u[1][-1]==0x30ebc:
                    return v[0]==0x1e028
                return gates.get(u[0],v[0])==v[0]
            paths = nx.subgraph_view(h,filter_edge=allowed)
            rows = axes.profiles(paths,ins,irq,mask,link,wake.LAST,{})
            armed = [seq for arm,seq in rows if arm]
            if cancel and mode=='noExtra':
                assert not armed
                continue
            assert armed
            for seq in armed:
                charges = {True:a1,False:a2}
                values = gap.limit(seq,price,charges,delay,1532)
                assert values is not None, (label,seq)
                results.append(values)
                print('PAIR_COST',mode,label,seq,values)
                if mode=='all' and label=='cancel-pos':
                    assert gap.limit(seq,price,charges,delay-1,1532) is None
        peak = tuple(map(max,zip(*results)))
        print('GUARD_BALANCE',mode,'delay',delay,peak,'releaseProof=False')
        assert peak == expected


def witness(root,folder):
    """Two concrete suffixes. The entry data and peripheral phase are inputs."""
    from io import BytesIO
    from zipfile import ZipFile
    from hashlib import sha256
    import runpy
    source = root/'tools/avr-motion-diagnostics/linked_motion.py'
    assert sha256(source.read_bytes()).hexdigest()=='bed61983256f5b40882fcaa15d8967f056c7a3d48c0e9b5003163ba8648c4c3e'
    lm = runpy.run_path(str(source))
    board = 'RF2000-X44'
    data = BytesIO()
    with ZipFile(data,'w') as archive:
        for name in ('disassembly.txt','symbols.txt','build/Repetier.ino.hex'):
            archive.write(folder/board/name,board+'/'+name)
    img = lm['Image'](data,board)

    class Stop(Exception):
        pass

    class Code(dict):
        end = None

        def __getitem__(self,key):
            if key==self.end:
                raise Stop
            return super().__getitem__(key)

    class Clock(lm['CPU']):
        def read(self,a):
            if a==0x46:
                return (100+self.cy//64)&255
            if a==0x84:
                self.saved = 1200+self.cy
                return self.saved&255
            if a==0x85:
                return self.saved>>8
            if a==0xc6:
                self.udr = self.cy+1  # second LDS clock
            return super().read(a)

        def write(self,a,v):
            if a in (0x35,0x47,0x6e):
                self.timer.append((self.cy,a,v))
            if a==0x35:
                v = self.mem[a] & ~v
            super().write(a,v)

        def interval(self,pc,end=None):
            start = self.cy
            img.code.end = end
            if end is None:
                assert self.flag(7)
                self.setflag(7,False)
                self.cy += 5   # hardware, followed by the actual JMP vector
                self.run(pc)
                assert self.flag(7)
            else:
                try:
                    self.run(pc)
                except Stop:
                    # Each fragment stops between calls. Only the dummy
                    # return inserted by CPU.run is on its private stack.
                    assert self.popreturn()==0x3fffe and self.sp==0x21ff
                else:
                    raise AssertionError(hex(end))
            return self.cy-start

    img.code = Code(img.code)
    for debt,count,a1,main,read in ((-1,False,168,795,1314),(0,True,145,789,1285)):
        c = Clock(img)
        c.timer = []
        q = img.addr('PrintLine::queue')
        assert q==0x0c63 and img.addr('StepExecutor::stepErrors')+16==0x688
        c.setpair(28,q)
        c.put(q+2,3)                         # E primary
        c.put(q+3,0xbb)                      # positive XY and E
        for i,d in enumerate((1,1,0,3)):
            c.put(q+4+4*i,d,4)
            c.put(0x688+4*i,1 if i<3 else 0,4)
        c.put(q+60,3,4)
        c.put(0x798,3,4)
        c.put(0x0a35,debt,2)
        c.put(0x0a42,1)                      # direction
        c.put(0x0a44,int(debt!=0))           # Advance
        c.put(0x0a3a,36,4)
        c.put(0x006e,7)
        c.put(0x47,100)
        c.put(0x48,160)
        c.put(0x07da,65536,4)                # ratio 1/128
        c.put(0x07de,127*65536,4)
        c.put(0x0487,1)
        c.put(0x0488,1)
        c.put(0x0672,15)
        c.put(0x0673,15)
        c.put(0x046a,-91,4)                  # target and applied Z
        c.put(0x046e,-90,4)
        c.put(0x0208,200000,4)
        c.put(0x020d,15)
        c.put(0x045e,1006,4)
        c.put(0x0462,1096,4)
        c.put(0x0482,10,2)
        c.put(0x10a,2)
        c.put(0x10b,2)
        if count:
            c.put(0x0438,1)
            c.put(0x0439,28)                 # counting, submitted, confirmed
            c.put(0x043c,4)
        c.put(0x66a,1)                       # ordinary one-byte TX
        c.put(0xc1,0xb8)
        c.interval(0x30ca2,0x30d86)          # actual capacity and E decisions
        assert c.r[17]==1 and not c.timer
        c.cy = 0
        assert c.interval(26*4)==74
        c.put(0xc0,0x80)                     # RXC0 already pending
        assert c.interval(0x30d86,0x30d8a)==2
        # The first COMPA flag is an input during TX. A2, in contrast,
        # must have enough time to arrive after the actual OCR rewrite.
        assert c.interval(21*4)==a1
        assert c.get(0x6e)==5 and c.get(0x0a35,2,True)==debt
        assert c.interval(0x30d8a,0x313c8)==main
        assert c.get(0x07de,4)==0 and c.get(0x0a35,2)==debt+2
        assert c.get(0x043a)==int(count)
        assert c.get(0x046e,4,True)==-91 and c.get(0x6e)==7
        assert [addr for t,addr,v in c.timer]==[0x6e,0x35,0x47,0x35,0x6e]
        written,_,ocr = c.timer[2]
        cleared = c.timer[3][0]
        match = (ocr-100)*64
        assert written<cleared<match and match+64<c.cy
        assert (160-100)*64>1532 and (256-100)*64>1532
        assert c.interval(21*4)==231
        assert c.get(0x0a35,2)==debt+1
        assert c.interval(0x313c8,0x313dc)==11
        assert c.interval(25*4)==82
        assert [(pin,v) for pin,v,t in c.edges]==[('Z',1),('Z',0),('E0',1),('E0',0)]
        assert c.udr==read and 1+2*640<read
        print('LOCAL_MODEL',debt,'count',count,'read',c.udr,'third',1281,'resetReachability=False')


def verify(g,entry,ins,irq,name,price):
    wake.verify(g,entry,ins,irq,name,price)
    linked(g,entry,ins,irq,price)


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:
        raise SystemExit(__doc__)
    root,folder = (Path(x).resolve() for x in sys.argv[1:])
    wake.initial(folder)
    axes.queue.paths.run(root,folder,follow=verify)
    witness(root,folder)
