"""Timer0/1 direct writes in the H3 graph, including noncontiguous arms.

Run with H3_TIMER01=1 from h3_control.py. Assumes its pinned objdump, ABI,
valid object accesses and no unrelated MMIO aliases. Does not bound dynamic
OCR0A or motion TOP values, pending flags, interrupt load or time to rearm.
"""
from bisect import bisect_right
from collections import defaultdict
from direct_2929 import short
from ownership_2929 import branches


def verify(board, row, ins, labels, code, out, pred, reject):
    keys = sorted(labels)
    def owner(pc):
        return short(labels[keys[bisect_right(keys,pc)-1]])
    def args(pc):
        return ins[pc][2].split(';')[0].strip().split(', ')
    # A73 already checks the register inventory through direct_2929.
    # Also include TCCR1, TCNT1, ICR1, OCR1A/B/C and reserved 0x83.
    sites = defaultdict(list)
    addrs = {0x35,0x36,*range(0x44,0x49),0x6e,0x6f,*range(0x80,0x8e)}
    for pc in sorted(code):
        op = ins[pc][1]
        if op in ('out','sts','sbi','cbi'):
            addr = int(args(pc)[0],0) + (0 if op=='sts' else 32)
            if addr in addrs:
                sites[owner(pc),addr].append(pc)
    assert sum(map(len,sites.values()))==52
    def at(fn,addr):
        return sites[fn,addr]
    main = sorted(p for (fn,_),ps in sites.items() if fn=='main' for p in ps)
    assert len(main)==30
    def match(pc,op,*operands):
        assert ins[pc][1]==op and args(pc)==list(operands),(hex(pc),ins[pc])
    def straight(p,lo,hi):
        while lo<hi:
            nxt = lo+ins[lo][0]
            assert p[nxt]=={lo},('alternate entry',hex(nxt))
            lo = nxt
        assert lo==hi
    def setup(p):
        # Recover reused LDI values and symbolic mask transformations on
        # two straight-line blocks. Interrupts preserve live registers.
        writes = []
        for lo,hi in [(main[0]-2,main[16]),(main[17]-14,main[-1])]:
            straight(p,lo,hi)
            regs = {'r1':0}
            while lo<=hi:
                w,op,_ = ins[lo]
                assert op in ('cli','ldi','lds','in','sts','out','andi','ori')
                if op!='cli':
                    a,b = args(lo)
                    if op=='ldi':regs[a] = int(b,0)
                    elif op in ('in','lds'):regs[a] = ('read',int(b,0)+(32 if op=='in' else 0))
                    elif op in ('andi','ori'):regs[a] = (regs.get(a),op,int(b,0))
                    else:
                        addr = int(a,0)+(32 if op=='out' else 0)
                        if addr in addrs:writes.append((addr,regs.get(b)))
                lo += w
        assert writes==[
            (0x6e,0),(0x45,0),(0x44,0),(0x46,0),(0x48,64),(0x35,7),
            (0x6f,0),(0x81,0),(0x80,0),(0x82,0),(0x85,0),(0x84,0),
            (0x36,47),(0x80,1),(0x81,3),(0x45,3),(0x6e,1),
            (0x44,0),(0x45,3),(0x6e,(('read',0x6e),'andi',253)),(0x44,0),
            (0x35,4),(0x6e,(('read',0x6e),'ori',4)),(0x80,0),(0x82,0),(0x6f,0),
            (0x81,9),(0x89,255),(0x88,220),(0x6f,(('read',0x6f),'ori',2))]
        assert ins[main[0]-2][1]==ins[main[21]-2][1]=='cli'
        # Clear old B and enable delivery in this one masked window.
        assert main[22]==main[21]+8
        match(main[21]-4,'in','r18','0x3f')
        match(main[21]+2,'lds','r24','0x006E')
        match(main[21]+6,'ori','r24','0x04')
        match(main[22]+4,'out','0x3f','r18')
    def once(graph):
        # No return from steady state into either startup sequence.
        # Model calls as returning to their continuation. A soft restart
        # re-enters through the CRT after terminal cut, not steady state.
        entry = keys[bisect_right(keys,main[0])-1]
        body = {i for i in range(entry,keys[keys.index(entry)+1],2) if i in code}
        assert set(main)<=body and len(pred[entry])==1
        assert owner(next(iter(pred[entry])))=='__do_global_ctors'
        assert all(pred.get(i,set())<=body for i in body-{entry})
        straight(pred,entry,main[0]-2)
        local = {i:graph[i]&body for i in body}
        assert set(main)<=branches(local,entry)
        assert not set(main)&branches(local,main[-1]+4)

    arm = 'ExtrusionOutput::startTimer'
    start, = [i for i in keys if owner(i)==arm]
    store, = at(arm,0x6e)
    def arm_mask(p):
        # Every incoming edge supplies a TIMSK0 snapshot in r22.
        assert len(p[start])==6
        for src in p[start]:
            assert ins[src][1] in ('call','jmp')
            if owner(src)=='ExtrusionOutput::drain':
                match(src-2,'movw','r24','r28')
                match(src-6,'sbrc','r22','1')
                assert p[src]=={src-2} and p[src-2]=={src-6} and p[src-6]=={src-10}
                match(src-10,'lds','r22','0x006E')
            else:
                straight(p,src-6,src)
                match(src-6,'lds','r22','0x006E')
                match(src-2,'sbrs','r22','1')
        # No calls, external entries, or other writes to r19, including
        # register-pair writes. Both TIFR0 paths join the ORI.
        match(start,'mov','r19','r22')
        match(store-2,'ori','r19','0x02')
        match(store,'sts','0x006E','r19')
        assert p[store]=={store-2}
        end = keys[keys.index(start)+1]
        assert start<store<end
        for pc in range(start+2,end,2):
            if pc not in code:continue
            assert all(start<=src<end for src in p.get(pc,()))
            op = ins[pc][1]
            assert op in ('add adiw and brcc brcs breq brlt brne cp cpc cpi cpse in ldi lds '
                          'movw or ori out ret rjmp sbc sbiw sts sub subi').split()
            assert args(pc)[0]!='r19' or pc==store-2
            if op in ('movw','adiw','sbiw'):assert args(pc)[0]!='r18'

    ack = at(arm,0x35)+at('__vector_21',0x35)
    clear = at('ExtrusionOutput::resetClock',0x6e)+at('__vector_21',0x6e)
    def runtime(p):
        assert len(ack)==len(clear)==3
        for pc in ack:
            assert p[pc]=={pc-2}
            match(pc-2,'ldi',args(pc)[1],'0x02')  # W1C only A
        for pc in clear:
            straight(p,pc-6,pc)
            reg = args(pc)[1]
            match(pc-6,'lds',reg,'0x006E')
            match(pc-2,'andi',reg,'0xFD')
        # A73 proves +64 modulo 256 before every PWM return.
        phase = row['interrupts']['22']['eventCostDiagnostic']['phaseAndRearmDiagnostic']
        assert at('__vector_22',0x48)==[int(phase['ocr0bWrite'],16)]
        assert phase['compareSpacingCycles']==4096 and phase['rearmMustPrecedeNextEquality']
        assert len(at(arm,0x47))==len(at('__vector_21',0x47))==1
        # terminal_reset_proof already checked the first two zero stores.
        proof = row['foregroundMask']['terminalHeaterOffProof']
        cut = proof['machineLeaf']
        assert p[cut]=={proof['machineCutCall']} and p[cut+4]=={cut}
        for addr,pc in ((0x6f,cut),(0x6e,cut+4)):
            assert at('cutMachineOutputsForReset',addr)==[pc]

    timer1 = '__vector_17'
    def step(p):
        # The first STS is shared. Check preserved bits as well as OCIE1A
        # and bind the alternatives to A73's self-exclusion result.
        observed = {}
        for pc in at(timer1,0x6f):
            bits = []
            for src in p[pc]:
                if ins[src][1]=='rjmp':
                    assert p[src]=={src-2}
                    src -= 2
                reg = args(pc)[1]
                assert p[src]=={src-4}
                match(src-4,'lds',reg,'0x006F')
                bit = ins[src][1]=='ori'
                match(src,'ori' if bit else 'andi',reg,'0x02' if bit else '0xFD')
                bits.append(bit)
            observed[hex(pc)] = sorted(bits)
        assert list(observed.values())==[[False,True],[False]]
        assert row['interrupts']['17']['selfMask']['writes']==observed
        hi = at(timer1,0x89)
        assert len(hi)==4 and at(timer1,0x88)==[pc+4 for pc in hi]
        for pc in hi:
            match(pc,'sts','0x0089','r25')
            match(pc+4,'sts','0x0088','r24')
            assert p[pc+4]=={pc}
        for pc,top in zip(hi[:2],(3000,61000)):
            straight(p,pc-4,pc)
            match(pc-4,'ldi','r24',f'0x{top&255:02X}')
            match(pc-2,'ldi','r25',f'0x{top>>8:02X}')

    once(out)
    for test in (setup,arm_mask,runtime,step):test(pred)
    # Mutations act on the decoded image or its already resolved edges.
    def change(test,pc,old,new):
        w,op,raw = ins[pc]
        assert old in raw
        try:
            ins[pc] = (w,op,raw.replace(old,new))
            reject(test,pred)
        finally:ins[pc] = (w,op,raw)
    change(setup,main[4]-2,'0x40','0x41')
    change(setup,main[17]-14,'0x04','0x06')
    change(runtime,ack[0]-2,'0x02','0x06')
    change(runtime,clear[0]-2,'0xFD','0xF9')
    src = next(i for i in pred[start] if owner(i)=='ExtrusionOutput::drain')
    change(arm_mask,src-10,'0x006E','0x006F')
    change(arm_mask,store-2,'0x02','0x06')
    reject(arm_mask,{**pred,store-2:pred[store-2]|{0}})
    jump, = [i for i in pred[at(timer1,0x6f)[0]] if ins[i][1]=='rjmp']
    change(step,jump-2,'0x02','0x06')
    after = main[-1]+4
    reject(once,{**out,after:out[after]|{main[17]-14}})
    cut = row['foregroundMask']['terminalHeaterOffProof']['machineLeaf']
    reject(runtime,{**pred,cut:pred[cut]|{0}})
    print(board,'52 direct Timer0/1 writes, 6 arm sites, 10 controls rejected',flush=True)
