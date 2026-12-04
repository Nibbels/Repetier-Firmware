"""Check delayed PWM rearm count assumptions and the linked minimum ISR suffix."""
import collections
import random
import runpy


def suffix(source, archive, board, phase):
    avr = runpy.run_path(str(source/'tools/avr-motion-diagnostics/linked_motion.py'))
    img = avr['Image'](archive, board)
    start = img.symbols['__vector_22']
    end = start+img.sizes['__vector_22']
    pc = int(phase['ocr0bWrite'],16)
    size, op, args, _ = img.code[pc]
    assert op=='out' and int(args[0],0)==0x28
    assert phase['compareSpacingCycles']==4096 and phase['compareFlagDelayCycles']==64
    ordinary = set('mov movw ldi lds sts ld st ldd std lpm elpm in out push pop adiw sbiw mul muls mulsu fmul fmuls fmulsu sbi cbi sub subi sbc sbci add adc cp cpc cpi and andi or ori eor clr tst inc dec com neg swap lsl lsr rol ror asr nop cli clc sec bld bst call rcall'.split())
    # One clock per instruction and zero callee body is an underestimate.
    # Consider all branches, both outcomes of every skip, and every return.
    todo=collections.deque([(pc+size,0)])
    seen=set()
    while todo:
        pc, clocks = todo.popleft()
        if pc in seen:
            continue
        seen.add(pc)
        assert start <= pc < end
        size, op, args, _ = img.code[pc]
        nxt = pc+size
        if op=='reti':
            assert clocks+1 > 64, (board,clocks)
            return clocks+1
        if op in ordinary:
            targets=[nxt]
        elif op.startswith('br'):
            targets=[nxt,nxt+int(args[-1][1:])]
        elif op in ('cpse','sbrc','sbrs','sbic','sbis'):
            targets=[nxt,nxt+img.code[nxt][0]]
        elif op=='rjmp':
            targets=[nxt+int(args[0][1:])]
        elif op=='jmp':
            targets=[int(args[0],0)]
        else:
            raise ValueError((board, hex(pc), op))
        todo.extend((target,clocks+1) for target in targets)
    raise AssertionError('unreachable RETI')


def controls():
    # Units are timer ticks. Delay acknowledgements and increment writes
    # independently. Preserve a pending old flag and a match in the pipeline.
    rng=random.Random(320138)
    count=0
    duplicates=0
    for case in range(64):
        counter=rng.randrange(256)
        ocr=rng.randrange(256)
        pending=matched=False
        write=end=0
        last_write=-1
        acknowledged=[]
        delay=0
        for t in range(32000):
            pending |= matched
            matched = counter==ocr
            counter=(counter+1)%256
            if t==write and t!=0:
                ocr=(ocr+64)%256
                last_write=t
            if pending and t>=end and t>=delay:
                pending=False
                if acknowledged and t-acknowledged[-1]<64:
                    duplicates+=1
                acknowledged.append(t)
                write=t+1+rng.randrange(1,325) if case%4 else t+1
                end=write+2+rng.randrange(1,48)
                delay=end+rng.randrange(0,45)
                assert t>last_write
        for width in (1,32,63,64,65,255,256,257,953,4096,12000):
            left=0
            for right,t in enumerate(acknowledged):
                while t-acknowledged[left]>=width:
                    left+=1
                # One causative flag may predate the window. Remaining
                # flag times advance at least 64*(m-2) ticks.
                assert right-left+1 <= width//64+3
                count+=1
    assert duplicates>0
    return {'testedSelectionWindows':count,'shortAckIntervalsExercised':duplicates}
