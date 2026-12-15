"""Conditional linked loop-budget diagnostic; not an ownership or release proof.

Use the actual context-sensitive ISR CFG. A reviewed source/ABI contract
bounds each feedback edge. Cut outer pulse/retry loops before inner arithmetic,
collapse residual SCCs and overcharge each possible acyclic segment. Unknown
cycles, mismatched witnesses or mixed invocation contexts fail closed.
"""
import hashlib
import re
import networkx as nx


def witnesses(dump, ins, labels, name, target, unified_energy=False):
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
    # Each real completed slot has an explicit SEI/NOP admission. There
    # are no queue packing or cursor feedback edges in this architecture.
    markers=[int(m[1],16) for m in re.finditer(
        r'independent of LTO\.\s*\n\s*HAL::allowInterrupts\(\);\s*\n\s*asm volatile\("nop" ::: "memory"\);\s*\n\s*([0-9a-f]+):[^\n]*\bnop\b',dump)]
    assert len(markers)==2
    for pc in markers:
        assert op(pc-2)=='sei' and op(pc)=='nop'
    assert {owner for owner in (0,1) if any(
        'performMove<(unsigned char)'+str(owner)+'>' in name(pc) for pc in markers)}=={0,1}
    assert not any(n.startswith(('StepExecutor::armQueuedCadence(',
        'StepExecutor::consumeQueuedCadence(', 'MotionAdmission::CadenceCursor::')) for n in labels)
    root,= [a for n,a in labels.items() if n.startswith('StepExecutor::armDirectStep(')]
    end=min(a for a in labels.values() if a>root)
    retry=[];div=[]
    for pc in range(root,end,2):
        if pc not in ins:continue
        if op(pc)=='inc' and [ins.get(pc+2*k,(0,'',''))[1] for k in range(6)]==['inc','ldi','cp','brne','rjmp','rjmp']:
            if arg(pc+2).endswith(', 0x02') and dest(pc+6)==pc+10:
                assert arg(pc+4)==arg(pc)+', '+arg(pc+2).split(',')[0]
                retry.append((pc+10,dest(pc+10),arg(pc),pc))
    # LTO may share the identical restoring division across the direct,
    # queue and cold-rest call sites. Prove each linked copy, not its owner name.
    for pc in ins:
        if not name(pc).startswith(('StepExecutor::armDirectStep(', 'StepExecutor::armQueuedEnergy(', 'StepExecutor::queuedRestPeriod(', 'PreparedDirectProfile::ceilEnergyPeriod(', 'queuedEnergyPeriod(')):continue
        if op(pc)=='brne' and ins.get(pc-2,(0,'',''))[1]=='dec':
            d=dest(pc)
            if d<pc and ins.get(d-2,(0,'',''))[1]=='ldi' and arg(d-2)==arg(pc-2)+', 0x10':
                seq=sequence(d,'add adc adc adc brcs cp cpc brcs sub sbc ori dec brne')
                counter=arg(pc-2)
                assert seq[-1]==pc and dest(seq[4])==seq[8] and dest(seq[7])==seq[11]
                assert all(arg(x).split(',')[0]!=counter for x in seq[:-2])
                div.append((pc,d))
    assert len(retry)==1 and div,(retry,div)
    a,b,counter,inc=retry[0]
    assert 2<=int(counter[1:])<=17 and op(b-2)=='mov' and arg(b-2)==counter+', r1'
    add(a,b,'directRetry',1,0,counter=counter,increment=hex(inc))
    for a,b in div:
        add(a,b,'division16',15,2,entry=hex(b-2),body=[hex(x) for x in range(b,a+2,2)])
    # Scaling the nominal uint16 rate by 1024 is a fixed ten-shift
    # loop. Check the actual register chain, initialized counter and entry.
    for pc in ins:
        if not name(pc).startswith('StepExecutor::armQueuedEnergy(') or op(pc)!='brne':continue
        d=dest(pc)
        if pc-d!=10 or [ins.get(d+2*k,(0,'',''))[1] for k in range(6)]!=['add','adc','adc','adc','dec','brne']:continue
        regs=[arg(d+2*k).split(', ') for k in range(4)]
        assert all(len(r)==2 and r[0]==r[1] for r in regs)
        assert len({r[0] for r in regs})==4
        counter=arg(d+8)
        assert counter not in [r[0] for r in regs] and op(d-2)=='ldi' and arg(d-2)==counter+', 0x0A'
        add(pc,d,'scaleShift10',9,2,entry=hex(d-2),body=[hex(x) for x in range(d,pc+2,2)],counter=counter,increment=hex(d+8))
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
    candidates=[pc for pc in ins if pc>=sqrt and name(pc).startswith('HAL::integerSqrt(')
                and op(pc)=='ldi' and arg(pc)=='r19, 0xC0']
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
    if unified_energy:
        assert not shifts and not any(n.startswith(('StepExecutor::nextStepSpeed(',
            'RampArithmetic::gain(')) for n in labels), 'retired elapsed-time ramp still linked'
    else:
        assert len(shifts)==1,shifts
        a,d,counter=shifts[0]
        add(a,d,'gainShift6',5,2,entry=hex(d-2),body=[hex(x) for x in range(d,a+2,2)],
            counter=counter,increment=hex(d+4))
    # New reciprocal interpolation forms its table index with three
    # compiler-generated fixed 16-bit shifts. Each counter is loaded
    # immediately before the loop and the linked body writes it only at DEC.
    if unified_energy:
        period_shifts=[]
        for pc in ins:
            if not name(pc).startswith('queuedEnergyPeriod(') or op(pc)!='brne':continue
            d=dest(pc)
            if pc-d!=6 or [ins.get(d+2*k,(0,'',''))[1] for k in range(4)]!=['asr','ror','dec','brne']:continue
            hi,lo,counter=arg(d),arg(d+2),arg(d+4)
            assert int(hi[1:])==int(lo[1:])+1 and counter not in (lo,hi)
            assert op(d-2)=='ldi' and arg(d-2).split(', ')[0]==counter
            count=int(arg(d-2).split(', ')[1],16)
            assert count in (3,5,6)
            assert all(name(x).startswith('queuedEnergyPeriod(') for x in range(d-2,pc+2,2))
            add(pc,d,'periodIndexShift',count-1,2,entry=hex(d-2),body=[hex(x) for x in range(d,pc+2,2)],counter=counter,increment=hex(d+4),shiftCount=count)
            period_shifts.append(count)
        assert sorted(period_shifts)==[3,5,6],period_shifts
        # Task0044 compares the spare acceleration budget with high >> 5.
        # The unsigned 32-bit shift has five iterations, four taken edges.
        # Bind the actual carry chain and the independent counter. bound()
        # also checks every CFG entry and all writes to the counter.
        owner='StepExecutor::reserveQueuedExit(PrintLine&)+'
        shifts=[]
        for pc in ins:
            if not name(pc).startswith(owner) or op(pc)!='brne':continue
            d=dest(pc)
            if pc-d!=10 or op(d)!='lsr':continue
            seq=sequence(d-2,'ldi lsr ror ror ror dec brne')
            assert seq[-1]==pc and all(name(x).startswith(owner) for x in seq)
            counter=arg(seq[-2])
            assert re.fullmatch(r'r(1[6-9]|2[0-9]|3[01])',counter) and arg(seq[0])==counter+', 0x05'
            word=[arg(x) for x in seq[1:5]]
            high=int(word[0][1:])
            assert 5<=high<=31 and word==['r'+str(high-i) for i in range(4)] and counter not in word
            shifts.append((pc,d,counter))
        assert len(shifts)==1,('queued exit shift',shifts)
        a,d,counter=shifts[0]
        add(a,d,'queuedExitShift5',4,2,entry=hex(d-2),body=[hex(x) for x in range(d,a+2,2)],
            counter=counter,increment=hex(a-2))
    # Recognize the independent fixed-cycle ECMP pulse delay. Additional
    # unmatched cycles are never assigned a default budget.
    for pc in ins:
        if op(pc)!='brne' or ins.get(pc-2,(0,'',''))[1]!='dec' or dest(pc)!=pc-2:continue
        if ins.get(pc-4,(0,'',''))[1]!='ldi':continue
        m=re.fullmatch(r'(r\d+), 0x([0-9a-fA-F]+)',arg(pc-4))
        if m and m[1]==arg(pc-2):add(pc,pc-2,'constantDelay', (int(m[2],16) or 256)-1,3,
                                     entry=hex(pc-4),body=[hex(pc-2),hex(pc)])
    return cuts,markers


def completed_slot_bound(graph,markers):
    # Independent graph property: no actual completed-slot marker may
    # participate in a cycle. On the full condensed call/return CFG,
    # even mutually alternative executor entries may not both complete.
    scc=list(nx.strongly_connected_components(graph))
    dag=nx.condensation(graph,scc)
    weights={}
    for i,comp in enumerate(scc):
        found=[x for x in comp if x[0] in markers]
        if found:
            assert len(comp)==1 and not graph.has_edge(found[0],found[0]),('repeated physical slot',found)
        weights[i]=len(found)
    assert all(any(x[0]==pc for x in graph) for pc in markers)
    visits={}
    for i in nx.topological_sort(dag):
        visits[i]=weights[i]+max((visits[j] for j in dag.predecessors(i)),default=0)
    maximum=max(visits.values())
    assert maximum==1,('multiple completed nominal slots',maximum)
    return {'maximumCompletedSlots':maximum,'markers':[hex(pc) for pc in markers],
            'proof':'full context-sensitive CFG; no marker in a cycle'}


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


def diagnostic(z,p,graph,ins,labels,name,target,cost,dump,admission_blocked):
    # Anchors document the conditional source contracts. They are not a
    # substitute for exact final-image review or an object/ABI proof.
    sources={f:z.read(p+'build/sketch/'+f) for f in ('StepExecutor.cpp','StepExecutor.h','DigitCompensation.h','CmpCadence.h','HAL.h','HAL.cpp','PreparedDirectProfile.h','PreparedQueuedProfile.h','MotionPlanner.cpp','Motion.h','MoveQueue.cpp')}
    s={f:v.decode() for f,v in sources.items()}
    contracts={
        'StepExecutor.cpp':('const fast8_t max_loops = 1;',
            'constexpr bool energyQueued = forQueue == FOR_QUEUE;',
            'fast8_t completed = 0;','for (; completed < max_loops;) {','++completed;',
            'for (uint8_t attempt=0;attempt<2;++attempt)', 'stopping=true;',
            'return retry; // preserve the armed profile and all slot state',
            'return startQueuedEnergy(*move);',
            'if (gain>=change && (gain-change)/2 <= (high>>5))\n'
            '            clock.steps=falling ? UINT32_MAX : 0;',
            'uint32_t cap=!clock.steps ? queuedExitEnergy :\n'
            '        left>=clock.steps ? UINT32_MAX : queuedExitEnergy+drop*left;',
            'if (clock.steps==UINT32_MAX && cap>clock.ticks)\n'
            '        cap=clock.ticks>queuedExitEnergy ? clock.ticks : queuedExitEnergy;',
            'const uint32_t end=PreparedQueuedProfile::boundedReducedEnergy(clock.ticks,drop,cap,',
            'uint32_t StepExecutor::initializeQueuedEnergy(PrintLine& move, uint16_t entry) {\n'
            '    queuedOnRamp=false;',
            'queuedCadenceScale=UINT16_MAX;',
            'if (end==cap && clock.steps && clock.steps!=UINT32_MAX && cap!=UINT32_MAX)\n'
            '        queuedOnRamp=true;',
            'uint16_t nextRoot=0;',
            'if (queuedOnRamp) {\n'
            '        end=clock.ticks-(move.lookahead.accelerationPrim<<1);\n'
            '    } else {\n'
            '        const uint16_t scale=move.primaryAxis<=Y_AXIS ? Printer::digitCompensation.intervalScale():0;',
            '        const uint16_t targetRate=queuedBrakeRequested()?0:queuedCadencePeriod;\n'
            '        const uint32_t targetEnergy=uint32_t(targetRate)*targetRate;\n'
            '        if (clock.ticks<=targetEnergy &&\n'
            '            (targetEnergy<=queuedExitEnergy ||\n'
            '             (clock.steps && uint32_t(move.stepsRemaining)>clock.steps))) {\n'
            '            // With a positive horizon, remaining > horizon means the next\n'
            '            // boundary is still uncapped. Zero and UINT32_MAX are the two\n'
            '            // flattened profiles. Neither can enter by this distance check.\n'
            '            const uint32_t next=clock.ticks+(move.lookahead.accelerationPrim<<1);\n'
            '            end=next<targetEnergy ? next : targetEnergy;\n'
            '        } else {\n'
            '            end=queuedNextBoundary(move,targetEnergy);\n'
            '        }\n'
            '        if (end==clock.ticks) nextRoot=clock.peak;\n'
            '        else if (end==targetEnergy) nextRoot=targetRate;\n'
            '    }\n'
            '    if (end==PreparedQueuedProfile::invalidEnergy) return 0;',
            '    if (!nextRoot) nextRoot=queuedFloorRoot(end);\n'
            '    const uint16_t denom=uint16_t(clock.peak+nextRoot);\n'
            '    const uint32_t delay=denom?queuedEnergyPeriod(denom):\n'
            '        queuedRestPeriod(move,queuedCadenceScale);',
            'move.flags |= FLAG_REPEAT_DONE;\n        move.stepsRemaining=move.delta[move.primaryAxis];',
            'return initializeQueuedEnergy(move,queuedRate)+anchor;',
            'queuedExitEnergy=reserveQueuedExit(move);'),
        'Motion.h':('constexpr int FLAG_REPEAT = 32;', 'constexpr int FLAG_REPEAT_DONE = 64;',
                    'constexpr int FLAG_JOIN_GRID = 64;'),
        'MoveQueue.cpp':('b.stepsRemaining>255 || memcmp(a.delta,b.delta,sizeof(a.delta)) ||',
                         'a.flags=FLAG_REPEAT;'),
        'StepExecutor.h':('minimumStepIntervalTicks = 512',),
        'DigitCompensation.h':('minimumIntervalScale = 1024','maximumIntervalScale = 20480','if (scale && scale < minimumIntervalScale)','intervalScale_ = scale;'),
        'CmpCadence.h':('static constexpr uint8_t slow = 15;','void reset() { state_ = slow; }'),
        'HAL.h':('typedef int8_t fast8_t;',),
        'PreparedDirectProfile.h':('uint8_t rounds=16;',),
        'PreparedQueuedProfile.h':('inline uint32_t boundedReducedEnergy(',),
        'MotionPlanner.cpp':('RMath::max(requestedInterval, int32_t(512))',),
    }
    try:
        for f,anchors in contracts.items():
            for anchor in anchors:assert anchor in s[f],(f,anchor)
        for retired in ('packingInterval_','legacyPackingIntervalTicks','stepsPerTimerCall',
                        'armQueuedCadence','consumeQueuedCadence','distanceCandidate('):
            assert retired not in s['StepExecutor.cpp']+s['StepExecutor.h'],retired
        # Only the unified direct/queued energy implementation may retire
        # the elapsed-time ramp witness. Still require all reachable SCCs
        # to have explicit verified feedback edges.
        unified_energy = 'nextStepSpeed(' not in s['StepExecutor.cpp']+s['StepExecutor.h']
        if unified_energy:
            assert 'RampArithmetic::' not in s['StepExecutor.cpp']
            assert 'ticks=before==limits.ceiling && end==before' in s['StepExecutor.cpp']
            assert '? limits.plateauTicks : queuedEnergyPeriod(denom);' in s['StepExecutor.cpp']
            assert 'return ticks<minimumStepIntervalTicks ? minimumStepIntervalTicks : ticks;' in s['StepExecutor.cpp']
        cuts,markers=witnesses(dump,ins,labels,name,target,unified_energy)
        slot_proof=completed_slot_bound(graph,markers)
        cycles,used=bound(graph,ins,cost,cuts,1)
        required={'directRetry','division16','division32','sqrt15'}
        if not unified_energy:required.add('gainShift6')
        else:required.update(('periodIndexShift','queuedExitShift5'))
        assert required <= {w['role'] for w in used}
        if unified_energy:assert 'gainShift6' not in {w['role'] for w in used}
        # The former Timer1 ECMP busy-wait is gone; no physical E path
        # should retain that fixed delay in the Timer1 context.
        assert 'constantDelay' not in {w['role'] for w in used}
        by_group={'1':cycles}
        # The coarse SCC envelope and its witness checks remain intact.
        # Independently refine it using connected entry/exit paths only.
        from timer1_path_budget import analyze
        path_budget=analyze(graph,ins,labels,name,dump,cuts,cost,by_group,admission_blocked,z.read(p+"symbols.txt").decode(),unified_energy=unified_energy)
        assert path_budget['closedConditionalPaths']
        return {'closedConditionalGraph':True,'bodyUpperCyclesByAssumedMaxGroup':by_group,
                'pathBudget':path_budget,
                'completedSlotBound':slot_proof,'loopComponentsAtGroup1':used,'sourceSha256':{f:hashlib.sha256(v).hexdigest() for f,v in sources.items()},
                'elfSha256':hashlib.sha256(z.read(p+'build/Repetier.ino.elf')).hexdigest(),
                'includesNestedIrqTime':False,'releaseProof':False,
                'premises':['source loop counters and atomic publications reviewed on exact image',
                    'at most one completed nominal slot per invocation from the actual CFG; physical E/ECMP/CMP output timing remains separate',
                    'valid C++ objects and AVR ABI, no external register/stack corruption',
                    'SCC segment overcharge; not a tight per-motion WCET or scheduling capacity']}
    except (AssertionError,KeyError,ValueError) as error:
        return {'closedConditionalGraph':False,'error':repr(error),'releaseProof':False}
