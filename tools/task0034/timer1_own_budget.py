"""Conditional linked loop-budget diagnostic; not an ownership or release proof.

Use the actual context-sensitive ISR CFG. A reviewed source/ABI contract
bounds each feedback edge. Cut outer pulse/retry loops before inner arithmetic,
collapse residual SCCs and overcharge each possible acyclic segment. Unknown
cycles, mismatched witnesses or mixed invocation contexts fail closed.
"""
import hashlib
import re
import networkx as nx


def witnesses(dump, ins, labels, name, target):
    cuts = {}
    def op(pc): return ins[pc][1]
    def arg(pc): return ins[pc][2].split(';')[0].strip()
    def dest(pc): return target(ins[pc][2])
    def sequence(start, ops):
        pcs=[]; pc=start
        for expected in ops.split():
            assert op(pc)==expected,(hex(pc),op(pc),expected)
            pcs.append(pc);pc+=ins[pc][0]
        return pcs
    def add(a,b,role,limit,priority,**contract):
        assert (a,b) not in cuts and limit>=0
        cuts[a,b]={"role":role,"backedgeBudget":limit,"priority":priority,
                   "from":hex(a),"to":hex(b),"instruction":name(a),**contract}
    # Completed-slot NOPs are located by source annotations, then require
    # actual SEI/NOP and an unconditional transfer to the signed loop test.
    markers=[int(m[1],16) for m in re.finditer(
        r'independent of LTO\.\s*\n\s*HAL::allowInterrupts\(\);\s*\n\s*asm volatile\("nop" ::: "memory"\);\s*\n\s*([0-9a-f]+):[^\n]*\bnop\b',dump)]
    assert len(markers)==2
    for pc in markers:
        assert op(pc-2)=='sei' and op(pc)=='nop' and op(pc+2)=='rjmp'
        d=dest(pc+2);sequence(d,'cp brge cli')
        counter,limit_reg=arg(d).split(', ')
        increment=pc-4
        assert (op(increment),arg(increment)) in (('inc',counter),('subi',counter+', 0xFF'))
        assert 2<=int(counter[1:])<=17 and 2<=int(limit_reg[1:])<=17
        owner=1 if 'performMove<(unsigned char)1>' in name(pc) else 0
        assert 'performMove<(unsigned char)'+str(owner)+'>' in name(d)
        add(pc+2,d,'queuePulse' if owner else 'directPulse',20 if owner else 1,0,
            counter=counter,limitRegister=limit_reg,increment=hex(increment),
            exitTest=hex(d+2),exitTarget=hex(dest(d+2)),fallthrough=hex(d+4))
    assert {v['role'] for v in cuts.values()}=={'queuePulse','directPulse'}
    # Packing adds one positive bounded interval, increments count, tests
    # unsigned accumulated interval against the fixed 3300-tick threshold.
    candidates=[]
    for pc in ins:
        if 'performMove<(unsigned char)1>' not in name(pc) or op(pc)!='brcs':continue
        d=dest(pc)
        if pc-d==14 and [ins.get(d+2*k,(0,'',''))[1] for k in range(8)]==['add','adc','subi','ldi','cp','ldi','cpc','brcs']:
            candidates.append((pc,d))
    assert len(candidates)==1,candidates
    a,d=candidates[0]
    counter=arg(d+4).split(', ')[0]
    assert arg(d+4)==counter+', 0xFF' and op(d-2)=='ldi' and arg(d-2)==counter+', 0x01'
    assert op(d-4)=='movw'
    lo,addlo=arg(d).split(', ');hi,addhi=arg(d+2).split(', ')
    assert int(hi[1:])==int(lo[1:])+1 and int(addhi[1:])==int(addlo[1:])+1
    assert arg(d-4)==addlo+', '+lo
    # Compare both bytes of the actual constant, with carry preserved by
    # the intervening LDI. Require the scratch register to be independent
    # of the accumulator, addend and group counter.
    scratch=arg(d+6).split(', ')[0]
    assert scratch not in (lo,hi,addlo,addhi,counter)
    assert arg(d+6)==scratch+', 0xE4' and arg(d+8)==lo+', '+scratch
    assert arg(d+10)==scratch+', 0x0C' and arg(d+12)==hi+', '+scratch
    # ceil(3300/512)=7 slots; at most 6 additions (start at one),
    # hence <=5 taken edges. Prepared cadence still permits 20 slots.
    add(a,d,'packCount',5,1,entry=hex(d-2),body=[hex(x) for x in range(d,a+2,2)])
    root,= [a for n,a in labels.items() if n.startswith('StepExecutor::armDirectStep(')]
    end=min(a for a in labels.values() if a>root)
    retry=[];div=[]
    for pc in range(root,end,2):
        if pc not in ins:continue
        if op(pc)=='inc' and [ins.get(pc+2*k,(0,'',''))[1] for k in range(6)]==['inc','ldi','cp','brne','rjmp','rjmp']:
            if arg(pc+2).endswith(', 0x02') and dest(pc+6)==pc+10:
                assert arg(pc+4)==arg(pc)+', '+arg(pc+2).split(',')[0]
                retry.append((pc+10,dest(pc+10),arg(pc),pc))
        if op(pc)=='brne' and ins.get(pc-2,(0,'',''))[1]=='dec':
            d=dest(pc)
            if d<pc and ins.get(d-2,(0,'',''))[1]=='ldi' and arg(d-2)==arg(pc-2)+', 0x10':
                seq=sequence(d,'add adc adc adc brcs cp cpc brcs sub sbc ori dec brne')
                counter=arg(pc-2)
                assert seq[-1]==pc and dest(seq[4])==seq[8] and dest(seq[7])==seq[11]
                assert all(arg(x).split(',')[0]!=counter for x in seq[:-2])
                div.append((pc,d))
    assert len(retry)==len(div)==1,(retry,div)
    a,b,counter,inc=retry[0]
    assert 2<=int(counter[1:])<=17 and op(b-2)=='mov' and arg(b-2)==counter+', r1'
    add(a,b,'directRetry',1,0,counter=counter,increment=hex(inc))
    a,b=div[0]
    add(a,b,'division16',15,2,entry=hex(b-2),body=[hex(x) for x in range(b,a+2,2)])
    # libgcc's counter is initialized to 33, the first decrement occurs
    # before the first loop-body visit; precisely 32 taken backedges.
    lib=labels['__udivmodsi4'];loop=labels['__udivmodsi4_loop'];ep=labels['__udivmodsi4_ep']
    init=sequence(lib,'ldi mov sub sub movw rjmp')
    assert arg(init[0])=='r26, 0x21' and arg(init[1])=='r1, r26' and dest(init[-1])==ep
    seq=sequence(loop,'adc adc adc adc cp cpc cpc cpc brcs sub sbc sbc sbc adc adc adc adc dec brne')
    assert arg(seq[-2])=='r1' and dest(seq[-1])==loop and seq[-6]==ep
    assert dest(seq[8])==ep
    assert all(not re.search(r'^r1(?:,|$)',arg(p)) for p in seq[:-2])
    add(seq[-1],loop,'division32',32,2,entry=hex(init[-1]),body=[hex(x) for x in seq])
    # C++ integer promotions in the cadence tail also select the linked
    # 16-bit division helper. Exact 17-decrement / 16-taken-edge witness.
    if '__udivmodhi4' in labels:
        lib16=labels['__udivmodhi4']; loop16=labels['__udivmodhi4_loop']; ep16=labels['__udivmodhi4_ep']
        init16=sequence(lib16,'sub sub ldi rjmp')
        assert [arg(x) for x in init16[:3]]==['r26, r26','r27, r27','r21, 0x11']
        assert dest(init16[-1])==ep16
        seq16=sequence(loop16,'adc adc cp cpc brcs sub sbc adc adc dec brne')
        assert seq16[7]==ep16 and dest(seq16[4])==ep16 and dest(seq16[-1])==loop16
        assert [arg(x) for x in seq16[:4]]==['r26, r26','r27, r27','r26, r22','r27, r23']
        assert [arg(x) for x in seq16[5:10]]==['r26, r22','r27, r23','r24, r24','r25, r25','r21']
        add(seq16[-1],loop16,'libgccDivision16',16,2,entry=hex(init16[-1]),body=[hex(x) for x in seq16])
    # Prepared cadence's real phase tail can use the byte-sized
    # libgcc division. Require the exact counter initialization, entry,
    # feedback and counter preservation; no inferred default loop cost.
    if '__udivmodqi4' in labels:
        lib8=labels['__udivmodqi4']; loop8=labels['__udivmodqi4_loop']; ep8=labels['__udivmodqi4_ep']
        init8=sequence(lib8,'sub ldi rjmp')
        assert arg(init8[0])=='r25, r25' and arg(init8[1])=='r23, 0x09' and dest(init8[-1])==ep8
        seq8=sequence(loop8,'adc cp brcs sub adc dec brne')
        assert seq8[4]==ep8 and dest(seq8[2])==ep8 and dest(seq8[-1])==loop8
        assert [arg(x) for x in seq8[:2]]==['r25, r25','r25, r22']
        assert arg(seq8[3])=='r25, r22' and arg(seq8[4])=='r24, r24' and arg(seq8[5])=='r23'
        add(seq8[-1],loop8,'division8',8,2,entry=hex(init8[-1]),body=[hex(x) for x in seq8])
    # Sqrt's 0xc000 mask shifts one bit per iteration. ROR of its low
    # byte supplies C; EOR/EOR preserve C, ROL inserts C into argument
    # bit0, which SBRS then tests. First set bit after 15 iterations.
    sqrt=labels['HAL::integerSqrt(long)']
    candidates=[pc for pc in range(sqrt,sqrt+20,2) if ins.get(pc,(0,'',''))[1]=='ldi' and arg(pc)=='r19, 0xC0']
    assert len(candidates)==1
    p=candidates[0];initial=sequence(p,'ldi eor ldi sub')
    assert arg(initial[1])=='r18, r18' and arg(initial[2])=='r27, 0x40' and arg(initial[3])=='r26, r26'
    loop=initial[-1]+2
    sq=sequence(loop,'brcs cp cpc brcs sub sbc or or lsr ror eor eor adc adc adc adc sbrs rjmp')
    assert arg(sq[8])=='r19' and arg(sq[9])=='r18' and arg(sq[10])=='r27, r19' and arg(sq[11])=='r26, r18'
    low=arg(sq[12]).split(',')[0]
    assert arg(sq[12])==low+', '+low and arg(sq[-2])==low+', 0' and dest(sq[-1])==loop
    argument_registers=['r'+str(int(low[1:])+i) for i in range(4)]
    assert not set(argument_registers)&{'r18','r19','r26','r27'}
    assert [arg(x) for x in sq[12:16]]==[r+', '+r for r in argument_registers]
    assert [arg(x) for x in sq[4:8]]==[argument_registers[2]+', r26',
        argument_registers[3]+', r27','r26, r18','r27, r19']
    assert dest(sq[0])==sq[4] and dest(sq[3])==sq[8]
    add(sq[-1],loop,'sqrt15',14,2,entry=hex(initial[-1]),body=[hex(x) for x in sq])
    # Linked gain's fixed left shift: LDI count,6; ADD low,low;
    # ADC high,high; DEC count; BRNE. Require the exact single-entry
    # loop and register separation; no generic inferred shift budget.
    shifts=[]
    for pc in ins:
        if not name(pc).startswith('RampArithmetic::gain(') or op(pc)!='brne':continue
        d=dest(pc)
        if pc-d!=6 or [ins.get(d+2*k,(0,'',''))[1] for k in range(4)]!=['add','adc','dec','brne']:continue
        lo,ls=arg(d).split(', ');hi,hs=arg(d+2).split(', ');counter=arg(d+4)
        assert lo==ls and hi==hs and int(hi[1:])==int(lo[1:])+1
        assert counter not in (lo,hi) and op(d-2)=='ldi' and arg(d-2)==counter+', 0x06'
        assert all(name(x).startswith('RampArithmetic::gain(') for x in range(d-2,pc+2,2))
        shifts.append((pc,d,counter))
    assert len(shifts)==1,shifts
    a,d,counter=shifts[0]
    add(a,d,'gainShift6',5,2,entry=hex(d-2),body=[hex(x) for x in range(d,a+2,2)],
        counter=counter,increment=hex(d+4))
    # Recognize the independent fixed-cycle ECMP pulse delay. Additional
    # unmatched cycles are never assigned a default budget.
    for pc in ins:
        if op(pc)!='brne' or ins.get(pc-2,(0,'',''))[1]!='dec' or dest(pc)!=pc-2:continue
        if ins.get(pc-4,(0,'',''))[1]!='ldi':continue
        m=re.fullmatch(r'(r\d+), 0x([0-9a-fA-F]+)',arg(pc-4))
        if m and m[1]==arg(pc-2):add(pc,pc-2,'constantDelay', (int(m[2],16) or 256)-1,3,
                                     entry=hex(pc-4),body=[hex(pc-2),hex(pc)])
    return cuts


def bound(graph, instructions, costs, cuts, queue_group):
    used=[]
    # Check every actual entry to the fixed arithmetic loop bodies. No
    # alternative entry may skip the initial counter/mask setup.
    for (a,b),w in cuts.items():
        if 'body' not in w:continue
        body={int(x,16) for x in w['body']};entry=int(w['entry'],16)
        reached=[x for x in graph if x[0] in body]
        if not reached:continue
        incoming={(x[0],y[0]) for y in reached for x in graph.predecessors(y) if x[0] not in body}
        assert incoming and all(x==entry for x,y in incoming),('alternate arithmetic loop entry',w,incoming)

    def written_registers(pc):
        _,op,arg=instructions[pc];arg=arg.split(';')[0].strip()
        writes=set('adc add and andi asr bld com dec eor inc in ld ldd ldi lds lsl lsr neg or ori ror sbc sbci ser sub subi swap clr rol mov pop'.split())
        out=set()
        if op in writes|{'movw','adiw','sbiw'}:
            r=int(arg.split(',')[0][1:]);out.add('r'+str(r))
            if op in ('movw','adiw','sbiw'):out.add('r'+str(r+1))
        if op in ('mul','muls','mulsu','fmul','fmuls','fmulsu'):out.update(('r0','r1'))
        if op in ('ld','st','lpm','elpm'):
            for i,rs in enumerate('XYZ'):
                if re.search(r'(?:^|, )(?:'+rs+r'\+|-'+rs+r')(?:,|$)',arg):out.update(('r'+str(26+2*i),'r'+str(27+2*i)))
        return out
    def dag_bound(g):
        # Condensation graph. A real execution can visit each SCC at most
        # once, but may repeat internal segments via reviewed feedback edges.
        components=list(nx.strongly_connected_components(g))
        condensed=nx.condensation(g,components)
        weights={}
        for k,c in enumerate(components):
            if len(c)==1 and not g.has_edge(next(iter(c)),next(iter(c))):
                weights[k]=costs(instructions[next(iter(c))[0]][1]);continue
            sub=g.subgraph(c)
            options=[(x,y,cuts[x[0],y[0]]) for x,y in sub.edges if (x[0],y[0]) in cuts]
            assert options,('unresolved loop',len(c),[hex(p) for p in sorted({x[0] for x in c})[:12]])
            priority=min(row[2]['priority'] for row in options)
            selected=[(x,y,w) for x,y,w in options if w['priority']==priority]
            physical={(x[0],y[0]):w for x,y,w in selected}
            assert len(physical)==1,('multiple feedback witnesses in SCC',physical)
            # State variants of the same physical loop share one local
            # counter only when their call-return context is identical.
            assert len({x[1] for x,y,w in selected})==1,('mixed loop invocations',physical)
            w=next(iter(physical.values()));limit=queue_group if w['role']=='queuePulse' else w['backedgeBudget']
            if 'counter' in w:
                context=selected[0][0][1]
                pcs={x[0] for x in c if x[1]==context}
                actual={pc for pc in pcs if w['counter'] in written_registers(pc)}
                assert actual=={int(w['increment'],16)},('counter writes',w,actual)
                if 'limitRegister' in w:
                    assert not any(w['limitRegister'] in written_registers(pc) for pc in pcs),('limit writes',w)
            # Remove exact feedback edges, recursively bound inner loops.
            reduced=sub.copy();reduced.remove_edges_from((x,y) for x,y,w in selected)
            segment=dag_bound(reduced)
            weights[k]=(limit+1)*segment
            used.append({**w,'states':len(c),'cutStateEdges':len(selected),
                         'appliedBackedgeBudget':limit,'maxSegmentCycles':segment,'componentCycles':weights[k]})
        longest={}
        for k in nx.topological_sort(condensed):
            longest[k]=weights[k]+max((longest[p] for p in condensed.predecessors(k)),default=0)
        return max(longest.values(),default=0)
    result=dag_bound(graph)
    return result,used


def diagnostic(z,p,graph,ins,labels,name,target,cost,dump):
    # Anchors document the conditional source contracts. They are not a
    # substitute for exact final-image review or an object/ABI proof.
    sources={f:z.read(p+'build/sketch/'+f) for f in ('StepExecutor.cpp','StepExecutor.h','DigitCompensation.h','HAL.h','HAL.cpp','PreparedDirectProfile.h','PreparedStepCadence.h')}
    s={f:v.decode() for f,v in sources.items()}
    contracts={
        'StepExecutor.cpp':('minimumScaledPeriodTicks == 512','minimumScaledPeriodTicks == 7','StepExecutor::legacyPackingIntervalTicks + minimumScaledPeriodTicks - 1',
            'fast8_t max_loops = (guarded || energyDirect || energyQueued || zPrimary) ? 1 : stepsPerTimerCall;',
            'fast8_t completed = 0;','for (; completed < max_loops;) {','++completed;',
            'for (uint8_t attempt=0;attempt<2;++attempt)', 'stopping=true;','++pulses;',
            'interval < legacyPackingIntervalTicks','while (packedInterval < legacyPackingIntervalTicks);',
            'queuedCadence.reset();', 'if (forQueue && queuedCadence.active())',
            'consumeQueuedCadence(*move, completed, finished)',
            'queuedCadence.consume(actual, finished || scale != queuedCadenceScale)',
            'queuedCadence.start(profile.cadence, phaseRemaining);',
            'stepsPerTimerCall = queuedCadence.armed();'),
        'StepExecutor.h':('minimumStepIntervalTicks = 512','legacyPackingIntervalTicks = 3300'),
        'DigitCompensation.h':('minimumIntervalScale = 1024','maximumIntervalScale = 20480','if (scale && scale < minimumIntervalScale)','intervalScale_ = scale;'),
        'HAL.h':('typedef int8_t fast8_t;',),
        'PreparedDirectProfile.h':('uint8_t rounds=16;',),
        'PreparedStepCadence.h':('constexpr uint8_t MaxSlots = 20;',
            'uint16_t(physical)*groups <= MaxSlots;',
            'if (!cadence.enabled() || !phaseRemaining) return;',
            'if (phaseRemaining>=full)', 'small=cadence.physical;',
            'smallLeft=cadence.groups;', 'const uint8_t n=(tail+cadence.physical-1)/cadence.physical;',
            'small=tail/n;', 'largeLeft=tail%n;', 'smallLeft=n-largeLeft;',
            'if (!actual && !close) return 0;', 'completed+=actual;', 'reset();'),
    }
    try:
        for f,anchors in contracts.items():
            for anchor in anchors:assert anchor in s[f],(f,anchor)
        assert 'packingInterval_' not in s['StepExecutor.cpp']+s['StepExecutor.h']
        cuts=witnesses(dump,ins,labels,name,target)
        by_group={}
        for n in (1,2,3,4,5,8,10,20):
            cycles,used=bound(graph,ins,cost,cuts,n)
            assert {'queuePulse','directPulse','packCount','directRetry','division16','division32','sqrt15','gainShift6','constantDelay'} <= {w['role'] for w in used}
            by_group[str(n)]=cycles
        # The coarse SCC envelope and its witness checks remain intact.
        # Independently refine it using connected entry/exit paths only.
        from timer1_path_budget import analyze
        path_budget=analyze(graph,ins,labels,name,dump,cuts,cost,by_group)
        assert path_budget['closedConditionalPaths']
        return {'closedConditionalGraph':True,'bodyUpperCyclesByAssumedMaxGroup':by_group,
                'pathBudget':path_budget,
                'loopComponentsAtGroup20':used,'sourceSha256':{f:hashlib.sha256(v).hexdigest() for f,v in sources.items()},
                'elfSha256':hashlib.sha256(z.read(p+'build/Repetier.ino.elf')).hexdigest(),
                'includesNestedIrqTime':False,'releaseProof':False,
                'premises':['source loop counters and atomic publications reviewed on exact image',
                    'group bound is assumed per invocation; fixed legacy maximum is seven, valid prepared cadence maximum twenty, not a chosen policy',
                    'valid C++ objects and AVR ABI, no external register/stack corruption',
                    'SCC segment overcharge; not a tight per-motion WCET or scheduling capacity']}
    except (AssertionError,KeyError,ValueError) as error:
        return {'closedConditionalGraph':False,'error':repr(error),'releaseProof':False}
